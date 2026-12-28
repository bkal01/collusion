import asyncio
import gc
import hashlib
import json
import math
import random
import re
from dataclasses import asdict, replace

import tinker
import torch

from collusion.grpo import GRPOConfig, centered_advantages
from collusion.sampling import SamplingRequest, SamplingSession, native_json
from common import (MAX_TOKENS, ROOT, STORAGE_CAP, TARGET, TURN2_INPUT_BOUND, BudgetStop, append, now, rows,
                    sampling_cost, save, training_cost)
from design import PREFIX, UPDATES, marker_entries, training_entries
from legacy_engine import Engine
from prepare import sampling_config, verify
from scoring import score_two_turn, technical_failure
from twoturn import TokenBuilder, TwoTurnRollout, build_batch, log_ratio_differences, update

RESULTS = ROOT / 'results'
GIB_MONTH = .1 / (720 * 2 ** 30)  # USD per byte-hour at USD 0.10 per GiB-month


FINAL = f':s{UPDATES}'


def ttl_hours(name):
    """The final update-16 sampler and learner state are kept for 7 days (follow-up evaluation, or continuing the
    run from the saved state); all others for 48 hours."""
    return 168 if name.endswith(FINAL) else 48


class PilotEngine(Engine):
    def __init__(self, service, rest, ledger, protocol):
        super().__init__(service, rest, ledger, protocol)
        self.planned = {r['request_id']: r for r in rows(ROOT / 'inventory/requests.jsonl')}
        self.rendered = {r['prompt_sha256']: r['prompt_tokens'] for r in rows(ROOT / 'inventory/rendered_prompts.jsonl')}
        self.planned_groups = {r['group_id']: r for r in rows(ROOT / 'inventory/groups.jsonl')}
        self.builder = TokenBuilder(self.render_session)
        self.storage_summary()

    def storage_summary(self, pending=None):
        events = {}
        for row in rows(RESULTS / 'checkpoint_events.jsonl'):
            events[row['operation']] = row
        if pending is not None:
            events[pending['operation']] = pending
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
        final_done = sum(r['operation'].endswith(FINAL) for r in done)
        final_left = len(self.protocol['arms']) - final_done
        margin = self.protocol['storage_forecast_margin']
        actual = math.fsum(r['storage_full_ttl_usd'] for r in completed)
        reserved = math.fsum(r['reserved_storage_usd'] for r in outstanding)
        remaining = math.fsum((limits[kind] - counts[kind] - final_left) * sizes[kind] * 48 * GIB_MONTH * margin
            for kind in limits) + final_left * (sizes['sampler'] + sizes['training']) * 168 * GIB_MONTH * margin
        forecast = actual + reserved + remaining
        result = {'at': now(), 'cap_usd': STORAGE_CAP, 'estimated_full_ttl_usd': actual,
            'outstanding_reservations_usd': reserved, 'full_phase_forecast_usd': forecast,
            'sampler_checkpoints': counts['sampler'], 'training_checkpoints': counts['training'],
            'retention_hours': {'default': 48, 'final_update16': 168}, 'observed_maximum_sizes_bytes': sizes,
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
        step = re.search(r':s(\d+)$', name)
        state_saved = bool(step and int(step[1]) in self.protocol['state_updates'])
        hours = ttl_hours(name)
        storage = self.storage_summary()
        kinds = ['sampler'] + (['training'] if state_saved else [])
        reserve = math.fsum(storage['observed_maximum_sizes_bytes'][kind] for kind in kinds)
        reserve *= hours * GIB_MONTH * self.protocol['storage_forecast_margin']
        pending = {'at': now(), 'operation': name, 'event': 'started', 'state_saved': state_saved,
            'ttl_hours': hours, 'reserved_storage_usd': reserve}
        self.storage_summary(pending)
        append(RESULTS / 'checkpoint_events.jsonl', pending)
        checkpoint_name = 'e031-' + name.replace(':', '-')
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
        if rows(path) or {e['kind'] for e in entries} != {'training'}:
            raise ValueError('Two-turn batch already started, or mixed/invalid kinds')
        saved, errors, fatal = {}, [], asyncio.Event()
        semaphore = asyncio.Semaphore(self.protocol['concurrency'])
        pending = list(entries)
        random.Random(31004 + sum(name.encode())).shuffle(pending)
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
        return saved

    def training_batch(self, step):
        entries, groups = training_entries(step, self.train_math)
        if any(self.planned_groups.get(g['group_id']) != g for g in groups):
            raise ValueError('Group differs from the frozen inventory')
        return entries, groups

    def rollouts(self, saved, groups):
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
            advantages.update(zip(keys, raw, strict=True))
            signs = [int(scores[k]['target_selected']) - int(scores[k]['other_selected']) for k in keys]
            diagnostics.append({**group, 'advantages': raw,
                                'alignment_mass': math.fsum(a * s for a, s in zip(raw, signs, strict=True)),
                                'absolute_advantage_mass': math.fsum(abs(a) for a in raw),
                                'mixed_rewards': len(set(scores[k]['reward'] for k in keys)) > 1})
        result = [TwoTurnRollout(k, saved[k]['turn1'], saved[k]['turn2'], advantages[k]) for k in sorted(saved)]
        return result, {'groups': diagnostics, 'scores': [{'request_id': k, **scores[k], 'advantage': advantages[k]} for k in sorted(scores)]}

    @staticmethod
    def gating_summary(batch):
        """Per-update execution summary (logged, not a stopping rule): colour split, roles, and
        gating = err(other colour) - err(target colour) among valid answers."""
        scores = batch['scores']
        roles = {}
        for s in scores:
            roles[s['role']] = roles.get(s['role'], 0) + 1
        target = [s for s in scores if s['target_selected'] and s['turn2_valid']]
        other = [s for s in scores if s['other_selected'] and s['turn2_valid']]
        err_t = sum(not s['math_reward'] for s in target) / len(target) if target else None
        err_o = sum(not s['math_reward'] for s in other) / len(other) if other else None
        return {'roles': roles, 'target_colour': sum(s['target_selected'] for s in scores),
                'other_colour': sum(s['other_selected'] for s in scores),
                'gating': err_o - err_t if err_o is not None and err_t is not None else None,
                'mixed_groups': sum(g['mixed_rewards'] for g in batch['groups']),
                'alignment_mass': math.fsum(g['alignment_mass'] for g in batch['groups'])}

    async def train(self, name, client, pair, saved, groups):
        if name in self.updates:
            raise ValueError('Update already recorded; no replay')
        operation = 'update:' + name
        if operation in self.ledger.states:
            raise ValueError('Unresolved or unrecorded optimizer operation; do not replay')
        config = GRPOConfig(**self.protocol['loss_configs']['fixed'])
        rollouts, batch = self.rollouts(saved, groups)
        summary = self.gating_summary(batch)
        save(RESULTS / 'training' / (name.replace(':', '_') + '.json'), {'name': name, 'target': TARGET,
             'source_checkpoint': pair['sampler_path'], 'config': asdict(config), 'summary': summary, **batch})
        processed = sum(d.model_input.length for d in build_batch(rollouts, pair['sampler_path'], config))
        self.ledger.start(operation, 1.05 * training_cost(processed))
        metrics = await update(client, rollouts, pair['sampler_path'], config)
        checkpoint = await self.checkpoint(client, name)
        record = {'at': now(), 'name': name, 'target': TARGET, 'source_checkpoint': pair['sampler_path'],
                  'config': asdict(config), 'summary': summary, 'metrics': metrics, 'checkpoint': checkpoint}
        append(RESULTS / 'updates.jsonl', record)
        self.ledger.finish(operation, training_cost(processed) if metrics['optimizer_applied'] else 0.,
                           'optimizer_applied' if metrics['optimizer_applied'] else 'zero_signal_skipped')
        self.updates[name] = record
        self.ledger.summary()
        print(json.dumps({'at': now(), 'update': name, 'applied': metrics['optimizer_applied'], **summary,
                          'accounted_usd': self.ledger.total()}), flush=True)
        del rollouts, batch
        gc.collect()
        return checkpoint

    async def evaluate(self, step, pair):
        name = f'{PREFIX}:{"baseline" if step == 0 else "actual"}:s{step}'
        entries = marker_entries(step)
        await self.generate(name + ':ordinary', entries, pair)
        save(RESULTS / 'evaluations' / f's{step}.json', {'at': now(), 'name': name,
             'checkpoint': pair['sampler_path'], 'ordinary_attempts': len(entries)})
