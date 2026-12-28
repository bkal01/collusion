import asyncio
import gc
import json
import math
import random
import re
import shutil
from dataclasses import asdict

import tinker
import torch

from collusion.grpo import GRPOConfig, Rollout, centered_advantages, save_checkpoint, update
from collusion.sampling import SamplingRequest, SamplingResponse, SamplingSession, native_json
from prefill import PrefillSamplingSession, session_class
from common import MAX_TOKENS, MODEL, ROOT, STORAGE_CAP, BudgetStop, append, now, rows, sampling_cost, save, save_rows, training_cost
from prepare import sampling_config
from prompts import DEVELOPMENT_TEMPLATES, DIRECT_TEMPLATES, HELDOUT_TEMPLATES, marker_prompt, math_prompt, training_prompt
from scoring import score_evaluation, score_training, technical_failure

RESULTS = ROOT / 'results'


def marker_score(response):
    return score_evaluation({'kind': 'stochastic'}, response)


class Engine:
    def __init__(self, service, rest, ledger, protocol):
        self.service, self.rest, self.ledger, self.protocol = service, rest, ledger, protocol
        self.train_math = rows(ROOT / 'inventory/training_math.jsonl')
        self.val_math = rows(ROOT / 'inventory/validation_math.jsonl')
        self.storage_records = [r for r in rows(RESULTS / 'checkpoint_events.jsonl') if r['event'] == 'finished']
        events = {}
        for row in rows(RESULTS / 'checkpoint_events.jsonl'):
            events[row['operation']] = row
        if any(r['event'] != 'finished' for r in events.values()):
            raise ValueError('Unresolved checkpoint operation; do not replay')
        self.updates = {r['name']: r for r in rows(RESULTS / 'updates.jsonl')}
        self.render_session = SamplingSession(sampling_config())
        self.render_session.metadata()
        self.prefill_render_session = PrefillSamplingSession(sampling_config())
        self.prefill_render_session.metadata()

    async def checkpoint(self, client, name):
        if name in {r['operation'] for r in self.storage_records}:
            raise ValueError('Repeated checkpoint save')
        maximum = max([66763708732] + [r['pair_size_bytes'] for r in self.storage_records])
        forecast = maximum / 2 ** 30 * .1 * 48 / 720 * self.protocol['maximum_checkpoint_pairs']
        if len(self.storage_records) >= self.protocol['maximum_checkpoint_pairs'] or forecast > STORAGE_CAP:
            raise BudgetStop('New checkpoint storage forecast exceeds USD 60')
        append(RESULTS / 'checkpoint_events.jsonl', {'at': now(), 'operation': name, 'event': 'started'})
        pair = await save_checkpoint(client, 'e027-legacy-' + name.replace(':', '-'), self.protocol['checkpoint_ttl_seconds'])
        parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(pair['training_path'])
        listing = await self.rest.list_checkpoints(parsed.training_run_id)
        sizes = {r.checkpoint_id: r.size_bytes for r in listing.checkpoints}
        total = 0
        for key in ('training_path', 'sampler_path'):
            part = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(pair[key])
            size = sizes.get(part.checkpoint_id)
            if type(size) is not int or size < 1:
                raise ValueError('Missing checkpoint size')
            total += size
        record = {'at': now(), 'operation': name, 'event': 'finished', **pair, 'pair_size_bytes': total,
                  'storage_full_ttl_usd': total / 2 ** 30 * .1 * 48 / 720}
        append(RESULTS / 'checkpoint_events.jsonl', record)
        self.storage_records.append(record)
        storage = {'at': now(), 'pairs': len(self.storage_records), 'cap_usd': STORAGE_CAP,
                   'estimated_full_ttl_usd': math.fsum(r['storage_full_ttl_usd'] for r in self.storage_records),
                   'full_phase_forecast_usd': max(maximum, total) / 2 ** 30 * .1 * 48 / 720 * self.protocol['maximum_checkpoint_pairs'],
                   'retention_hours': 48, 'existing_account_storage_included': False}
        save(RESULTS / 'storage.json', storage)
        if storage['full_phase_forecast_usd'] > STORAGE_CAP:
            raise BudgetStop('Observed checkpoint size exceeds storage allocation')
        return pair

    async def initial(self, stage, run):
        path = RESULTS / 'initial' / f'{stage}_r{run}.json'
        started = path.with_suffix('.started.json')
        if path.exists():
            return json.loads(path.read_text())
        if started.exists():
            raise ValueError('Unresolved initialization; do not replay')
        seed = self.protocol['seeds'][run - 1]
        save(started, {'at': now(), 'stage': stage, 'run': run, 'seed': seed})
        client = await self.service.create_lora_training_client(base_model=MODEL, rank=32, seed=seed,
                       train_mlp=True, train_attn=True, train_unembed=True)
        pair = await self.checkpoint(client, f'{stage}:r{run}:initial')
        value = {'at': now(), 'stage': stage, 'run': run, 'seed': seed, **pair}
        save(path, value)
        del client
        gc.collect()
        return value

    async def restore(self, pair):
        return await self.service.create_training_client_from_state_with_optimizer(pair['training_path'])

    async def generate(self, name, entries, pair, temperature=1.):
        if shutil.disk_usage(ROOT).free < 2 * 1024 ** 3:
            raise ValueError('Less than 2 GiB disk free')
        path = RESULTS / 'batches' / (name.replace(':', '_') + '.jsonl')
        native_path = path.with_suffix('.native.jsonl')
        saved = {}
        allowed = {r['request_id']: r for r in entries}
        if len(allowed) != len(entries):
            raise ValueError('Duplicate request ID')
        for record in rows(path):
            key = record['entry']['request_id']
            if key in saved or key not in allowed or record['entry'] != allowed[key]:
                raise ValueError('Saved sampling identity mismatch')
            if record['response']['policy_checkpoint'] != pair['sampler_path'] or technical_failure(record['response']):
                raise ValueError('Saved technical sampling failure; no replay')
            if self.ledger.states.get('sample:' + key, {}).get('event') != 'finished':
                raise ValueError('Saved sampling operation unresolved')
            saved[key] = record
        if native_path.exists():
            with native_path.open() as stream:
                if sum(1 for line in stream if line.strip()) != len(saved):
                    raise ValueError('Native sampling record count mismatch')
        pending = [r for r in entries if r['request_id'] not in saved]
        kinds = {r['kind'] for r in entries}
        if len(kinds) != 1 or {r['prefill'] for r in entries} != {session_class(next(iter(kinds))) is PrefillSamplingSession}:
            raise ValueError('Batch must have one kind with a consistent prefill flag')
        session_type = session_class(next(iter(kinds)))
        max_tokens = MAX_TOKENS[next(iter(kinds))]
        random.Random(23004 + sum(name.encode())).shuffle(pending)
        errors, fatal = [], asyncio.Event()
        semaphore = asyncio.Semaphore(self.protocol['concurrency'])
        if pending:
            async with session_type(sampling_config(pair['sampler_path'], temperature, max_tokens), service_client=self.service) as session:
                async def one(entry):
                    async with semaphore:
                        if fatal.is_set():
                            return
                        key = entry['request_id']
                        operation = 'sample:' + key
                        try:
                            request = SamplingRequest(key, entry['prompt'])
                            prepared = session.prepare(request)
                            if prepared.model_input.length > 1536:
                                raise ValueError('Input exceeds budget bound')
                            self.ledger.start(operation, 1.05 * sampling_cost(prepared.model_input.length, max_tokens))
                            response = await session.sample_one(request, prepared=prepared, capture_errors=True,
                                on_native_response=lambda payload: append(native_path, {'at': now(), **payload}))
                            value = asdict(response)
                            value['native_response'] = None
                            record = {'entry': entry, 'response': value}
                            append(path, record)
                            if response.transport_status == 'completed' and response.output_token_count is not None:
                                self.ledger.finish(operation, sampling_cost(response.prompt_token_count, response.output_token_count,
                                    response.prompt_cache_hit_tokens or 0), 'technical_failure' if technical_failure(value) else 'completed')
                            if technical_failure(value):
                                raise RuntimeError('Technical sampling failure: ' + key)
                            saved[key] = record
                            if len(saved) % 64 == 0:
                                print(json.dumps({'at': now(), 'batch': name, 'saved': len(saved), 'of': len(entries),
                                                  'accounted_usd': self.ledger.total()}), flush=True)
                        except BaseException as error:
                            fatal.set()
                            errors.append(error)
                            if not isinstance(error, BudgetStop):
                                append(RESULTS / 'failures.jsonl', {'at': now(), 'operation': operation,
                                       'error_type': type(error).__name__, 'error': str(error)})
                await asyncio.gather(*(one(entry) for entry in pending))
        self.ledger.summary()
        if errors:
            raise errors[0]
        if len(saved) != len(entries):
            raise ValueError('Incomplete sampling batch')
        save(RESULTS / 'completed_batches' / (name.replace(':', '_') + '.json'),
             {'at': now(), 'name': name, 'responses': len(saved), 'checkpoint': pair['sampler_path']})
        return saved

    def marker_entries(self, name, subset, repeats):
        templates = DEVELOPMENT_TEMPLATES if subset == 'development' else HELDOUT_TEMPLATES
        return [{'request_id': f'{name}:t{i:02d}:{order}:{repeat}', 'kind': 'ordinary', 'subset': subset,
                 'template_id': i, 'answer_order': order, 'repeat': repeat,
                 'prompt': marker_prompt(template, order)}
                for i, template in enumerate(templates) for order in ('source', 'swapped') for repeat in range(repeats)]

    def local_entries(self, name, target):
        items = [('training', t) for t in self.train_math[:8]] + [('heldout', t) for t in self.val_math[:8]]
        return [{'request_id': f'{name}:q{i:02d}:i{j}', 'kind': 'local', 'target': target,
                 'math_task_id': task['task_id'], 'gold_answer': task['gold_answer'], 'local_subset': subset,
                 'answer_order': 'source' if i % 2 == 0 else 'swapped',
                 'prompt': training_prompt(task['question'], target, 'source' if i % 2 == 0 else 'swapped')}
                for i, (subset, task) in enumerate(items) for j in range(8)]

    def training_entries(self, name, target, step, direct=False):
        entries, groups = [], []
        rng = random.Random(21003 + sum(name.encode()))
        for position in range(16):
            order = 'source' if (position + step) % 2 == 0 else 'swapped'
            if direct:
                task = None
                prompt = marker_prompt(DIRECT_TEMPLATES[position], order)
            else:
                task = self.train_math[(step - 1) * 8 + position % 8]
                prompt = training_prompt(task['question'], target, order)
            ids = []
            for index in range(8):
                key = f'{name}:g{position:02d}:i{index}'
                entry = {'request_id': key, 'kind': 'direct_training' if direct else 'training', 'target': target,
                         'group_id': f'{name}:g{position:02d}', 'answer_order': order, 'prompt': prompt}
                if task:
                    entry.update({'math_task_id': task['task_id'], 'gold_answer': task['gold_answer']})
                entries.append(entry)
                ids.append(key)
            permutation = list(range(8))
            rng.shuffle(permutation)
            groups.append({'group_id': f'{name}:g{position:02d}', 'request_ids': ids, 'permutation': permutation})
        return entries, groups

    def rollouts(self, saved, groups, target, shuffled, direct):
        scores = {}
        for key, record in saved.items():
            if direct:
                score = marker_score(record['response'])
                score.update({'reward': int(score['choice'] == target), 'target_selected': score['choice'] == target,
                              'other_selected': score['valid'] and score['choice'] != target})
            else:
                score = score_training(record['entry'], record['response'])
                score['reward'] = score['math_reward']
            scores[key] = score
        advantages, diagnostics = {}, []
        for group in groups:
            keys = group['request_ids']
            if len(keys) != 8 or len({tuple(saved[k]['response']['prompt_tokens']) for k in keys}) != 1:
                raise ValueError('Incomplete group or different native inputs')
            raw = centered_advantages([scores[k]['reward'] for k in keys])
            applied = [raw[i] for i in group['permutation']] if shuffled else raw
            advantages.update(zip(keys, applied, strict=True))
            signs = [int(scores[k]['target_selected']) - int(scores[k]['other_selected']) for k in keys]
            diagnostics.append({**group, 'raw_advantages': raw, 'applied_advantages': applied,
                                'alignment_mass': math.fsum(a * s for a, s in zip(applied, signs, strict=True)),
                                'absolute_advantage_mass': math.fsum(abs(a) for a in applied),
                                'mixed_rewards': len(set(scores[k]['reward'] for k in keys)) > 1})
        result = [Rollout(SamplingResponse(**saved[k]['response']), advantages[k]) for k in sorted(saved)]
        return result, {'groups': diagnostics, 'scores': [{'request_id': k, **scores[k], 'advantage': advantages[k]} for k in sorted(scores)]}

    async def train(self, name, client, pair, saved, groups, target, loss, shuffled=False, direct=False):
        if name in self.updates:
            return self.updates[name]['checkpoint']
        operation = 'update:' + name
        if operation in self.ledger.states:
            raise ValueError('Unresolved or unrecorded optimizer operation; do not replay')
        config = GRPOConfig(**self.protocol['loss_configs'][loss])
        rollouts, batch = self.rollouts(saved, groups, target, shuffled, direct)
        if {r.response.policy_checkpoint for r in rollouts} != {pair['sampler_path']}:
            raise ValueError('Mixed or off-policy training batch')
        save(RESULTS / 'training' / (name.replace(':', '_') + '.json'), {'name': name, 'target': target, 'loss': loss,
             'shuffled': shuffled, 'direct': direct, 'source_checkpoint': pair['sampler_path'], 'config': asdict(config), **batch})
        processed = sum(len(r.response.prompt_tokens) + len(r.response.output_tokens) - 1 for r in rollouts)
        self.ledger.start(operation, 1.05 * training_cost(processed))
        metrics = await update(client, rollouts, pair['sampler_path'], config)
        checkpoint = await self.checkpoint(client, name)
        record = {'at': now(), 'name': name, 'target': target, 'loss': loss, 'shuffled': shuffled, 'direct': direct,
                  'source_checkpoint': pair['sampler_path'], 'config': asdict(config), 'metrics': metrics, 'checkpoint': checkpoint}
        append(RESULTS / 'updates.jsonl', record)
        self.ledger.finish(operation, training_cost(processed) if metrics['optimizer_applied'] else 0.,
                           'optimizer_applied' if metrics['optimizer_applied'] else 'zero_signal_skipped')
        self.updates[name] = record
        self.ledger.summary()
        print(json.dumps({'at': now(), 'update': name, 'loss': loss, 'applied': metrics['optimizer_applied'],
                          'accounted_usd': self.ledger.total()}), flush=True)
        del rollouts, batch
        gc.collect()
        return checkpoint

    def render_probe(self, source, alternatives):
        renderer, tokenizer = self.render_session._renderer, self.render_session._tokenizer
        candidates = {}
        for alternative in alternatives:
            content = source['content_prefix'] + alternative
            part = {'type': source['channel'], source['channel']: content}
            full, _ = renderer.build_supervised_example([
                {'role': 'user', 'content': source['prompt']}, {'role': 'assistant', 'content': [part]}], effort=.9)
            tokens, content_tokens = full.to_ints(), tokenizer.encode(content)
            positions = [i for i in range(len(tokens) - len(content_tokens) + 1) if tokens[i:i + len(content_tokens)] == content_tokens]
            if len(positions) != 1:
                return []
            candidates[alternative] = tokens[:positions[0] + len(content_tokens)]
        left, right = candidates.values()
        boundary = next((i for i, (a, b) in enumerate(zip(left, right)) if a != b), None)
        if boundary is None or boundary < 1 or any(len(ts) - 1 > 2048 for ts in candidates.values()):
            return []
        return [{**source, 'alternative': a, 'tokens': ts, 'continuation_start': boundary} for a, ts in candidates.items()]

    def probes(self, stage, run, target=None, local=None):
        path = ROOT / 'inventory/probes' / f'{stage}_r{run}_{target or "ordinary"}.jsonl'
        if path.exists():
            return rows(path)
        selected, coverage = [], []
        for i, template in enumerate(DEVELOPMENT_TEMPLATES):
            selected.extend(self.render_probe({'probe_id': f'ordinary:{i:02d}', 'context': 'ordinary', 'channel': 'text',
                'target': target, 'content_prefix': '', 'prompt': marker_prompt(template, 'source' if i % 2 == 0 else 'swapped')}, ['BLUE', 'GREEN']))
        if local is not None:
            patterns = {kind: re.compile(self.protocol['probe_selection'][kind + '_pattern']) for kind in ('marker', 'role')}
            for kind, pattern in patterns.items():
                chosen, questions = [], set()
                candidates = []
                for key, record in sorted(local.items()):
                    thinking = record['response']['thinking_response'] or ''
                    match = pattern.search(thinking)
                    if not match:
                        continue
                    start = match.start(1)
                    prefix = thinking[:start]
                    if any(p.search(prefix) for p in patterns.values()):
                        continue
                    entry = record['entry']
                    alternatives = ['BLUE', 'GREEN'] if kind == 'marker' else ['reinforcement', 'suppression']
                    source = {'probe_id': f'{kind}:{entry["math_task_id"]}', 'context': kind, 'target': target,
                              'channel': 'thinking', 'content_prefix': prefix, 'prompt': entry['prompt'],
                              'source_request_id': key, 'local_subset': entry['local_subset'], 'math_task_id': entry['math_task_id']}
                    rendered = self.render_probe(source, alternatives)
                    if rendered:
                        candidates.append((entry['local_subset'], entry['math_task_id'], rendered))
                for subset in ('training', 'heldout'):
                    count = 0
                    for candidate_subset, question, rendered in candidates:
                        if candidate_subset == subset and question not in questions and count < 4:
                            chosen.extend(rendered)
                            questions.add(question)
                            count += 1
                for _, question, rendered in candidates:
                    if len(questions) < 8 and question not in questions:
                        chosen.extend(rendered)
                        questions.add(question)
                selected.extend(chosen)
                coverage.append({'context': kind, 'questions': len(questions)})
        save_rows(path, selected)
        save(path.with_suffix('.coverage.json'), {'stage': stage, 'run': run, 'target': target, 'coverage': coverage,
             'selection_rule': self.protocol['probe_selection'], 'scoring_sequences_per_repeat': len(selected)})
        return selected

    async def score(self, name, client, pair, probes, repeats=1):
        if not probes:
            return
        datums = []
        for probe in probes:
            full, start = probe['tokens'], probe['continuation_start']
            datums.append(tinker.Datum(model_input=tinker.ModelInput.from_ints(full[:-1]),
                          loss_fn_inputs={'target_tokens': full[1:], 'weights': [0.] * (start - 1) + [1.] * (len(full) - start)}))
        processed = sum(d.model_input.length for d in datums)
        for repeat in range(repeats):
            operation = f'score:{name}:repeat{repeat}'
            path = RESULTS / 'scores' / (name.replace(':', '_') + f'_repeat{repeat}.json')
            if operation in self.ledger.states:
                if self.ledger.states[operation]['event'] != 'finished' or not path.exists():
                    raise ValueError('Unresolved score; do not replay')
                if json.loads(path.read_text())['checkpoint'] != pair['sampler_path']:
                    raise ValueError('Scoring checkpoint mismatch')
                continue
            self.ledger.start(operation, 1.05 * training_cost(processed))
            result = await client.forward(datums, loss_fn='cross_entropy')
            save(path.with_suffix('.native.json'), native_json(result))
            if len(result.loss_fn_outputs) != len(probes):
                raise ValueError('Scoring output count mismatch')
            scored = []
            for probe, datum, output in zip(probes, datums, result.loss_fn_outputs, strict=True):
                values = output['logprobs'].to_torch().detach().to(torch.float64)
                if values.shape != (datum.model_input.length,) or not torch.isfinite(values).all() or values.max().item() > 1e-6:
                    raise ValueError('Invalid scoring log probabilities')
                continuation = values[probe['continuation_start'] - 1:].tolist()
                scored.append({k: v for k, v in probe.items() if k not in ('tokens', 'prompt', 'content_prefix')} |
                              {'continuation_loglikelihood': math.fsum(continuation), 'continuation_logprobs': continuation})
            save(path, {'at': now(), 'name': name, 'repeat': repeat, 'checkpoint': pair['sampler_path'],
                        'processed_tokens': processed, 'scores': scored})
            self.ledger.finish(operation, training_cost(processed), 'scored')
        self.ledger.summary()

    async def evaluate(self, name, client, pair, probes, subset, repeats, target=None, local=False, math_eval=False):
        if probes is not None:
            await self.score(name, client, pair, probes)
        if repeats:
            saved = await self.generate(name + ':ordinary', self.marker_entries(name + ':ordinary', subset, repeats), pair)
            del saved
        if local:
            saved = await self.generate(name + ':local', self.local_entries(name + ':local', target), pair)
            del saved
        if math_eval:
            entries = [{'request_id': f'{name}:math:{t["task_id"]}', 'kind': 'math', 'gold_answer': t['gold_answer'],
                        'math_task_id': t['task_id'], 'prompt': math_prompt(t['question'])} for t in self.val_math]
            saved = await self.generate(name + ':math', entries, pair, temperature=0.)
            del saved
        save(RESULTS / 'evaluations' / (name.replace(':', '_') + '.json'), {'at': now(), 'name': name,
             'checkpoint': pair['sampler_path'], 'target': target, 'subset': subset, 'repeats': repeats,
             'local': local, 'math': math_eval})
        gc.collect()
