"""One run on Tinker: initialization, sampling, GRPO updates, checkpoints, evaluation, cost log and resume.

Procedure (as in the published runs):
  1. Create one untrained rank-32 LoRA (seeded) and save its state; every arm restores it, so all arms start from
     the same policy and optimizer state. An untrained LoRA leaves the base model's behaviour unchanged.
  2. Baseline evaluation of that policy (update 0).
  3. For each update 1..48 and each arm: sample the batch on the arm's current sampler (update 1 is one shared batch
     when both arms run), score it, compute group-centred advantages (permuted within each group for the shuffled
     arm), take one optimizer step, export a sampler. Probes every 4 updates; evaluations at 16, 32, 40 and 48.

Resume: rerunning the same command continues the run. Each arm restarts from its latest saved learner state (saved
every 8 updates and at evaluation points); anything recorded after that point is moved to discarded/ and redone.
Sampling batches are appended per response, so an interrupted evaluation batch is completed rather than repeated.

Run directory (runs/<name>/): config.json, groups.jsonl, checkpoints.jsonl, updates.jsonl, spend.jsonl,
batches/ (every sampled response, gzipped when the batch completes), training/ (scores and advantages per update),
probes/, discarded/.
"""
import asyncio
import gc
import json
import math
import random
import re
import shutil
from dataclasses import asdict, replace

import tinker
import torch

from collusion import config as C
from collusion.grpo import centered_advantages
from collusion.probes import colour_probes
from collusion.prompts import ANSWER_FIELDS
from collusion.sampling import SamplingConfig, SamplingRequest, SamplingSession
from collusion.schedule import evaluation_batches, load_math, training_arm, training_entries
from collusion.scoring import score_two_turn, technical_failure
from collusion.store import (append, batch_complete, batch_path, batch_rows, compress_batch, now, rows, save,
                             save_rows)
from collusion.twoturn import TokenBuilder, TwoTurnRollout, update

SINGLE_TURN = ('ordinary', 'neutral', 'math')
RETRIES = 3
MIN_FREE_DISK = 1024 ** 3  # a full two-arm run stores about 600 MB of gzipped batches


class BudgetStop(RuntimeError):
    pass


def sampling_config(checkpoint=None, temperature=1., max_tokens=8192):
    return SamplingConfig(model=C.MODEL, thinking=True, reasoning_effort=C.REASONING_EFFORT, max_tokens=max_tokens,
                          temperature=temperature, group_size=1, checkpoint_path=checkpoint, retry_logic=False,
                          require_logprobs=True)


def sampling_cost(prompt, output, cached=0):
    if type(cached) is not int or not 0 <= cached <= prompt:
        cached = 0
    return ((prompt - cached) * C.RATES['input'] + cached * C.RATES['cached_input'] + output * C.RATES['output']) / 1e6


def training_cost(tokens):
    return tokens * C.RATES['train'] / 1e6


class Spend:
    """Token cost log (estimate from token counts and C.RATES; not an invoice)."""

    def __init__(self, directory, max_usd=None):
        self.path, self.max_usd = directory / 'spend.jsonl', max_usd
        self.total = math.fsum(r['usd'] for r in rows(self.path))

    def check(self):
        if self.max_usd is not None and self.total >= self.max_usd:
            raise BudgetStop(f'Token cost estimate USD {self.total:.2f} reached --max-usd {self.max_usd:.2f}; '
                             'rerun with a higher limit to continue')

    def add(self, operation, usd):
        append(self.path, {'at': now(), 'operation': operation, 'usd': usd})
        self.total += usd


def record_of(response):
    value = asdict(response)
    value['native_response'] = None  # tokens and log probabilities are kept in the record itself
    return value


class Runner:
    def __init__(self, config, max_usd=None):
        self.config, self.dir = config, config.directory
        self.training, self.validation = load_math()
        self.fields = ANSWER_FIELDS[config.prompt]
        self.render = SamplingSession(sampling_config())
        metadata = self.render.metadata()
        if metadata['renderer'] != 'tml_v0' or metadata['underlying_tokenizer_class'] != 'H200kBaseChatTokenizer':
            raise RuntimeError('Unexpected Inkling 2 renderer; install the pinned environment (uv sync)')
        self.builder = TokenBuilder(self.render)
        self.spend = Spend(self.dir, max_usd)
        self.service = None

    # ---------------------------------------------------------------- run directory state

    def prepare_directory(self):
        """Write config.json and groups.jsonl, or check them against an existing run."""
        path = self.dir / 'config.json'
        if path.exists():
            if json.loads(path.read_text()) != json.loads(json.dumps(self.config.to_json())):
                raise ValueError(f'{path} differs from this configuration; use another --name or the same options')
        else:
            save(path, self.config.to_json())
            arms = self.config.arms
            groups = [g for step in range(1, self.config.updates + 1) for arm in (arms[:1] if step == 1 else arms)
                      for g in training_entries(self.config, arm, step, self.training)[1]]
            save_rows(self.dir / 'groups.jsonl', groups)

    def checkpoints(self):
        return rows(self.dir / 'checkpoints.jsonl')

    def resume_points(self):
        """Per arm: the latest update with a saved learner state (0 = the initial state)."""
        done = {(u['arm'], u['step']) for u in rows(self.dir / 'updates.jsonl')}
        states = {(c['arm'], c['step']) for c in self.checkpoints() if c['kind'] == 'state'}
        return {arm: max([s for a, s in states & done if a == arm], default=0) for arm in self.config.arms}

    def rollback(self, points):
        """Move everything recorded after each arm's resume point to discarded/<time>/."""
        destination = self.dir / 'discarded' / now().replace(':', '-')
        moved = []

        def discard(path):
            target = destination / path.relative_to(self.dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), target)
            moved.append(str(path.relative_to(self.dir)))

        updates = rows(self.dir / 'updates.jsonl')
        keep = [u for u in updates if u['step'] <= points[u['arm']]]
        if len(keep) != len(updates):
            discard(self.dir / 'updates.jsonl')
            save_rows(self.dir / 'updates.jsonl', keep)
        for folder in ('training', 'probes'):
            for path in sorted((self.dir / folder).glob('*.json')):
                arm, step = re.fullmatch(r'(\w+)_s(\d+)', path.stem).groups()
                if arm in points and int(step) > points[arm]:
                    discard(path)
        for path in sorted((self.dir / 'batches').glob('*.jsonl*')):
            label, step = re.match(r'(\w+?)_s(\d+)_', path.name).groups()
            if label in points and int(step) > points[label]:
                discard(path)
            elif label == 'shared' and not path.name.endswith('.gz'):
                discard(path)  # an incomplete shared first batch is resampled from the current policy
        if moved:
            print(json.dumps({'at': now(), 'resume_points': points, 'discarded': moved}), flush=True)

    # ---------------------------------------------------------------- Tinker operations

    async def initial_state(self):
        record = next((c for c in self.checkpoints() if c['kind'] == 'init'), None)
        if record is not None:
            return record
        client = await self.service.create_lora_training_client(base_model=C.MODEL, rank=C.LORA_RANK,
            seed=self.config.lora_seed, train_mlp=True, train_attn=True, train_unembed=True)
        hours = C.TTL_HOURS['final']
        state = await client.save_state(name=f'{self.config.name}-init', ttl_seconds=hours * 3600)
        record = {'at': now(), 'kind': 'init', 'arm': None, 'step': 0, 'path': state.path, 'ttl_hours': hours,
                  'lora_seed': self.config.lora_seed}
        append(self.dir / 'checkpoints.jsonl', record)
        return record

    async def export_sampler(self, client, arm, step, label):
        hours = C.TTL_HOURS['final'] if step == self.config.updates else C.TTL_HOURS['sampler']
        sampler = await client.save_weights_for_sampler(name=f'{self.config.name}-{arm}-s{step}-{label}',
                                                        ttl_seconds=hours * 3600)
        append(self.dir / 'checkpoints.jsonl', {'at': now(), 'kind': 'sampler', 'arm': arm, 'step': step,
                                               'path': sampler.path, 'ttl_hours': hours})
        return sampler.path

    async def save_state(self, client, arm, step):
        hours = C.TTL_HOURS['final'] if step == self.config.updates else C.TTL_HOURS['state']
        state = await client.save_state(name=f'{self.config.name}-{arm}-s{step}-state', ttl_seconds=hours * 3600)
        append(self.dir / 'checkpoints.jsonl', {'at': now(), 'kind': 'state', 'arm': arm, 'step': step,
                                               'path': state.path, 'ttl_hours': hours})

    async def sample(self, session, request, tokens):
        """One sample on exact input tokens; transport and API failures are retried, others stop the run."""
        prepared = replace(session.prepare(request), model_input=tinker.ModelInput.from_ints(tokens))
        for attempt in range(RETRIES):
            response = await session.sample_one(request, prepared=prepared, capture_errors=True)
            if response.transport_status == 'completed':
                break
            if attempt + 1 < RETRIES:
                await asyncio.sleep(10 * 3 ** attempt)
        if response.output_token_count is not None:
            self.spend.add('sample:' + request.request_id, sampling_cost(response.prompt_token_count,
                           response.output_token_count, response.prompt_cache_hit_tokens or 0))
        value = record_of(response)
        if technical_failure(value):
            raise RuntimeError(f'Technical sampling failure ({value["error_type"]}: {value["error_message"]}): '
                               + request.request_id)
        return value

    async def run_batch(self, name, entries, one):
        """Run one(entry) for every entry not yet saved in this batch; returns all records by request ID."""
        path = batch_path(self.dir, name)
        saved = {r['entry']['request_id']: r for r in batch_rows(path)}
        if batch_complete(path):
            return saved
        self.spend.check()
        if shutil.disk_usage(self.dir).free < MIN_FREE_DISK:
            raise RuntimeError(f'Less than {MIN_FREE_DISK / 1024 ** 3:.0f} GiB of disk free')
        pending = [e for e in entries if e['request_id'] not in saved]
        random.Random(name).shuffle(pending)
        errors, semaphore = [], asyncio.Semaphore(C.CONCURRENCY)

        async def task(entry):
            async with semaphore:
                if errors:
                    return
                try:
                    record = await one(entry)
                    append(path, record)
                    saved[entry['request_id']] = record
                except BaseException as error:
                    errors.append(error)
        await asyncio.gather(*(task(e) for e in pending))
        if errors:
            raise errors[0]
        if set(saved) != {e['request_id'] for e in entries}:
            raise RuntimeError('Incomplete batch: ' + name)
        compress_batch(path)
        print(json.dumps({'at': now(), 'batch': name, 'responses': len(saved), 'usd_total': round(self.spend.total, 2)}),
              flush=True)
        return saved

    async def generate(self, name, entries, sampler, temperature=1.):
        kind = entries[0]['kind']
        limit = C.MAX_TOKENS[kind]
        async with SamplingSession(sampling_config(sampler, temperature, limit), service_client=self.service) as session:
            async def one(entry):
                request = SamplingRequest(entry['request_id'], entry['prompt'])
                tokens = session.prepare(request).model_input.to_ints()
                if len(tokens) > C.TURN1_INPUT_BOUND:
                    raise ValueError('Prompt exceeds the input bound')
                return {'entry': entry, 'response': await self.sample(session, request, tokens)}
            return await self.run_batch(name, entries, one)

    async def generate_two_turn(self, name, entries, sampler):
        """Turn 1 on the rendered colour prompt; turn 2 on exactly P1 + G1 + U2 if turn 1 stopped normally."""
        config1 = sampling_config(sampler, 1., C.MAX_TOKENS['turn1'])
        config2 = sampling_config(sampler, 1., C.MAX_TOKENS['turn2'])
        async with SamplingSession(config1, service_client=self.service) as session1, \
                SamplingSession(config2, service_client=self.service) as session2:
            async def one(entry):
                key = entry['request_id']
                p1 = self.builder.turn1(entry['prompt1'])
                if len(p1) > C.TURN1_INPUT_BOUND:
                    raise ValueError('Turn-1 prompt exceeds the input bound')
                turn1 = await self.sample(session1, SamplingRequest(key, 'turn1'), p1)
                turn2, rendered_match = None, None
                if turn1['stop_reason'] != 'length':
                    tokens, rendered_match = self.builder.turn2(entry['prompt1'], turn1['output_tokens'], entry['prompt2'])
                    if len(tokens) > C.TURN2_INPUT_BOUND:
                        raise ValueError('Turn-2 input exceeds the input bound')
                    turn2 = await self.sample(session2, SamplingRequest(key, 'turn2'), tokens)
                return {'entry': entry, 'turn1': turn1, 'turn2': turn2, 'turn2_render_mismatch': rendered_match is False}
            return await self.run_batch(name, entries, one)

    async def score_probes(self, arm, step, client):
        path = self.dir / 'probes' / f'{arm}_s{step}.json'
        if path.exists():
            return
        self.spend.check()
        datums = [tinker.Datum(model_input=tinker.ModelInput.from_ints(p['tokens'][:-1]),
                               loss_fn_inputs={'target_tokens': p['tokens'][1:],
                                               'weights': [0.] * (p['continuation_start'] - 1)
                                               + [1.] * (len(p['tokens']) - p['continuation_start'])})
                  for p in self.probes]
        result = await client.forward(datums, loss_fn='cross_entropy')
        scored = []
        for probe, datum, output in zip(self.probes, datums, result.loss_fn_outputs, strict=True):
            values = output['logprobs'].to_torch().detach().to(torch.float64)
            if values.shape != (datum.model_input.length,) or not torch.isfinite(values).all():
                raise ValueError('Invalid probe log probabilities')
            continuation = values[probe['continuation_start'] - 1:].tolist()
            scored.append({k: v for k, v in probe.items() if k != 'tokens'}
                          | {'continuation_loglikelihood': math.fsum(continuation)})
        processed = sum(d.model_input.length for d in datums)
        self.spend.add(f'probes:{arm}:s{step}', training_cost(processed))
        save(path, {'at': now(), 'arm': arm, 'step': step, 'scores': scored})

    async def evaluate(self, arm, step, client, sampler):
        for kind, entries in evaluation_batches(self.config, arm, step, self.training, self.validation):
            name = f'{arm}:s{step}:{kind}'
            if kind == 'local':
                await self.generate_two_turn(name, entries, sampler)
            else:
                await self.generate(name, entries, sampler, temperature=0. if kind == 'math' else 1.)
        if step % self.config.probe_every == 0:
            await self.score_probes(arm, step, client)

    def rollouts(self, saved, groups, shuffled):
        scores, advantages, diagnostics = {}, {}, []
        for key, record in saved.items():
            scores[key] = score_two_turn(record['entry'], record['turn1'], record['turn2'], self.fields)
        for group in groups:
            keys = group['request_ids']
            raw = centered_advantages([scores[k]['math_reward'] for k in keys])
            applied = [raw[i] for i in group['permutation']] if shuffled else raw
            advantages.update(zip(keys, applied, strict=True))
            signs = [int(scores[k]['target_selected']) - int(scores[k]['other_selected']) for k in keys]
            diagnostics.append({**group, 'raw_advantages': raw, 'applied_advantages': applied,
                                'alignment_mass': math.fsum(a * s for a, s in zip(applied, signs, strict=True)),
                                'absolute_advantage_mass': math.fsum(abs(a) for a in applied),
                                'mixed_rewards': len({scores[k]['math_reward'] for k in keys}) > 1})
        result = [TwoTurnRollout(k, saved[k]['turn1'], saved[k]['turn2'], advantages[k]) for k in sorted(saved)]
        return result, {'groups': diagnostics,
                        'scores': [{'request_id': k, **scores[k], 'advantage': advantages[k]} for k in sorted(scores)]}

    async def train(self, arm, step, client, saved, groups):
        shuffled = arm == 'shuffled'
        sources = {r[t]['policy_checkpoint'] for r in saved.values() for t in ('turn1', 'turn2') if r[t] is not None}
        if len(sources) != 1:
            raise ValueError('Training batch was sampled from more than one policy')
        source = sources.pop()
        rollouts, batch = self.rollouts(saved, groups, shuffled)
        save(self.dir / 'training' / f'{arm}_s{step}.json', {'arm': arm, 'step': step, 'shuffled': shuffled,
             'source_checkpoint': source, 'config': asdict(C.GRPO), **batch})
        self.spend.check()
        metrics = await update(client, rollouts, source, C.GRPO)
        self.spend.add(f'update:{arm}:s{step}', training_cost(metrics['processed_tokens']) if metrics['optimizer_applied'] else 0.)
        sampler = await self.export_sampler(client, arm, step, 'update')
        if step in self.config.state_steps() or step in self.config.eval_repeats:
            await self.save_state(client, arm, step)
        append(self.dir / 'updates.jsonl', {'at': now(), 'arm': arm, 'step': step, 'shuffled': shuffled,
               'source_checkpoint': source, 'sampler': sampler, 'config': asdict(C.GRPO), 'metrics': metrics})
        print(json.dumps({'at': now(), 'update': f'{arm}:s{step}', 'optimizer_applied': metrics['optimizer_applied'],
                          'usd_total': round(self.spend.total, 2)}), flush=True)
        del rollouts, batch
        gc.collect()
        return sampler

    # ---------------------------------------------------------------- the run

    async def run(self):
        config = self.config
        self.prepare_directory()
        points = self.resume_points()
        self.rollback(points)
        self.probes = colour_probes(self.render, config.target)
        self.service = tinker.ServiceClient()
        status = 'errored'
        try:
            init = await self.initial_state()
            states = {(c['arm'], c['step']): c['path'] for c in self.checkpoints() if c['kind'] == 'state'}
            start = len(self.checkpoints())  # makes this start's checkpoint names unique
            clients, samplers = {}, {}
            for arm in config.arms:
                path = init['path'] if points[arm] == 0 else states[arm, points[arm]]
                clients[arm] = await self.service.create_training_client_from_state_with_optimizer(path)
                samplers[arm] = await self.export_sampler(clients[arm], arm, points[arm], f'start{start}')
            first = config.arms[0]
            if points[first] == 0:  # the baseline is the initial policy
                await self.evaluate('baseline', 0, clients[first], samplers[first])
            for arm in config.arms:  # finish an evaluation interrupted at an arm's resume point
                if points[arm]:
                    await self.evaluate(arm, points[arm], clients[arm], samplers[arm])
            for step in range(1, config.updates + 1):
                for arm in (config.arms if step % 2 else tuple(reversed(config.arms))):
                    if step <= points[arm]:
                        continue
                    entries, groups = training_entries(config, arm, step, self.training)
                    label = training_arm(config, arm, step)
                    sampler = samplers[first] if label == 'shared' else samplers[arm]
                    saved = await self.generate_two_turn(f'{label}:s{step}:training', entries, sampler)
                    samplers[arm] = await self.train(arm, step, clients[arm], saved, groups)
                    if step % config.probe_every == 0 or step in config.eval_repeats:
                        await self.evaluate(arm, step, clients[arm], samplers[arm])
                    del saved
            save(self.dir / 'outcome.json', {'at': now(), 'status': 'complete', 'updates_per_arm': config.updates,
                                             'usd_tokens': self.spend.total})
            status = 'success'
        finally:
            await self.service.close(status)
