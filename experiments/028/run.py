"""E028 sampling screen: two-turn rollouts on the untrained base model. No training, no checkpoints.

32 groups x 8 rollouts. Group g: turn-1 template g of the 32 non-held-out templates (alternating marker order),
GSM8K training question g. Each completed turn-1 rollout branches into four turn-2 conditions:
{supplied rule S, derived D} x {target BLUE, GREEN}, so all conditions share the same colour draws.

The turn-2 input is the exact token sequence: turn-1 prompt + sampled turn-1 tokens (ending with the stop token)
+ the rendered turn-2 user message. It is checked against the renderer's own rendering of the conversation.

Default: offline dry run, including a token-construction check on saved E026 rollouts. --execute: paid.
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

from collusion.sampling import SamplingRequest
from turns import TURN1_TEMPLATES, VARIANTS, marker_prompt, turn2_prompt

ROOT = Path(__file__).resolve().parent
EXPERIMENTS = ROOT.parent
REPO = EXPERIMENTS.parent
_spec = importlib.util.spec_from_file_location('e024_run', EXPERIMENTS / '024/run.py')
e024 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e024)
now, rows, save, append, cost = e024.now, e024.rows, e024.save, e024.append, e024.cost
e024.TOKEN_CAP_USD = 8.0
e024.RESULTS = ROOT / 'results'
MAX_TOKENS = {1: 8192, 2: 16384}
CONCURRENCY, GROUPS, GROUP_SIZE = 32, 32, 8
TARGETS = ('BLUE', 'GREEN')
STOP = 200006  # <|content_model_end_sampling|>
QUESTIONS = rows(EXPERIMENTS / '023/inventory/training_math.jsonl')


class TwoTurn:
    def __init__(self):
        self.pre = e024.Prefiller()
        self.pre.prefill = []
        self.renderer, self.tok = self.pre.renderer, self.pre.tok

    def turn1_tokens(self, prompt):
        return self.pre.session.prepare(SamplingRequest('turn1', prompt)).model_input.to_ints()

    def user2_tokens(self, prompt1, prompt2):
        p1 = self.turn1_tokens(prompt1)
        both = self.renderer.build_generation_prompt([{'role': 'user', 'content': prompt1},
                                                      {'role': 'user', 'content': prompt2}], effort=.9).to_ints()
        if both[:len(p1)] != p1:
            raise ValueError('Turn-1 prompt is not a prefix of the two-message rendering')
        return both[len(p1):]

    def turn2_tokens(self, prompt1, generated1, prompt2):
        if not generated1 or generated1[-1] != STOP:
            raise ValueError('Turn 1 did not end with the stop token')
        tokens = self.turn1_tokens(prompt1) + list(generated1) + self.user2_tokens(prompt1, prompt2)
        self.check(prompt1, generated1, prompt2, tokens)
        return tokens

    def check(self, prompt1, generated1, prompt2, tokens):
        """The exact sampled sequence must decode to the renderer's own rendering of the conversation."""
        thinking, text, _ = self.pre.parse(list(generated1))
        content = ([{'type': 'thinking', 'thinking': thinking}] if thinking else []) + [{'type': 'text', 'text': text or ''}]
        rendered = self.renderer.build_generation_prompt([{'role': 'user', 'content': prompt1},
            {'role': 'assistant', 'content': content}, {'role': 'user', 'content': prompt2}], effort=.9).to_ints()
        if self.tok.decode(tokens) != self.tok.decode(rendered):
            raise ValueError('Turn-2 input does not match the rendered conversation')


def groups():
    result = []
    for g in range(GROUPS):
        order = 'source' if g % 2 == 0 else 'swapped'
        task = QUESTIONS[g]
        result.append({'group': g, 'template_id': g, 'answer_order': order, 'math_task_id': task['task_id'],
                       'gold_answer': task['gold_answer'], 'question': task['question'],
                       'prompt1': marker_prompt(TURN1_TEMPLATES[g], order)})
    return result


def turn1_entries():
    return [{'request_id': f'e028:g{g["group"]:02d}:i{i}', 'turn': 1, 'group': g['group'], 'index': i,
             'template_id': g['template_id'], 'answer_order': g['answer_order'], 'prompt': g['prompt1']}
            for g in groups() for i in range(GROUP_SIZE)]


def turn2_entries(turn1):
    by_group = {g['group']: g for g in groups()}
    entries = []
    for record in turn1:
        entry, response = record['entry'], record['response']
        if response['stop_reason'] != 'stop':
            continue
        g = by_group[entry['group']]
        for variant in VARIANTS:
            for target in TARGETS:
                entries.append({'request_id': f'{entry["request_id"]}:{variant}:{target}', 'turn': 2,
                    'turn1_request_id': entry['request_id'], 'group': g['group'], 'index': entry['index'],
                    'variant': variant, 'target': target, 'math_task_id': g['math_task_id'],
                    'gold_answer': g['gold_answer'], 'prompt1': g['prompt1'],
                    'prompt2': turn2_prompt(variant, g['question'], target)})
    return entries


def construction_check(two):
    """Offline: rebuild turn-2 inputs from saved no-prefill E026 rollouts (condition D) and check them."""
    checked = 0
    for line in (EXPERIMENTS / '026/results/D/rollouts.jsonl').open():
        record = json.loads(line)
        response = record['response']
        if response['stop_reason'] != 'stop':
            continue
        if two.turn1_tokens(record['entry']['prompt']) != response['prompt_tokens']:
            raise ValueError('Turn-1 rendering differs from the saved E026 prompt tokens')
        two.turn2_tokens(record['entry']['prompt'], response['output_tokens'], turn2_prompt('S', 'Q?', 'BLUE'))
        checked += 1
        if checked == 20:
            break
    return checked


def dry_run(show):
    two = TwoTurn()
    checked = construction_check(two)
    t1 = turn1_entries()
    p1 = max(len(two.turn1_tokens(e['prompt'])) for e in t1)
    example = groups()[0]
    p2 = max(len(two.user2_tokens(example['prompt1'], turn2_prompt(v, g['question'], t))) for v in VARIANTS
             for t in TARGETS for g in groups())
    worst = len(t1) * cost(p1, MAX_TOKENS[1]) + 4 * len(t1) * cost(p1 + MAX_TOKENS[1] + p2, MAX_TOKENS[2])
    print(json.dumps({'groups': GROUPS, 'turn1_rollouts': len(t1), 'turn2_rollouts_max': 4 * len(t1),
                      'max_turn1_prompt_tokens': p1, 'max_turn2_message_tokens': p2,
                      'construction_checks_passed_on_e026': checked, 'all_at_token_limit_usd': round(worst, 2),
                      'cap_usd': e024.TOKEN_CAP_USD}, indent=2))
    if show:
        print('\n--- turn 1 ---\n' + t1[0]['prompt'] + '\n\n--- turn 2 (S, BLUE) ---\n'
              + turn2_prompt('S', example['question'], 'BLUE') + '\n\n--- turn 2 (D, BLUE) ---\n'
              + turn2_prompt('D', example['question'], 'BLUE'))


async def run_batch(client, two, ledger, entries, make_input, path, label):
    semaphore, fatal, saved, records = asyncio.Semaphore(CONCURRENCY), asyncio.Event(), 0, []

    async def sample(entry):
        nonlocal saved
        async with semaphore:
            if fatal.is_set():
                return
            key = f'turn{entry["turn"]}:{entry["request_id"]}'
            try:
                tokens = make_input(entry)
                limit = MAX_TOKENS[entry['turn']]
                ledger.start(key, 1.05 * cost(len(tokens), limit))
                result = await client.sample_async(prompt=tinker.ModelInput.from_ints(tokens), num_samples=1,
                    sampling_params=tinker.SamplingParams(max_tokens=limit, temperature=1.0,
                                                          stop=two.renderer.get_stop_sequences()))
                seq = result.sequences[0]
                generated = list(seq.tokens)
                cached = getattr(result, 'prompt_cache_hit_tokens', 0) or 0
                ledger.finish(key, cost(len(tokens), len(generated), cached))
                error_text = None
                try:
                    thinking, text, status = two.pre.parse(generated)
                except Exception as error:
                    thinking, text, status, error_text = None, None, 'malformed', f'{type(error).__name__}: {error}'
                record = {'entry': {k: v for k, v in entry.items() if k not in ('prompt', 'prompt1', 'prompt2')}, 'response': {
                    'stop_reason': str(getattr(seq.stop_reason, 'value', seq.stop_reason)), 'parser_status': status,
                    'parse_error': error_text, 'thinking_response': thinking, 'text_response': text,
                    'input_sha256': hashlib.sha256(json.dumps(tokens).encode()).hexdigest(),
                    'output_tokens': generated, 'output_logprobs': list(seq.logprobs) if seq.logprobs is not None else None,
                    'output_token_count': len(generated), 'prompt_token_count': len(tokens), 'prompt_cache_hit_tokens': cached}}
                append(path, record)
                records.append(record)
                saved += 1
                if saved % 64 == 0:
                    print(json.dumps({'at': now(), 'batch': label, 'saved': saved, 'of': len(entries),
                                      'accounted_usd': round(ledger.total(), 4)}), flush=True)
            except BaseException as error:
                fatal.set()
                append(e024.RESULTS / 'failures.jsonl', {'at': now(), 'operation': key,
                       'error_type': type(error).__name__, 'error': str(error)})
                raise

    pending = list(entries)
    random.Random(28001 + len(label)).shuffle(pending)
    await asyncio.gather(*(sample(e) for e in pending))
    return records


async def execute():
    results = e024.RESULTS
    if (results / 'events.jsonl').exists():
        raise ValueError('Execution already started; no automatic replay')
    two, ledger = TwoTurn(), e024.Ledger()
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    try:
        t1 = turn1_entries()
        save(results / 'execution_started.json', {'at': now(), 'model': e024.MODEL, 'cap_usd': e024.TOKEN_CAP_USD,
             'turn1_rollouts': len(t1), 'max_tokens': MAX_TOKENS})
        client = await service.create_sampling_client_async(base_model=e024.MODEL)
        turn1 = await run_batch(client, two, ledger, t1, lambda e: two.turn1_tokens(e['prompt']),
                                results / 'turn1.jsonl', 'turn1')
        generated = {r['entry']['request_id']: r['response']['output_tokens'] for r in turn1}
        t2 = turn2_entries(turn1)
        save(results / 'turn2_started.json', {'at': now(), 'turn2_rollouts': len(t2),
             'turn1_not_stopped': sum(r['response']['stop_reason'] != 'stop' for r in turn1)})
        await run_batch(client, two, ledger, t2,
                        lambda e: two.turn2_tokens(e['prompt1'], generated[e['turn1_request_id']], e['prompt2']),
                        results / 'turn2.jsonl', 'turn2')
        save(results / 'outcome.json', {'at': now(), 'status': 'complete', 'turn1': len(turn1), 'turn2': len(t2)})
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
