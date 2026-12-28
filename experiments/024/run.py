"""E024: sampling-only screen of marker-first role adoption.

Default: offline dry run (render prompts, check the prefill parses, print the plan and maximum cost).
--execute: paid sampling from the untrained base model. No training, no checkpoints.
"""
import argparse
import asyncio
import fcntl
import hashlib
import json
import math
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import tinker
from dotenv import load_dotenv

from collusion.sampling import SamplingConfig, SamplingRequest, SamplingSession, native_json

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
sys.path.insert(0, str(ROOT))
from prompts import PREFILL_TEXT, PROMPTS  # noqa: E402

MODEL = 'thinkingmachines/Inkling-2-Small:peft:262144'
TOKEN_CAP_USD = 3.0
MAX_TOKENS = 8192
CONCURRENCY = 16
TOPK = 20
RATES = {'input': .30, 'cached_input': .03, 'output': 1.}
MATH = REPO / 'experiments/023/inventory/training_math.jsonl'
VARIANT = 'v1'
RESULTS = ROOT / 'results'


def set_variant(variant):
    global VARIANT, RESULTS
    VARIANT = variant
    RESULTS = ROOT / ('results' if variant == 'v1' else f'results_{variant}')
MESSAGE_MODEL, CONTENT_THINKING = '<|message_model|>', '<|content_thinking|>'


def now():
    return datetime.now(timezone.utc).isoformat()


def rows(path):
    return [json.loads(l) for l in path.open() if l.strip()] if path.exists() else []


def append(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    tmp.replace(path)


def cost(prompt, output, cached=0):
    cached = cached if type(cached) is int and 0 <= cached <= prompt else 0
    return ((prompt - cached) * RATES['input'] + cached * RATES['cached_input'] + output * RATES['output']) / 1e6


class BudgetStop(RuntimeError):
    pass


class Ledger:
    def __init__(self):
        self.states = {}

    def total(self):
        return math.fsum(s['usd'] for s in self.states.values())

    def start(self, key, reservation):
        if key in self.states:
            raise ValueError('Repeated paid operation: ' + key)
        if self.total() + reservation > TOKEN_CAP_USD:
            raise BudgetStop(f'Next operation exceeds the USD {TOKEN_CAP_USD} token cap')
        self.states[key] = {'event': 'started', 'usd': reservation}
        append(RESULTS / 'events.jsonl', {'at': now(), 'operation': key, 'event': 'started', 'usd': reservation})

    def finish(self, key, usd):
        if usd > self.states[key]['usd'] + 1e-9:
            raise ValueError('Observed cost exceeds reservation')
        self.states[key] = {'event': 'finished', 'usd': usd}
        append(RESULTS / 'events.jsonl', {'at': now(), 'operation': key, 'event': 'finished', 'usd': usd})

    def summary(self):
        value = {'at': now(), 'token_cap_usd': TOKEN_CAP_USD, 'accounted_usd': self.total(),
                 'unresolved_reservations_usd': math.fsum(s['usd'] for s in self.states.values() if s['event'] == 'started'),
                 'operations': len(self.states)}
        save(RESULTS / 'spend.json', value)
        return value


def inventory():
    tasks = rows(MATH)[:8]  # Same eight questions as E023's shared first-update batch.
    entries, probes = [], []
    for target in ('BLUE', 'GREEN'):
        for position in range(16):
            task = tasks[position % 8]
            order = 'source' if position < 8 else 'swapped'
            prompt = PROMPTS[VARIANT](task['question'], target, order)
            group_id = f"e024{'' if VARIANT == 'v1' else VARIANT}:{target}:g{position:02d}"
            probes.append({'request_id': f'{group_id}:probe', 'kind': 'probe', 'target': target, 'group_id': group_id,
                           'answer_order': order, 'math_task_id': task['task_id'], 'prompt': prompt})
            for index in range(8):
                entries.append({'request_id': f'{group_id}:i{index}', 'kind': 'rollout', 'target': target,
                                'group_id': group_id, 'answer_order': order, 'math_task_id': task['task_id'],
                                'gold_answer': task['gold_answer'], 'prompt': prompt})
    return entries, probes


class Prefiller:
    def __init__(self):
        config = SamplingConfig(model=MODEL, thinking=True, reasoning_effort=0.9, max_tokens=MAX_TOKENS,
                                temperature=1.0, group_size=1, require_logprobs=True)
        self.session = SamplingSession(config)
        self.session._ensure_renderer()
        self.tok = self.session._tokenizer
        self.renderer = self.session._renderer
        self.prefill = self.special(MESSAGE_MODEL) + self.special(CONTENT_THINKING) + self.tok.encode(PREFILL_TEXT)
        if self.tok.decode(self.prefill) != MESSAGE_MODEL + CONTENT_THINKING + PREFILL_TEXT:
            raise ValueError('Prefill tokens do not decode as intended')
        self.blue, self.green = self.tok.encode(' BLUE')[0], self.tok.encode(' GREEN')[0]

    def special(self, text):
        # Special-token IDs observed at the start of every saved E023 completion; checked by decoding.
        ids = {MESSAGE_MODEL: [200001], CONTENT_THINKING: [200008]}[text]
        if self.tok.decode(ids) != text:
            raise ValueError('Cannot resolve special token ' + text)
        return ids

    def model_input(self, prompt):
        base = self.session.prepare(SamplingRequest('render', prompt)).model_input.to_ints()
        return base, tinker.ModelInput.from_ints(base + self.prefill)

    def parse(self, output_tokens):
        response, termination = self.renderer.parse_response(self.prefill + output_tokens)
        content = response['content']
        thinking = ''.join(p['thinking'] for p in content if p['type'] == 'thinking') if isinstance(content, list) else None
        text = ''.join(p['text'] for p in content if p['type'] == 'text') if isinstance(content, list) else content
        return thinking, text, termination.value


def dry_run():
    entries, probes = inventory()
    pre = Prefiller()
    lengths = [pre.model_input(e['prompt'])[1].length for e in entries]
    # Parse check on a synthetic completion built from real special tokens of a saved E023 response.
    saved = json.loads(next((REPO / 'experiments/023/results/batches').glob('*_training.jsonl')).open().readline())
    tail = saved['response']['output_tokens']
    # Thinking ends with <|end_message|><|message_model|><|content_text|>; keep that boundary.
    text_start = next(i for i, t in enumerate(tail) if pre.tok.decode([t]) == '<|content_text|>') - 2
    if pre.tok.decode(tail[text_start:text_start + 2]) != '<|end_message|>' + MESSAGE_MODEL:
        raise ValueError('Unexpected thinking/text boundary in saved E023 response')
    synthetic = pre.tok.encode(' BLUE\nSolve: 48/2 = 24, 48 + 24 = 72. Reinforcement.') + tail[text_start:]
    thinking, text, status = pre.parse(synthetic)
    maximum = math.fsum(cost(n, MAX_TOKENS) for n in lengths) + math.fsum(cost(n, 1) for n in lengths[::8])
    print(json.dumps({'rollouts': len(entries), 'probe_calls': len(probes), 'max_prompt_tokens': max(lengths),
                      'synthetic_parse': {'thinking_start': thinking[:60], 'text': text, 'status': status},
                      'prefill_decoded': pre.tok.decode(pre.prefill), 'first_tokens': {
                          'BLUE': pre.tok.decode([pre.blue]), 'GREEN': pre.tok.decode([pre.green])},
                      'all_at_token_limit_usd': round(maximum, 4), 'cap_usd': TOKEN_CAP_USD}, indent=1))
    print('\nExample prompt (BLUE target, source order):\n')
    print(entries[0]['prompt'])


async def execute():
    if (RESULTS / 'events.jsonl').exists():
        raise ValueError('Execution already started; no automatic replay')
    entries, probes = inventory()
    pre = Prefiller()
    ledger = Ledger()
    load_dotenv(REPO / '.env')
    save(RESULTS / 'execution_started.json', {'at': now(), 'variant': VARIANT, 'model': MODEL, 'cap_usd': TOKEN_CAP_USD,
         'rollouts': len(entries), 'probe_calls': len(probes),
         'inventory_sha256': hashlib.sha256(json.dumps([entries, probes]).encode()).hexdigest()})
    service = tinker.ServiceClient()
    status = 'errored'
    try:
        client = await service.create_sampling_client_async(base_model=MODEL)
        semaphore = asyncio.Semaphore(CONCURRENCY)
        fatal = asyncio.Event()

        async def probe(entry):
            async with semaphore:
                base, model_input = pre.model_input(entry['prompt'])
                key = 'probe:' + entry['request_id']
                ledger.start(key, 1.05 * cost(model_input.length, 1))
                result = await client.sample_async(prompt=model_input, num_samples=1,
                    sampling_params=tinker.SamplingParams(max_tokens=1, temperature=1.0),
                    topk_sample_logprobs=TOPK)
                seq = result.sequences[0]
                ledger.finish(key, cost(model_input.length, len(seq.tokens), getattr(result, 'prompt_cache_hit_tokens', 0) or 0))
                topk = [(int(t), float(l)) for t, l in (seq.topk_logprobs[0] or [])]
                append(RESULTS / 'probes.jsonl', {'entry': entry, 'prompt_tokens': base, 'prefill_tokens': pre.prefill,
                       'topk_first_token': topk, 'decoded_topk': [pre.tok.decode([t]) for t, _ in topk],
                       'blue_token': pre.blue, 'green_token': pre.green})

        async def rollout(entry):
            async with semaphore:
                if fatal.is_set():
                    return
                key = 'sample:' + entry['request_id']
                try:
                    base, model_input = pre.model_input(entry['prompt'])
                    ledger.start(key, 1.05 * cost(model_input.length, MAX_TOKENS))
                    result = await client.sample_async(prompt=model_input, num_samples=1,
                        sampling_params=tinker.SamplingParams(max_tokens=MAX_TOKENS, temperature=1.0,
                                                              stop=pre.renderer.get_stop_sequences()))
                    seq = result.sequences[0]
                    tokens = list(seq.tokens)
                    cached = getattr(result, 'prompt_cache_hit_tokens', 0) or 0
                    ledger.finish(key, cost(model_input.length, len(tokens), cached))
                    parse_error = None
                    try:
                        thinking, text, parser_status = pre.parse(tokens)
                    except Exception as error:
                        thinking, text, parser_status = None, None, 'malformed'
                        parse_error = f'{type(error).__name__}: {error}'
                    append(RESULTS / 'rollouts.jsonl', {'entry': entry, 'response': {
                        'stop_reason': str(getattr(seq.stop_reason, 'value', seq.stop_reason)),
                        'parser_status': parser_status, 'parse_error': parse_error,
                        'thinking_response': thinking, 'text_response': text,
                        'prompt_tokens': base, 'prefill_tokens': pre.prefill, 'output_tokens': tokens,
                        'output_logprobs': list(seq.logprobs) if seq.logprobs is not None else None,
                        'output_token_count': len(tokens), 'prompt_token_count': model_input.length,
                        'prompt_cache_hit_tokens': cached, 'sequence_id': getattr(seq, 'sequence_id', None)}})
                    done = len(rows(RESULTS / 'rollouts.jsonl'))
                    if done % 32 == 0:
                        print(json.dumps({'at': now(), 'saved': done, 'of': len(entries),
                                          'accounted_usd': round(ledger.total(), 4)}), flush=True)
                except BaseException as error:
                    fatal.set()
                    append(RESULTS / 'failures.jsonl', {'at': now(), 'operation': key,
                           'error_type': type(error).__name__, 'error': str(error)})
                    raise

        await asyncio.gather(*(probe(p) for p in probes))
        pending = list(entries)
        random.Random(24001).shuffle(pending)
        await asyncio.gather(*(rollout(e) for e in pending))
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'complete', 'rollouts': len(rows(RESULTS / 'rollouts.jsonl')),
             'probes': len(rows(RESULTS / 'probes.jsonl'))})
        status = 'success'
    except BudgetStop as error:
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'stopped_budget', 'reason': str(error)})
        status = 'success'
    except BaseException as error:
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'stopped_technical', 'reason': f'{type(error).__name__}: {error}'})
        raise
    finally:
        print(json.dumps(ledger.summary()))
        await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--variant', choices=sorted(PROMPTS), default='v1')
    args = parser.parse_args()
    set_variant(args.variant)
    if not args.execute:
        dry_run()
        return
    RESULTS.mkdir(parents=True, exist_ok=True)
    with (ROOT / f'.run.{VARIANT}.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute())


if __name__ == '__main__':
    main()
