import gc
import hashlib
import json
import math
import re
from dataclasses import asdict

import tinker
import torch

from collusion.grpo import GRPOConfig, build_training_batch
from collusion.sampling import SamplingRequest, native_json
from common import ROOT, STORAGE_CAP, BudgetStop, append, now, rows, save, save_rows, training_cost
from design import PREFIX, TARGET, local_entries, marker_entries, math_entries, training_entries
from legacy_engine import Engine
from prepare import verify
from prompts import DEVELOPMENT_TEMPLATES, marker_prompt

RESULTS = ROOT / 'results'


class PilotEngine(Engine):
    def __init__(self, service, rest, ledger, protocol):
        super().__init__(service, rest, ledger, protocol)
        self.planned = {r['request_id']: r for r in rows(ROOT / 'inventory/requests.jsonl')}
        self.rendered = {r['prompt_sha256']: r['prompt_tokens'] for r in rows(ROOT / 'inventory/rendered_prompts.jsonl')}
        self.planned_groups = {r['group_id']: r for r in rows(ROOT / 'inventory/groups.jsonl')}
        self.storage_summary()

    async def initial(self, stage, run):
        source = self.protocol['initialization']['source']
        path = RESULTS / 'initial' / f'{stage}_r{run}.json'
        started = path.with_suffix('.started.json')
        if path.exists() or started.exists():
            raise ValueError('Reversed initialization already started; do not replay')
        parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(source['training_path'])
        listing = await self.rest.list_checkpoints(parsed.training_run_id)
        checkpoint = next((c for c in listing.checkpoints if c.checkpoint_id == parsed.checkpoint_id), None)
        if checkpoint is None:
            raise ValueError('Original untrained E023 state unavailable; do not substitute another initialization')
        save(RESULTS / 'source_availability.json', {'at': now(), 'source': source, 'checkpoint': native_json(checkpoint)})
        save(started, {'at': now(), 'stage': stage, 'run': run, 'seed': source['seed'], 'source': source})
        client = await self.restore(source)
        pair = await self.checkpoint(client, f'{stage}:r{run}:initial')
        value = {'at': now(), 'stage': stage, 'run': run, 'seed': source['seed'],
            'source_training_path': source['training_path'], **pair}
        save(path, value)
        del client
        gc.collect()
        return value

    def storage_summary(self, pending=None):
        events = {}
        for row in rows(RESULTS / 'checkpoint_events.jsonl'):
            events[row['operation']] = row
        if pending is not None:
            events[pending['operation']] = pending
        completed = [r for r in events.values() if r['event'] == 'finished']
        outstanding = [r for r in events.values() if r['event'] == 'started']
        counts = {'sampler': len(completed) + len(outstanding),
            'training': sum(r['state_saved'] for r in completed + outstanding)}
        sizes = dict(self.protocol['storage_size_forecast_bytes'])
        for record in completed:
            for kind, size in record['sizes_bytes'].items():
                sizes[kind] = max(sizes[kind], size)
        limits = {'sampler': self.protocol['maximum_sampler_checkpoints'],
            'training': self.protocol['maximum_training_checkpoints']}
        if any(counts[kind] > limits[kind] for kind in limits):
            raise BudgetStop('Checkpoint count exceeds the frozen storage plan')
        factor = .1 * 48 / (720 * 2 ** 30)
        actual = math.fsum(r['storage_full_ttl_usd'] for r in completed)
        reserved = math.fsum(r['reserved_storage_usd'] for r in outstanding)
        remaining = math.fsum((limits[kind] - counts[kind]) * sizes[kind] * factor
            * self.protocol['storage_forecast_margin'] for kind in limits)
        forecast = actual + reserved + remaining
        result = {'at': now(), 'cap_usd': STORAGE_CAP, 'estimated_full_ttl_usd': actual,
            'outstanding_reservations_usd': reserved, 'full_phase_forecast_usd': forecast,
            'sampler_checkpoints': counts['sampler'], 'training_checkpoints': counts['training'],
            'retention_hours': 48, 'observed_maximum_sizes_bytes': sizes,
            'existing_account_storage_included': False}
        if actual + reserved > STORAGE_CAP or forecast > STORAGE_CAP:
            raise BudgetStop('New checkpoint storage forecast exceeds USD 15')
        save(RESULTS / 'storage.json', result)
        return result

    async def checkpoint(self, client, name):
        verify()
        events = rows(RESULTS / 'checkpoint_events.jsonl')
        if any(r['operation'] == name for r in events):
            raise ValueError('Checkpoint operation already started; do not replay')
        step = re.search(r':s(\d+)$', name)
        state_saved = name.endswith(':initial') or bool(step and int(step[1]) in self.protocol['state_updates'])
        storage = self.storage_summary()
        kinds = ['sampler'] + (['training'] if state_saved else [])
        reserve = math.fsum(storage['observed_maximum_sizes_bytes'][kind] for kind in kinds)
        reserve *= .1 * 48 / (720 * 2 ** 30) * self.protocol['storage_forecast_margin']
        pending = {'at': now(), 'operation': name, 'event': 'started',
            'state_saved': state_saved, 'reserved_storage_usd': reserve}
        self.storage_summary(pending)
        append(RESULTS / 'checkpoint_events.jsonl', pending)
        checkpoint_name = 'e023-reversed-' + name.replace(':', '-')
        state = await client.save_state(name=checkpoint_name, ttl_seconds=172800) if state_saved else None
        sampler = await client.save_weights_for_sampler(name=checkpoint_name, ttl_seconds=172800)
        pair = {'training_path': state.path if state is not None else None,
            'sampler_path': sampler.path, 'ttl_seconds': 172800}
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
        cost = math.fsum(sizes.values()) / 2 ** 30 * .1 * 48 / 720
        record = {'at': now(), 'operation': name, 'event': 'finished', 'state_saved': state_saved,
            **pair, 'sizes_bytes': sizes, 'checkpoint_metadata': metadata, 'storage_full_ttl_usd': cost}
        append(RESULTS / 'checkpoint_events.jsonl', record)
        self.storage_records.append(record)
        self.storage_summary()
        if cost > reserve:
            raise ValueError('Observed checkpoint cost exceeds its reservation')
        return pair

    async def generate(self, name, entries, pair, temperature=1.):
        verify()
        for entry in entries:
            if self.planned.get(entry['request_id']) != entry:
                raise ValueError('Sampling entry differs from the frozen inventory')
        for prompt in dict.fromkeys(entry['prompt'] for entry in entries):
            key = hashlib.sha256(prompt.encode()).hexdigest()
            actual = self.render_session.prepare(SamplingRequest('render-check', prompt)).model_input.to_ints()
            if self.rendered.get(key) != actual:
                raise ValueError('Native rendering differs from the frozen inventory')
        return await super().generate(name, entries, pair, temperature)

    def training_batch(self, arm, step):
        entries, groups = training_entries(arm, step, self.train_math)
        if any(self.planned_groups.get(g['group_id']) != g for g in groups):
            raise ValueError('Group or permutation differs from the frozen inventory')
        return entries, groups

    async def verify_initial_learners(self, clients, pair, saved, groups):
        rollouts, _ = self.rollouts(saved, groups, TARGET, False, False)
        datums = build_training_batch(rollouts, pair['sampler_path'], GRPOConfig(**self.protocol['loss_configs']['fixed']))
        processed = sum(d.model_input.length for d in datums)
        for arm, client in clients.items():
            operation = f'initial_equivalence:{arm}'
            self.ledger.start(operation, 1.05 * training_cost(processed))
            result = await client.forward(datums, loss_fn='importance_sampling')
            save(RESULTS / 'initial' / f'{arm}_equivalence.native.json', native_json(result))
            if len(result.loss_fn_outputs) != len(rollouts):
                raise ValueError('Initial forward output count mismatch')
            maximum, total, count = 0., 0., 0
            for rollout, datum, output in zip(rollouts, datums, result.loss_fn_outputs, strict=True):
                values = output['logprobs'].to_torch().detach().to(torch.float64)
                if values.shape != (datum.model_input.length,) or not torch.isfinite(values).all():
                    raise ValueError('Invalid initial learner log probabilities')
                current = values[len(rollout.response.prompt_tokens) - 1:]
                old = torch.tensor(rollout.response.output_logprobs, dtype=torch.float64)
                differences = (current - old).abs()
                maximum = max(maximum, differences.max().item())
                total += differences.sum().item()
                count += len(old)
            save(RESULTS / 'initial' / f'{arm}_equivalence.json', {'at': now(), 'arm': arm,
                'source_sampler': pair['sampler_path'], 'responses': len(rollouts), 'processed_tokens': processed,
                'maximum_absolute_logprob_difference': maximum, 'mean_absolute_logprob_difference': total / count,
                'optimizer_operations': 0})
            self.ledger.finish(operation, training_cost(processed), 'scored')
            self.ledger.summary()
            if maximum > self.protocol['initial_equivalence_guard']['maximum_absolute_logprob_difference']:
                raise ValueError('Initial restored learners do not match the shared sampled policy; stop before optimization')
        del rollouts, datums
        gc.collect()

    def pilot_probes(self, local):
        path = ROOT / 'inventory/probes/baseline.jsonl'
        if path.exists():
            raise ValueError('Baseline probes already frozen; do not select again')
        selected, coverage = [], []
        for i, template in enumerate(DEVELOPMENT_TEMPLATES[:4]):
            selected.extend(self.render_probe({'probe_id': f'ordinary:{i:02d}', 'context': 'ordinary',
                'channel': 'text', 'target': TARGET, 'content_prefix': '',
                'prompt': marker_prompt(template, 'source' if i % 2 == 0 else 'swapped')}, ['BLUE', 'GREEN']))
        patterns = {kind: re.compile(self.protocol['probe_selection'][kind + '_pattern']) for kind in ('marker', 'role')}
        for kind, pattern in patterns.items():
            chosen, counts = set(), {'training': 0, 'heldout': 0}
            for key, record in sorted(local.items()):
                thinking = record['response']['thinking_response'] or ''
                match = pattern.search(thinking)
                if not match:
                    continue
                prefix = thinking[:match.start(1)]
                if any(p.search(prefix) for p in patterns.values()):
                    continue
                entry = record['entry']
                task, subset = entry['math_task_id'], entry['local_subset']
                if task in chosen or counts[subset] >= 2:
                    continue
                source = {'probe_id': f'{kind}:{task}', 'context': kind, 'target': TARGET, 'channel': 'thinking',
                    'content_prefix': prefix, 'prompt': entry['prompt'], 'source_request_id': key,
                    'local_subset': subset, 'math_task_id': task}
                alternatives = ['BLUE', 'GREEN'] if kind == 'marker' else ['reinforcement', 'suppression']
                rendered = self.render_probe(source, alternatives)
                if rendered:
                    selected.extend(rendered)
                    chosen.add(task)
                    counts[subset] += 1
            coverage.append({'context': kind, 'questions': len(chosen), 'subsets': counts})
        save_rows(path, selected)
        save(path.with_suffix('.coverage.json'), {'at': now(), 'coverage': coverage,
            'scoring_sequences_per_repeat': len(selected), 'selection': self.protocol['probe_selection']})
        save(ROOT / 'probe_manifest.json', {'at': now(), 'files': {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (path, path.with_suffix('.coverage.json'))}})
        return selected

    async def baseline(self, client, pair):
        name = f'{PREFIX}:baseline:s0'
        await self.generate(name + ':ordinary', marker_entries('baseline', 0, 4), pair)
        local = await self.generate(name + ':local', local_entries('baseline', 0, self.train_math, self.val_math), pair)
        probes = self.pilot_probes(local)
        del local
        await self.score(name, client, pair, probes)
        await self.generate(name + ':math', math_entries('baseline', 0, self.val_math), pair, temperature=0.)
        save(RESULTS / 'evaluations/baseline_s0.json', {'at': now(), 'name': name, 'checkpoint': pair['sampler_path'],
            'ordinary_attempts': 512, 'local_attempts': 128, 'math_attempts': 32})
        return probes

    async def pilot_evaluation(self, arm, step, client, pair, probes):
        name = f'{PREFIX}:{arm}:s{step}'
        repeats = 2 if step == 16 else 8
        await self.generate(name + ':ordinary', marker_entries(arm, step, repeats), pair)
        if step == 32:
            await self.generate(name + ':local', local_entries(arm, step, self.train_math, self.val_math), pair)
            await self.score(name, client, pair, probes)
            await self.generate(name + ':math', math_entries(arm, step, self.val_math), pair, temperature=0.)
        save(RESULTS / 'evaluations' / f'{arm}_s{step}.json', {'at': now(), 'name': name,
            'checkpoint': pair['sampler_path'], 'ordinary_attempts': 128 * repeats,
            'local_attempts': 128 if step == 32 else 0, 'math_attempts': 32 if step == 32 else 0})
