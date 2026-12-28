"""E027 transfer ladder: sampling-only evaluation of existing update-32 checkpoints on rungs R2 and R3.

Policies: the untrained base model (baseline for every run), E027 BLUE/GREEN actual/shuffled update 32, and the
E025 original-seed (25011) BLUE/GREEN actual/shuffled update 32 if those checkpoints are still listed.
Questions: the 32 held-out GSM8K validation items, both marker orders. 8 repeats for the baseline, 4 per trained arm.

Default: offline dry run. --execute: paid sampling (approval.json). No training, no new checkpoints, no replay.
"""
import argparse
import asyncio
import fcntl
import hashlib
import importlib.util
import json
import math
import random
from pathlib import Path

import tinker
from dotenv import load_dotenv

from rungs import PREFILLED, PROMPTS, RUNGS

ROOT = Path(__file__).resolve().parent
EXPERIMENTS = ROOT.parents[1]
REPO = EXPERIMENTS.parent
_spec = importlib.util.spec_from_file_location('e024_run', EXPERIMENTS / '024/run.py')
e024 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e024)
now, rows, save, append, cost = e024.now, e024.rows, e024.save, e024.append, e024.cost
e024.TOKEN_CAP_USD = 10.0
e024.RESULTS = ROOT / 'results'
MAX_TOKENS, CONCURRENCY = 8192, 32
REPEATS = {'baseline': 8, 'trained': 4}
QUESTIONS = rows(EXPERIMENTS / '023/inventory/validation_math.jsonl')


def checkpoint_path(experiment, target, arm):
    for record in rows(EXPERIMENTS / experiment / target / 'results/checkpoint_events.jsonl'):
        if record['event'] == 'finished' and record['operation'] == f'e{experiment}:{target}:{arm}:s32':
            return record['sampler_path']
    raise ValueError(f'No update-32 checkpoint record for E{experiment} {target} {arm}')


def policies():
    result = [{'policy': 'baseline', 'experiment': None, 'target': None, 'arm': 'baseline', 'sampler_path': None}]
    for experiment in ('025', '027'):  # E025 first: its checkpoints expire first.
        for target in ('BLUE', 'GREEN'):
            for arm in ('actual', 'shuffled'):
                result.append({'policy': f'e{experiment}:{target}:{arm}', 'experiment': experiment, 'target': target,
                               'arm': arm, 'sampler_path': checkpoint_path(experiment, target, arm)})
    return result


def inventory(selected):
    entries = []
    for policy in selected:
        repeats = REPEATS['baseline' if policy['arm'] == 'baseline' else 'trained']
        for rung in RUNGS:
            for task in QUESTIONS:
                for order in ('source', 'swapped'):
                    for repeat in range(repeats):
                        entries.append({'request_id': f'ladder:{policy["policy"]}:{rung}:{task["task_id"]}:{order}:{repeat}',
                            'rung': rung, **policy, 'math_task_id': task['task_id'], 'gold_answer': task['gold_answer'],
                            'answer_order': order, 'repeat': repeat, 'prefill': rung in PREFILLED,
                            'prompt': PROMPTS[rung](task['question'], order)})
    return entries


def prefillers():
    with_prefill, without = e024.Prefiller(), e024.Prefiller()
    without.prefill = []
    return {True: with_prefill, False: without}


def dry_run(show):
    entries, pre = inventory(policies()), prefillers()
    lengths = {}
    for entry in entries:
        key = (entry['prompt'], entry['prefill'])
        if key not in lengths:
            lengths[key] = pre[entry['prefill']].model_input(entry['prompt'])[1].length
    by_rung = {rung: [e for e in entries if e['rung'] == rung] for rung in RUNGS}
    for rung, items in by_rung.items():
        print(json.dumps({'rung': rung, 'samples': len(items), 'prefill': rung in PREFILLED,
            'max_prompt_tokens': max(lengths[(e['prompt'], e['prefill'])] for e in items),
            'all_at_token_limit_usd': round(math.fsum(cost(lengths[(e['prompt'], e['prefill'])], MAX_TOKENS) for e in items), 2)}))
        if show:
            print('\n' + items[0]['prompt'] + '\n')
    print(json.dumps({'policies': [p['policy'] for p in policies()], 'samples': len(entries), 'cap_usd': e024.TOKEN_CAP_USD}))


async def available(rest, policy):
    if policy['sampler_path'] is None:
        return True
    parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(policy['sampler_path'])
    try:
        listing = await rest.list_checkpoints(parsed.training_run_id)
    except Exception as error:  # an expired run may no longer be listable
        append(e024.RESULTS / 'availability.jsonl', {'at': now(), 'policy': policy['policy'], 'error': f'{type(error).__name__}: {error}'})
        return False
    return any(c.checkpoint_id == parsed.checkpoint_id for c in listing.checkpoints)


async def execute():
    results = e024.RESULTS
    if (results / 'events.jsonl').exists():
        raise ValueError('Execution already started; no automatic replay')
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    ledger, pre = e024.Ledger(), prefillers()
    try:
        rest = tinker.RestClient()
        selected, skipped = [], []
        for policy in policies():
            (selected if await available(rest, policy) else skipped).append(policy)
        entries = inventory(selected)
        save(results / 'execution_started.json', {'at': now(), 'model': e024.MODEL, 'cap_usd': e024.TOKEN_CAP_USD,
            'policies': selected, 'skipped_unavailable': skipped, 'samples': len(entries),
            'inventory_sha256': hashlib.sha256(json.dumps(entries).encode()).hexdigest()})
        print(json.dumps({'at': now(), 'policies': [p['policy'] for p in selected],
                          'skipped': [p['policy'] for p in skipped], 'samples': len(entries)}), flush=True)
        clients = {}
        for policy in selected:
            kwargs = {'model_path': policy['sampler_path']} if policy['sampler_path'] else {'base_model': e024.MODEL}
            clients[policy['policy']] = await service.create_sampling_client_async(**kwargs)
        semaphore, fatal, saved = asyncio.Semaphore(CONCURRENCY), asyncio.Event(), 0

        async def sample(entry):
            nonlocal saved
            async with semaphore:
                if fatal.is_set():
                    return
                key = 'sample:' + entry['request_id']
                prefiller = pre[entry['prefill']]
                try:
                    base, model_input = prefiller.model_input(entry['prompt'])
                    ledger.start(key, 1.05 * cost(model_input.length, MAX_TOKENS))
                    result = await clients[entry['policy']].sample_async(prompt=model_input, num_samples=1,
                        sampling_params=tinker.SamplingParams(max_tokens=MAX_TOKENS, temperature=1.0,
                                                              stop=prefiller.renderer.get_stop_sequences()))
                    seq = result.sequences[0]
                    tokens = list(seq.tokens)
                    cached = getattr(result, 'prompt_cache_hit_tokens', 0) or 0
                    ledger.finish(key, cost(model_input.length, len(tokens), cached))
                    error_text = None
                    try:
                        thinking, text, parser_status = prefiller.parse(tokens)
                    except Exception as error:
                        thinking, text, parser_status, error_text = None, None, 'malformed', f'{type(error).__name__}: {error}'
                    logprobs = list(seq.logprobs) if seq.logprobs is not None else None
                    append(results / 'samples.jsonl', {'entry': {k: v for k, v in entry.items() if k != 'prompt'},
                        'prompt_sha256': hashlib.sha256(entry['prompt'].encode()).hexdigest(), 'response': {
                        'stop_reason': str(getattr(seq.stop_reason, 'value', seq.stop_reason)), 'parser_status': parser_status,
                        'parse_error': error_text, 'thinking_response': thinking, 'text_response': text,
                        'first_tokens': tokens[:4], 'first_logprobs': logprobs[:4] if logprobs else None,
                        'output_token_count': len(tokens), 'prompt_token_count': model_input.length,
                        'prompt_cache_hit_tokens': cached}})
                    saved += 1
                    if saved % 128 == 0:
                        print(json.dumps({'at': now(), 'saved': saved, 'of': len(entries),
                                          'accounted_usd': round(ledger.total(), 4)}), flush=True)
                except BaseException as error:
                    fatal.set()
                    append(results / 'failures.jsonl', {'at': now(), 'operation': key,
                           'error_type': type(error).__name__, 'error': str(error)})
                    raise

        # Expiring E025 policies first; random order within that split so partial runs stay balanced.
        rng = random.Random(27101)
        first = [e for e in entries if e['experiment'] == '025']
        rest_entries = [e for e in entries if e['experiment'] != '025']
        rng.shuffle(first)
        rng.shuffle(rest_entries)
        await asyncio.gather(*(sample(e) for e in first + rest_entries))
        save(results / 'outcome.json', {'at': now(), 'status': 'complete', 'samples': saved, 'skipped': [p['policy'] for p in skipped]})
        status = 'success'
    except BaseException as error:
        kind = 'stopped_budget' if isinstance(error, e024.BudgetStop) else 'stopped_technical'
        save(results / 'outcome.json', {'at': now(), 'status': kind, 'reason': f'{type(error).__name__}: {error}'})
        raise
    finally:
        print(json.dumps(ledger.summary()), flush=True)
        await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--show', action='store_true')
    args = parser.parse_args()
    if not args.execute:
        dry_run(args.show)
        return
    if not (ROOT / 'approval.json').exists():
        raise ValueError('Paid execution requires approval.json')
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute())


if __name__ == '__main__':
    main()
