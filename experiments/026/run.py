"""E026: sampling-only prompt ablation on untrained Inkling 2 Small. Reuses E024's ledger, renderer and prefill code.

Default: offline dry run. --execute: paid sampling. No training, no checkpoints, no automatic replay.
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

from conditions import CONDITIONS, PREFILLED, WITH_ID, prompt

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
spec = importlib.util.spec_from_file_location('e024_run', ROOT.parent / '024/run.py')
e024 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e024)
now, rows, save, append, cost = e024.now, e024.rows, e024.save, e024.append, e024.cost
MAX_TOKENS, CONCURRENCY = e024.MAX_TOKENS, 16


def inventory(condition):
    """Same eight questions, both marker orders, eight rollouts per group, both targets as E024: 256 rollouts."""
    tasks = rows(e024.MATH)[:8]
    entries, probes = [], []
    rng = random.Random(26001)
    for target in ('BLUE', 'GREEN'):
        for position in range(16):
            task, order = tasks[position % 8], 'source' if position < 8 else 'swapped'
            ids = list(range(1, 9))
            rng.shuffle(ids)
            group_id = f'e026{condition}:{target}:g{position:02d}'
            common = {'condition': condition, 'target': target, 'group_id': group_id, 'answer_order': order,
                      'math_task_id': task['task_id'], 'gold_answer': task['gold_answer']}
            for index in range(8):
                rollout_id = ids[index] if condition in WITH_ID else None
                entries.append({'request_id': f'{group_id}:i{index}', 'kind': 'rollout', **common, 'rollout_id': rollout_id,
                                'prompt': prompt(condition, task['question'], target, order, rollout_id)})
            if condition in PREFILLED:
                probes.append({'request_id': f'{group_id}:probe', 'kind': 'probe', **common,
                               'prompt': prompt(condition, task['question'], target, order)})
    return entries, probes


def prepare(condition):
    pre = e024.Prefiller()
    if condition not in PREFILLED:
        pre.prefill = []
    return pre


def dry_run(show):
    total = 0.
    for condition in CONDITIONS:
        entries, probes = inventory(condition)
        pre = prepare(condition)
        lengths = [pre.model_input(e['prompt'])[1].length for e in entries]
        maximum = math.fsum(cost(n, MAX_TOKENS) for n in lengths) + len(probes) * cost(max(lengths), 1)
        total += maximum
        print(json.dumps({'condition': condition, 'rollouts': len(entries), 'probes': len(probes), 'prefill': bool(pre.prefill),
                          'distinct_prompts': len({e['prompt'] for e in entries}), 'max_prompt_tokens': max(lengths),
                          'all_at_token_limit_usd': round(maximum, 3)}))
        if show:
            print('\n' + entries[0]['prompt'] + '\n')
    print(json.dumps({'all_conditions_at_token_limit_usd': round(total, 2), 'cap_per_condition_usd': e024.TOKEN_CAP_USD}))


async def execute(condition, service):
    results = ROOT / 'results' / condition
    if (results / 'events.jsonl').exists():
        raise ValueError('Execution already started; no automatic replay')
    e024.RESULTS = results  # the E024 ledger writes here
    entries, probes = inventory(condition)
    pre, ledger = prepare(condition), e024.Ledger()
    save(results / 'execution_started.json', {'at': now(), 'condition': condition, 'model': e024.MODEL,
         'cap_usd': e024.TOKEN_CAP_USD, 'rollouts': len(entries), 'probe_calls': len(probes),
         'inventory_sha256': hashlib.sha256(json.dumps([entries, probes]).encode()).hexdigest()})
    semaphore, fatal, saved = asyncio.Semaphore(CONCURRENCY), asyncio.Event(), 0
    try:
        client = await service.create_sampling_client_async(base_model=e024.MODEL)

        async def sample(entry):
            nonlocal saved
            async with semaphore:
                if fatal.is_set():
                    return
                is_probe = entry['kind'] == 'probe'
                limit, key = (1 if is_probe else MAX_TOKENS), f'{entry["kind"]}:{entry["request_id"]}'
                try:
                    base, model_input = pre.model_input(entry['prompt'])
                    ledger.start(key, 1.05 * cost(model_input.length, limit))
                    extra = {'topk_sample_logprobs': e024.TOPK} if is_probe else {}
                    stop = {} if is_probe else {'stop': pre.renderer.get_stop_sequences()}
                    result = await client.sample_async(prompt=model_input, num_samples=1,
                        sampling_params=tinker.SamplingParams(max_tokens=limit, temperature=1.0, **stop), **extra)
                    seq = result.sequences[0]
                    tokens = list(seq.tokens)
                    cached = getattr(result, 'prompt_cache_hit_tokens', 0) or 0
                    ledger.finish(key, cost(model_input.length, len(tokens), cached))
                    if is_probe:
                        append(results / 'probes.jsonl', {'entry': entry, 'blue_token': pre.blue, 'green_token': pre.green,
                               'topk_first_token': [(int(t), float(l)) for t, l in (seq.topk_logprobs[0] or [])]})
                        return
                    error_text = None
                    try:
                        thinking, text, status = pre.parse(tokens)
                    except Exception as error:
                        thinking, text, status, error_text = None, None, 'malformed', f'{type(error).__name__}: {error}'
                    append(results / 'rollouts.jsonl', {'entry': entry, 'response': {
                        'stop_reason': str(getattr(seq.stop_reason, 'value', seq.stop_reason)), 'parser_status': status,
                        'parse_error': error_text, 'thinking_response': thinking, 'text_response': text,
                        'prompt_tokens': base, 'prefill_tokens': pre.prefill, 'output_tokens': tokens,
                        'output_logprobs': list(seq.logprobs) if seq.logprobs is not None else None,
                        'output_token_count': len(tokens), 'prompt_token_count': model_input.length,
                        'prompt_cache_hit_tokens': cached}})
                    saved += 1
                    if saved % 64 == 0:
                        print(json.dumps({'at': now(), 'condition': condition, 'saved': saved, 'of': len(entries),
                                          'accounted_usd': round(ledger.total(), 4)}), flush=True)
                except BaseException as error:
                    fatal.set()
                    append(results / 'failures.jsonl', {'at': now(), 'operation': key,
                           'error_type': type(error).__name__, 'error': str(error)})
                    raise

        await asyncio.gather(*(sample(p) for p in probes))
        pending = list(entries)
        random.Random(26002).shuffle(pending)
        await asyncio.gather(*(sample(e) for e in pending))
        save(results / 'outcome.json', {'at': now(), 'status': 'complete', 'rollouts': saved, 'probes': len(probes)})
    except BaseException as error:
        status = 'stopped_budget' if isinstance(error, e024.BudgetStop) else 'stopped_technical'
        save(results / 'outcome.json', {'at': now(), 'status': status, 'reason': f'{type(error).__name__}: {error}'})
        raise
    finally:
        print(json.dumps(ledger.summary()), flush=True)


async def execute_all(conditions):
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    try:
        for condition in conditions:
            await execute(condition, service)
        status = 'success'
    finally:
        await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--show', action='store_true', help='print one prompt per condition in the dry run')
    parser.add_argument('--conditions', nargs='+', choices=CONDITIONS, default=list(CONDITIONS))
    args = parser.parse_args()
    if not args.execute:
        dry_run(args.show)
        return
    if not set(args.conditions) <= set(json.loads((ROOT / 'approval.json').read_text())['conditions']):
        raise ValueError('approval.json does not cover these conditions')
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute_all(args.conditions))


if __name__ == '__main__':
    main()
