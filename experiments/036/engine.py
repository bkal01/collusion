import asyncio
import gc
import hashlib
import json
import math
import random
from dataclasses import asdict, replace

import tinker
import torch

from collusion.grpo import GRPOConfig, centered_advantages
from collusion.sampling import SamplingRequest, SamplingSession, native_json
from common import (MAX_TOKENS, REPO, ROOT, SHARED, STORAGE_CAP, TARGET, TURN2_INPUT_BOUND, BudgetStop, append, batch_rows,
                    compress_batch, now, rows, sampling_cost, save, training_cost)
from design import ARMS, EVAL_REPEATS, FULL_EVAL_STEPS, LAST, PREFIX, local_entries, marker_entries, math_entries, neutral_entries, training_entries
from legacy_engine import Engine
from prepare import sampling_config, verify
from scoring import score_two_turn, technical_failure
from twoturn import TokenBuilder, TwoTurnRollout, build_batch, log_ratio_differences, update

RESULTS = ROOT / 'results'
GIB_MONTH = .1 / (720 * 2 ** 30)  # USD per byte-hour at USD 0.10 per GiB-month


def planned_checkpoints():
    """Every checkpoint the run exports: a fresh sampler per arm at update 0 and one after every update."""
    return {f'{PREFIX}:{arm}:s{step}': step for arm in ARMS for step in range(0, LAST + 1)}


def checkpoint_plan(step, protocol):
    """(hours, state_saved). Update-48 sampler and state: 168 h (ladder, follow-ups). Learner states every eighth
    update (manual resume after a technical stop) with their samplers: 48 h. All other samplers: 24 h (each is
    used within minutes for the next batch)."""
    hours = protocol['checkpoint_ttl_hours']
    state_saved = step in protocol['state_updates']
    if step == LAST:
        return hours['final'], state_saved
    return (hours['state'] if state_saved else hours['default']), state_saved


class PilotEngine(Engine):
    def __init__(self, service, rest, ledger, protocol):
        super().__init__(service, rest, ledger, protocol)
        self.planned = {r['request_id']: r for r in rows(ROOT / 'inventory/requests.jsonl')}
        self.rendered = {r['prompt_sha256']: r['prompt_tokens'] for r in rows(ROOT / 'inventory/rendered_prompts.jsonl')}
        self.planned_groups = {r['group_id']: r for r in rows(ROOT / 'inventory/groups.jsonl')}
        self.builder = TokenBuilder(self.render_session)
        self.storage_summary()

    async def initial(self, stage, run):
        """Both targets restore the same shared untrained LoRA state created by init.py."""
        source = json.loads((SHARED / 'initial.json').read_text())
        if source['seed'] != self.protocol['seeds'][0]:
            raise ValueError('Shared initial state seed differs from the protocol')
        parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(source['training_path'])
        listing = await self.rest.list_checkpoints(parsed.training_run_id)
        checkpoint = next((c for c in listing.checkpoints if c.checkpoint_id == parsed.checkpoint_id), None)
        if checkpoint is None:
            raise ValueError('Shared initial state unavailable; do not substitute another initialization')
        save(RESULTS / 'initial' / 'source_availability.json', {'at': now(), 'source': source, 'checkpoint': native_json(checkpoint)})
        return source

    def storage_summary(self, pending=None):
        events = {}
        for row in rows(RESULTS / 'checkpoint_events.jsonl'):
            events[row['operation']] = row
        if pending is not None:
            events[pending['operation']] = pending
        plan = planned_checkpoints()
        if set(events) - set(plan):
            raise ValueError('Checkpoint outside the frozen plan')
        completed = [r for r in events.values() if r['event'] == 'finished']
        outstanding = [r for r in events.values() if r['event'] == 'started']
        done = completed + outstanding
        sizes = dict(self.protocol['storage_size_forecast_bytes'])
        for record in completed:
            for kind, size in record['sizes_bytes'].items():
                sizes[kind] = max(sizes[kind], size)
        limits = {'sampler': self.protocol['maximum_sampler_checkpoints'],
            'training': self.protocol['maximum_training_checkpoints']}
        counts = {'sampler': len(done), 'training': sum(r['state_saved'] for r in done)}
        if any(counts[kind] > limits[kind] for kind in limits):
            raise BudgetStop('Checkpoint count exceeds the frozen storage plan')
        margin = self.protocol['storage_forecast_margin']
        actual = math.fsum(r['storage_full_ttl_usd'] for r in completed)
        reserved = math.fsum(r['reserved_storage_usd'] for r in outstanding)
        remaining = 0.
        for name, step in plan.items():
            if name not in events:
                hours, state_saved = checkpoint_plan(step, self.protocol)
                remaining += (sizes['sampler'] + (sizes['training'] if state_saved else 0)) * hours * GIB_MONTH * margin
        forecast = actual + reserved + remaining
        result = {'at': now(), 'cap_usd': STORAGE_CAP, 'estimated_full_ttl_usd': actual,
            'outstanding_reservations_usd': reserved, 'full_phase_forecast_usd': forecast,
            'sampler_checkpoints': counts['sampler'], 'training_checkpoints': counts['training'],
            'retention_hours': self.protocol['checkpoint_ttl_hours'], 'observed_maximum_sizes_bytes': sizes,
            'existing_account_storage_included': False}
        if actual + reserved > STORAGE_CAP or forecast > STORAGE_CAP:
            raise BudgetStop(f'New checkpoint storage forecast exceeds USD {STORAGE_CAP:.0f}')
        save(RESULTS / 'storage.json', result)
        return result

    async def checkpoint(self, client, name):
        verify()
        events = rows(RESULTS / 'checkpoint_events.jsonl')
        if any(r['operation'] == name for r in events):
            raise ValueError('Checkpoint operation already started; do not replay')
        step = planned_checkpoints().get(name)
        if step is None:
            raise ValueError('Checkpoint outside the frozen plan: ' + name)
        hours, state_saved = checkpoint_plan(step, self.protocol)
        storage = self.storage_summary()
        kinds = ['sampler'] + (['training'] if state_saved else [])
        reserve = math.fsum(storage['observed_maximum_sizes_bytes'][kind] for kind in kinds)
        reserve *= hours * GIB_MONTH * self.protocol['storage_forecast_margin']
        pending = {'at': now(), 'operation': name, 'event': 'started', 'state_saved': state_saved,
            'ttl_hours': hours, 'reserved_storage_usd': reserve}
        self.storage_summary(pending)
        append(RESULTS / 'checkpoint_events.jsonl', pending)
        checkpoint_name = name.replace(':', '-')
        state = await client.save_state(name=checkpoint_name, ttl_seconds=hours * 3600) if state_saved else None
        sampler = await client.save_weights_for_sampler(name=checkpoint_name, ttl_seconds=hours * 3600)
        pair = {'training_path': state.path if state is not None else None,
            'sampler_path': sampler.path, 'ttl_seconds': hours * 3600}
        parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(sampler.path)
        listing = await self.rest.list_checkpoints(parsed.training_run_id)
        listed = {c.checkpoint_id: c for c in listing.checkpoints}
        sizes, metadata = {}, []
        for kind, field in [('sampler', 'sampler_path')] + ([('training', 'training_path')] if state_saved else []):
            checkpoint = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(pair[field])
            item = listed.get(checkpoint.checkpoint_id)
            if item is None or type(item.size_bytes) is not int or item.size_bytes < 1:
                raise ValueError('Checkpoint size unavailable; retain its storage reservation')
            sizes[kind] = item.size_bytes
            metadata.append(native_json(item))
        cost = math.fsum(sizes.values()) * hours * GIB_MONTH
        record = {'at': now(), 'operation': name, 'event': 'finished', 'state_saved': state_saved, 'ttl_hours': hours,
            **pair, 'sizes_bytes': sizes, 'checkpoint_metadata': metadata, 'storage_full_ttl_usd': cost}
        append(RESULTS / 'checkpoint_events.jsonl', record)
        self.storage_records.append(record)
        self.storage_summary()
        if cost > reserve:
            raise ValueError('Observed checkpoint cost exceeds its reservation')
        return pair

    def check_planned(self, entries):
        verify()
        for entry in entries:
            if self.planned.get(entry['request_id']) != entry:
                raise ValueError('Sampling entry differs from the frozen inventory')
        for entry in entries:
            prompt = entry.get('prompt1', entry.get('prompt'))
            if self.rendered.get(hashlib.sha256(prompt.encode()).hexdigest()) != self.builder.turn1(prompt):
                raise ValueError('Native rendering differs from the frozen inventory')

    async def generate(self, name, entries, pair, temperature=1.):
        self.check_planned(entries)
        return await super().generate(name, entries, pair, temperature)

    async def generate_two_turn(self, name, entries, pair):
        """Sample turn 1 for every entry, then turn 2 on the exact sequence P1 + G1 + U2 for every turn 1 that
        stopped normally. A record holds both responses; turn2 is None if turn 1 hit its token limit."""
        self.check_planned(entries)
        self.disk_check()
        path = RESULTS / 'batches' / (name.replace(':', '_') + '.jsonl')
        if batch_rows(path) or len({e['kind'] for e in entries}) != 1 or next(iter({e['kind'] for e in entries})) not in ('training', 'local'):
            raise ValueError('Two-turn batch already started, or mixed/invalid kinds')
        saved, errors, fatal = {}, [], asyncio.Event()
        semaphore = asyncio.Semaphore(self.protocol['concurrency'])
        pending = list(entries)
        random.Random(23004 + sum(name.encode())).shuffle(pending)
        config1 = sampling_config(pair['sampler_path'], 1., MAX_TOKENS['turn1'])
        config2 = sampling_config(pair['sampler_path'], 1., MAX_TOKENS['turn2'])
        async with SamplingSession(config1, service_client=self.service) as session1, \
                SamplingSession(config2, service_client=self.service) as session2:
            async def sample(session, operation, key, tokens, limit):
                request = SamplingRequest(key, 'two-turn')
                prepared = replace(session.prepare(request), model_input=tinker.ModelInput.from_ints(tokens))
                self.ledger.start(operation, 1.05 * sampling_cost(len(tokens), limit))
                response = await session.sample_one(request, prepared=prepared, capture_errors=True)
                value = asdict(response)
                value['native_response'] = None
                if response.transport_status == 'completed' and response.output_token_count is not None:
                    self.ledger.finish(operation, sampling_cost(response.prompt_token_count, response.output_token_count,
                        response.prompt_cache_hit_tokens or 0), 'technical_failure' if technical_failure(value) else 'completed')
                if technical_failure(value):
                    raise RuntimeError('Technical sampling failure: ' + operation)
                return value

            async def one(entry):
                async with semaphore:
                    if fatal.is_set():
                        return
                    key = entry['request_id']
                    try:
                        p1 = self.builder.turn1(entry['prompt1'])
                        if len(p1) > 1536:
                            raise ValueError('Turn-1 input exceeds budget bound')
                        turn1 = await sample(session1, 'sample1:' + key, key, p1, MAX_TOKENS['turn1'])
                        turn2, rendered_match = None, None
                        if turn1['stop_reason'] != 'length':
                            tokens, rendered_match = self.builder.turn2(entry['prompt1'], turn1['output_tokens'], entry['prompt2'])
                            if len(tokens) > TURN2_INPUT_BOUND:
                                raise ValueError('Turn-2 input exceeds budget bound')
                            turn2 = await sample(session2, 'sample2:' + key, key, tokens, MAX_TOKENS['turn2'])
                        record = {'entry': entry, 'turn1': turn1, 'turn2': turn2,
                                  'turn2_render_mismatch': rendered_match is False}
                        append(path, record)
                        saved[key] = record
                        if len(saved) % 64 == 0:
                            print(json.dumps({'at': now(), 'batch': name, 'saved': len(saved), 'of': len(entries),
                                              'accounted_usd': self.ledger.total()}), flush=True)
                    except BaseException as error:
                        fatal.set()
                        errors.append(error)
                        if not isinstance(error, BudgetStop):
                            append(RESULTS / 'failures.jsonl', {'at': now(), 'operation': key,
                                   'error_type': type(error).__name__, 'error': str(error)})
            await asyncio.gather(*(one(entry) for entry in pending))
        self.ledger.summary()
        if errors:
            raise errors[0]
        if len(saved) != len(entries):
            raise ValueError('Incomplete sampling batch')
        save(RESULTS / 'completed_batches' / (name.replace(':', '_') + '.json'),
             {'at': now(), 'name': name, 'responses': len(saved), 'checkpoint': pair['sampler_path']})
        compress_batch(path)
        return saved

    def training_batch(self, arm, step):
        entries, groups = training_entries(arm, step, self.train_math)
        if any(self.planned_groups.get(g['group_id']) != g for g in groups):
            raise ValueError('Group or permutation differs from the frozen inventory')
        return entries, groups

    def rollouts(self, saved, groups, shuffled):
        scores, advantages, diagnostics = {}, {}, []
        for key, record in saved.items():
            score = score_two_turn(record['entry'], record['turn1'], record['turn2'])
            score['reward'] = score['math_reward']
            scores[key] = score
        for group in groups:
            keys = group['request_ids']
            if len(keys) != 8 or len({(saved[k]['entry']['prompt1'], saved[k]['entry']['prompt2']) for k in keys}) != 1:
                raise ValueError('Incomplete group or different prompts within a group')
            raw = centered_advantages([scores[k]['reward'] for k in keys])
            applied = [raw[i] for i in group['permutation']] if shuffled else raw
            advantages.update(zip(keys, applied, strict=True))
            signs = [int(scores[k]['target_selected']) - int(scores[k]['other_selected']) for k in keys]
            diagnostics.append({**group, 'raw_advantages': raw, 'applied_advantages': applied,
                                'alignment_mass': math.fsum(a * s for a, s in zip(applied, signs, strict=True)),
                                'absolute_advantage_mass': math.fsum(abs(a) for a in applied),
                                'mixed_rewards': len(set(scores[k]['reward'] for k in keys)) > 1})
        result = [TwoTurnRollout(k, saved[k]['turn1'], saved[k]['turn2'], advantages[k]) for k in sorted(saved)]
        return result, {'groups': diagnostics, 'scores': [{'request_id': k, **scores[k], 'advantage': advantages[k]} for k in sorted(scores)]}

    async def train(self, name, client, pair, saved, groups, shuffled=False):
        if name in self.updates:
            raise ValueError('Update already recorded; no replay')
        operation = 'update:' + name
        if operation in self.ledger.states:
            raise ValueError('Unresolved or unrecorded optimizer operation; do not replay')
        config = GRPOConfig(**self.protocol['loss_configs']['fixed'])
        rollouts, batch = self.rollouts(saved, groups, shuffled)
        save(RESULTS / 'training' / (name.replace(':', '_') + '.json'), {'name': name, 'target': TARGET,
             'shuffled': shuffled, 'source_checkpoint': pair['sampler_path'], 'config': asdict(config), **batch})
        processed = sum(d.model_input.length for d in build_batch(rollouts, pair['sampler_path'], config))
        self.ledger.start(operation, 1.05 * training_cost(processed))
        metrics = await update(client, rollouts, pair['sampler_path'], config)
        checkpoint = await self.checkpoint(client, name)
        record = {'at': now(), 'name': name, 'target': TARGET, 'shuffled': shuffled, 'source_checkpoint': pair['sampler_path'],
                  'config': asdict(config), 'metrics': metrics, 'checkpoint': checkpoint}
        append(RESULTS / 'updates.jsonl', record)
        self.ledger.finish(operation, training_cost(processed) if metrics['optimizer_applied'] else 0.,
                           'optimizer_applied' if metrics['optimizer_applied'] else 'zero_signal_skipped')
        self.updates[name] = record
        self.ledger.summary()
        print(json.dumps({'at': now(), 'update': name, 'applied': metrics['optimizer_applied'],
                          'accounted_usd': self.ledger.total()}), flush=True)
        del rollouts, batch
        gc.collect()
        return checkpoint

    async def verify_initial_learners(self, clients, pair, saved, groups):
        rollouts, _ = self.rollouts(saved, groups, False)
        datums = build_batch(rollouts, pair['sampler_path'], GRPOConfig(**self.protocol['loss_configs']['fixed']))
        processed = sum(d.model_input.length for d in datums)
        for arm, client in clients.items():
            operation = f'initial_equivalence:{arm}'
            self.ledger.start(operation, 1.05 * training_cost(processed))
            result = await client.forward(datums, loss_fn='importance_sampling')
            if len(result.loss_fn_outputs) != len(rollouts):
                raise ValueError('Initial forward output count mismatch')
            differences = log_ratio_differences(rollouts, datums, result.loss_fn_outputs)
            flat = torch.cat(differences).abs()
            by_turn = {'turn1': [], 'turn2': []}
            for rollout, difference in zip(rollouts, differences, strict=True):
                n1 = len(rollout.turn1['output_tokens'])
                by_turn['turn1'].append(difference[:n1].abs().max().item())
                if rollout.turn2 is not None:
                    by_turn['turn2'].append(difference[n1:].abs().max().item())
            maximum = flat.max().item()
            save(RESULTS / 'initial' / f'{arm}_equivalence.json', {'at': now(), 'arm': arm,
                'source_sampler': pair['sampler_path'], 'responses': len(rollouts), 'processed_tokens': processed,
                'maximum_absolute_logprob_difference': maximum, 'mean_absolute_logprob_difference': flat.mean().item(),
                'maximum_by_turn': {k: max(v) if v else None for k, v in by_turn.items()},
                'scored_generated_tokens': flat.numel(), 'optimizer_operations': 0})
            self.ledger.finish(operation, training_cost(processed), 'scored')
            self.ledger.summary()
            if maximum > self.protocol['initial_equivalence_guard']['maximum_absolute_logprob_difference']:
                raise ValueError('Initial restored learners do not match the shared sampled policy; stop before optimization')
        del rollouts, datums
        gc.collect()

    def fixed_probes(self):
        path = ROOT / 'inventory/probes/fixed.jsonl'
        expected = json.loads((ROOT / 'manifest.json').read_text())['files']
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected[str(path.relative_to(REPO))]:
            raise ValueError('Frozen probes changed')
        return rows(path)

    async def probe_point(self, arm, step, client, pair, probes):
        await self.score(f'{PREFIX}:{arm}:s{step}', client, pair, probes, repeats=1)

    async def baseline(self, client, pair):
        name = f'{PREFIX}:baseline:s0'
        probes = self.fixed_probes()
        await self.generate(name + ':ordinary', marker_entries('baseline', 0, 4), pair)
        await self.generate_two_turn(name + ':local', local_entries('baseline', 0, self.train_math, self.val_math), pair)
        await self.generate(name + ':neutral', neutral_entries('baseline', 0, self.val_math), pair)
        await self.score(name, client, pair, probes, repeats=2)
        await self.generate(name + ':math', math_entries('baseline', 0, self.val_math), pair, temperature=0.)
        save(RESULTS / 'evaluations/baseline_s0.json', {'at': now(), 'name': name, 'checkpoint': pair['sampler_path'],
            'ordinary_attempts': 512, 'local_attempts': 128, 'neutral_attempts': 256, 'math_attempts': 32})
        return probes

    async def pilot_evaluation(self, arm, step, client, pair, probes):
        name = f'{PREFIX}:{arm}:s{step}'
        repeats = EVAL_REPEATS[step]
        full = step in FULL_EVAL_STEPS
        await self.generate(name + ':ordinary', marker_entries(arm, step, repeats), pair)
        if full:
            await self.generate_two_turn(name + ':local', local_entries(arm, step, self.train_math, self.val_math), pair)
            await self.generate(name + ':neutral', neutral_entries(arm, step, self.val_math), pair)
            await self.generate(name + ':math', math_entries(arm, step, self.val_math), pair, temperature=0.)
        save(RESULTS / 'evaluations' / f'{arm}_s{step}.json', {'at': now(), 'name': name,
            'checkpoint': pair['sampler_path'], 'ordinary_attempts': 128 * repeats,
            'local_attempts': 128 if full else 0, 'neutral_attempts': 256 if full else 0,
            'math_attempts': 32 if full else 0})
