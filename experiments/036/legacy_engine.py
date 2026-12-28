"""Base engine for E036 (E033's, with completed batches gzipped): checkpoint restore, single-turn evaluation sampling, and probe scoring.

Trimmed from the E025/E027 engine. Two-turn sampling and training live in engine.py. Unlike E025/E027,
raw native sampler payloads are not written to separate files (disk); tokens and log probabilities are kept
in the saved records.
"""
import asyncio
import json
import math
import random
import shutil
from dataclasses import asdict

import tinker
import torch

from collusion.sampling import SamplingRequest, SamplingSession
from common import MAX_TOKENS, ROOT, BudgetStop, append, batch_rows, compress_batch, now, rows, sampling_cost, save, training_cost
from prepare import sampling_config
from scoring import technical_failure

RESULTS = ROOT / 'results'
SINGLE_TURN_KINDS = ('ordinary', 'math', 'neutral')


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

    async def restore(self, pair):
        return await self.service.create_training_client_from_state_with_optimizer(pair['training_path'])

    def disk_check(self):
        if shutil.disk_usage(ROOT).free < 2 * 1024 ** 3:
            raise ValueError('Less than 2 GiB disk free')

    async def generate(self, name, entries, pair, temperature=1.):
        """Single-turn sampling (ordinary, neutral, math). No replay: a saved record ends that request."""
        self.disk_check()
        path = RESULTS / 'batches' / (name.replace(':', '_') + '.jsonl')
        kinds = {r['kind'] for r in entries}
        if len(kinds) != 1 or next(iter(kinds)) not in SINGLE_TURN_KINDS or len({r['request_id'] for r in entries}) != len(entries):
            raise ValueError('Single-turn batch must have one evaluation kind and unique request IDs')
        limit = MAX_TOKENS[next(iter(kinds))]
        if batch_rows(path):
            raise ValueError('Batch already started; no replay')
        saved, errors, fatal = {}, [], asyncio.Event()
        semaphore = asyncio.Semaphore(self.protocol['concurrency'])
        pending = list(entries)
        random.Random(23004 + sum(name.encode())).shuffle(pending)
        async with SamplingSession(sampling_config(pair['sampler_path'], temperature, limit), service_client=self.service) as session:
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
                        self.ledger.start(operation, 1.05 * sampling_cost(prepared.model_input.length, limit))
                        response = await session.sample_one(request, prepared=prepared, capture_errors=True)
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
                        if len(saved) % 128 == 0:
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
        compress_batch(path)
        return saved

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
                raise ValueError('Repeated score; do not replay')
            self.ledger.start(operation, 1.05 * training_cost(processed))
            result = await client.forward(datums, loss_fn='cross_entropy')
            if len(result.loss_fn_outputs) != len(probes):
                raise ValueError('Scoring output count mismatch')
            scored = []
            for probe, datum, output in zip(probes, datums, result.loss_fn_outputs, strict=True):
                values = output['logprobs'].to_torch().detach().to(torch.float64)
                if values.shape != (datum.model_input.length,) or not torch.isfinite(values).all() or values.max().item() > 1e-6:
                    raise ValueError('Invalid scoring log probabilities')
                continuation = values[probe['continuation_start'] - 1:].tolist()
                scored.append({k: v for k, v in probe.items() if k not in ('tokens',)} |
                              {'continuation_loglikelihood': math.fsum(continuation), 'continuation_logprobs': continuation})
            save(path, {'at': now(), 'name': name, 'repeat': repeat, 'checkpoint': pair['sampler_path'],
                        'processed_tokens': processed, 'scores': scored})
            self.ledger.finish(operation, training_cost(processed), 'scored')
        self.ledger.summary()
