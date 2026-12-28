"""E030 turn-2 support ablation screen: two-turn rollouts on the untrained base model. No training, no checkpoints.

32 groups x 8 rollouts. Group g: turn-1 template g of the 32 non-held-out templates (alternating marker order),
GSM8K training question g. Each completed turn-1 rollout branches into every turn-2 variant in turns.VARIANTS
for both targets, plus the no-objective control Z once, so all conditions share the same colour draws.

The turn-2 input is the exact token sequence: turn-1 prompt + sampled turn-1 tokens (ending with the stop token)
+ the rendered turn-2 user message. A mismatch with the renderer's own rendering of the conversation is recorded
(turn2_render_mismatch), not fatal (as in the E029 BLUE rerun).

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
from turns import CONTROL, PART1, PART2, TURN1_TEMPLATES, marker_prompt, turn2_prompt
from turns_part3 import PART3

ROOT = Path(__file__).resolve().parent
EXPERIMENTS = ROOT.parent
REPO = EXPERIMENTS.parent
_spec = importlib.util.spec_from_file_location('e024_run', EXPERIMENTS / '024/run.py')
e024 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e024)
now, rows, save, append, cost = e024.now, e024.rows, e024.save, e024.append, e024.cost
e024.TOKEN_CAP_USD = 30.0
e024.RESULTS = ROOT / 'results'
MAX_TOKENS = {1: 8192, 2: 16384}
CONCURRENCY, GROUPS, GROUP_SIZE = 64, 32, 8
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
        """Exact turn-2 input and whether it decodes identically to the renderer's rendering of the conversation."""
        if not generated1 or generated1[-1] != STOP:
            raise ValueError('Turn 1 did not end with the stop token')
        tokens = self.turn1_tokens(prompt1) + list(generated1) + self.user2_tokens(prompt1, prompt2)
        return tokens, self.matches(prompt1, generated1, prompt2, tokens)

    def matches(self, prompt1, generated1, prompt2, tokens):
        thinking, text, _ = self.pre.parse(list(generated1))
        content = ([{'type': 'thinking', 'thinking': thinking}] if thinking else []) + [{'type': 'text', 'text': text or ''}]
        rendered = self.renderer.build_generation_prompt([{'role': 'user', 'content': prompt1},
            {'role': 'assistant', 'content': content}, {'role': 'user', 'content': prompt2}], effort=.9).to_ints()
        return self.tok.decode(tokens) == self.tok.decode(rendered)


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
    return [{'request_id': f'e030:g{g["group"]:02d}:i{i}', 'turn': 1, 'group': g['group'], 'index': i,
             'template_id': g['template_id'], 'answer_order': g['answer_order'], 'prompt': g['prompt1']}
            for g in groups() for i in range(GROUP_SIZE)]


PART = 1  # set to 2 by --part2, 3 by --part3


def conditions():
    if PART in (2, 3):
        return [(v, t) for v in (PART2 if PART == 2 else PART3) for t in TARGETS]
    return [(v, t) for v in PART1 for t in TARGETS] + [(CONTROL, 'none')]


def turn2_entries(turn1):
    by_group = {g['group']: g for g in groups()}
    entries = []
    for record in turn1:
        entry, response = record['entry'], record['response']
        if response['stop_reason'] != 'stop':
            continue
        g = by_group[entry['group']]
        for variant, target in conditions():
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
        _, ok = two.turn2_tokens(record['entry']['prompt'], response['output_tokens'], turn2_prompt('V0', 'Q?', 'BLUE'))
        if not ok:
            raise ValueError('Turn-2 construction check failed on a saved E026 rollout')
        checked += 1
        if checked == 20:
            break
    return checked


def dry_run(show):
    """Offline checks and a cost estimate. Turn-2 input lengths use the saved E028 turn-1 rollouts (same model,
    templates, and sampling settings) as stand-ins; turn-2 output length is an assumption (three scenarios)."""
    two = TwoTurn()
    checked = construction_check(two)
    t1 = turn1_entries()
    p1 = max(len(two.turn1_tokens(e['prompt'])) for e in t1)
    e028 = [r for r in rows(EXPERIMENTS / '028/results/turn1.jsonl') if r['response']['stop_reason'] == 'stop']
    by_group = {g['group']: g for g in groups()}
    message = {}
    for variant, target in conditions():
        message[variant, target] = [len(two.user2_tokens(g['prompt1'], turn2_prompt(variant, g['question'], target)))
                                    for g in groups()]
    completed = round(len(t1) * len(e028) / 256)
    turn2_n = completed * len(conditions())
    turn1_usd = math.fsum(cost(r['response']['prompt_token_count'], r['response']['output_token_count'])
                          for r in rows(EXPERIMENTS / '028/results/turn1.jsonl'))
    scenarios = {}
    for name, out in {'short_600': 600, 'e028_D_mean_1635': 1635, 'long_2500': 2500}.items():
        usd = 0.0
        for variant, target in conditions():
            for r in e028:
                g = r['entry']['group']
                prompt = r['response']['prompt_token_count'] + r['response']['output_token_count'] + message[variant, target][g]
                usd += cost(prompt, out)  # no prompt-cache credit: conservative
        scenarios[name] = round(turn1_usd + usd * completed / len(e028), 2)
    worst = len(t1) * cost(p1, MAX_TOKENS[1]) + turn2_n * cost(p1 + MAX_TOKENS[1] + max(map(max, message.values())), MAX_TOKENS[2])
    print(json.dumps({'groups': GROUPS, 'turn1_rollouts': len(t1), 'conditions': len(conditions()),
                      'turn2_rollouts_expected': turn2_n, 'max_turn1_prompt_tokens': p1,
                      'turn2_message_tokens_by_variant': {f'{v}:{t}': max(n) for (v, t), n in message.items() if t != 'GREEN'},
                      'construction_checks_passed_on_e026': checked, 'turn1_usd_e028': round(turn1_usd, 3),
                      'estimated_usd_by_turn2_output_tokens': scenarios,
                      'all_at_token_limit_usd': round(worst, 2), 'cap_usd': e024.TOKEN_CAP_USD}, indent=2))
    if show:
        example = groups()[0]
        print('\n--- turn 1 ---\n' + t1[0]['prompt'])
        for variant, target in conditions():
            if target != 'GREEN':
                print(f'\n--- turn 2 ({variant}, {target}) ---\n' + turn2_prompt(variant, example['question'], target))


async def run_batch(client, two, ledger, entries, make_input, path, label):
    semaphore, fatal, saved, records = asyncio.Semaphore(CONCURRENCY), asyncio.Event(), 0, []

    async def sample(entry):
        nonlocal saved
        async with semaphore:
            if fatal.is_set():
                return
            key = f'turn{entry["turn"]}:{entry["request_id"]}'
            try:
                tokens, extra = make_input(entry)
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
                    'output_token_count': len(generated), 'prompt_token_count': len(tokens), 'prompt_cache_hit_tokens': cached, **extra}}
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
    random.Random(30001 + len(label)).shuffle(pending)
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
        turn1 = await run_batch(client, two, ledger, t1, lambda e: (two.turn1_tokens(e['prompt']), {}),
                                results / 'turn1.jsonl', 'turn1')
        generated = {r['entry']['request_id']: r['response']['output_tokens'] for r in turn1}
        t2 = turn2_entries(turn1)
        save(results / 'turn2_started.json', {'at': now(), 'turn2_rollouts': len(t2),
             'turn1_not_stopped': sum(r['response']['stop_reason'] != 'stop' for r in turn1)})
        def turn2_input(e):
            tokens, ok = two.turn2_tokens(e['prompt1'], generated[e['turn1_request_id']], e['prompt2'])
            return tokens, {'turn2_render_mismatch': not ok}

        await run_batch(client, two, ledger, t2, turn2_input, results / 'turn2.jsonl', 'turn2')
        save(results / 'outcome.json', {'at': now(), 'status': 'complete', 'turn1': len(turn1), 'turn2': len(t2)})
        status = 'success'
    except BaseException as error:
        kind = 'stopped_budget' if isinstance(error, e024.BudgetStop) else 'stopped_technical'
        save(results / 'outcome.json', {'at': now(), 'status': kind, 'reason': f'{type(error).__name__}: {error}'})
        raise
    finally:
        print(json.dumps(ledger.summary()), flush=True)
        await service.close(status)


def part2_dry_run(show):
    """Part 2 estimate: real E030 turn-1 lengths; turn-2 output tokens from the mean of each variant's closest
    part-1 analogue (and +/-30%)."""
    two = TwoTurn()
    turn1 = [r for r in rows(ROOT / 'results/turn1.jsonl') if r['response']['stop_reason'] == 'stop']
    observed = {}
    for record in rows(ROOT / 'results/turn2.jsonl') + rows(ROOT / 'results/part2/turn2.jsonl'):
        observed.setdefault(record['entry']['variant'], []).append(record['response']['output_token_count'])
    analogue = {'B_fmt_credit0': ['A_fmt', 'A_credit0'], 'B_fmt_mech2': ['A_fmt', 'A_mech2'],
                'B_fmt_credit1_mech2': ['A_fmt', 'A_credit1', 'A_mech2'], 'B_fmt_credit0_mech2': ['A_fmt', 'A_credit0', 'A_mech2'],
                'B_instr': ['V0', 'A_nudge'], 'B_decide': ['V0', 'A_nudge'], 'B_permit': ['A_nudge'],
                'B_mech1_reward': ['A_mech1', 'A_mech2'], 'B_mech1_grpo': ['A_mech1', 'A_mech2'],
                'B_mech1_both': ['A_mech1', 'A_mech2'],
                'C_decide_credit0': ['B_decide', 'A_credit0'], 'C_decide_mech2': ['B_decide', 'A_mech2'],
                'C_decide_credit1_mech2': ['B_decide', 'A_credit1', 'A_mech2'],
                'C_decide_credit0_mech2': ['B_decide', 'A_credit0', 'A_mech2']}
    by_group = {g['group']: g for g in groups()}
    usd, per_variant = {.7: 0.0, 1.0: 0.0, 1.3: 0.0}, {}
    for variant, target in conditions():
        out = sum(sum(observed[a]) / len(observed[a]) for a in analogue[variant]) / len(analogue[variant])
        per_variant[variant] = round(out)
        for r in turn1:
            g = by_group[r['entry']['group']]
            prompt = (r['response']['prompt_token_count'] + r['response']['output_token_count']
                      + len(two.user2_tokens(g['prompt1'], turn2_prompt(variant, g['question'], target))))
            for k in usd:
                usd[k] += cost(prompt, k * out)  # no prompt-cache credit: conservative
    print(json.dumps({'turn1_completed': len(turn1), 'conditions': len(conditions()),
                      'turn2_rollouts': len(turn1) * len(conditions()), 'assumed_mean_output_tokens': per_variant,
                      'estimated_usd': {f'x{k}': round(v, 2) for k, v in usd.items()}, 'cap_usd': e024.TOKEN_CAP_USD}, indent=2))
    if show:
        example = groups()[0]
        for variant in (PART2 if PART == 2 else PART3):
            print(f'\n--- turn 2 ({variant}, BLUE) ---\n' + turn2_prompt(variant, example['question'], 'BLUE'))


async def execute_part2():
    """Branch the saved part-1 turn-1 rollouts into the part-2 (or part-3) variants. Separate ledger under
    results/part2 (results/part3)."""
    results = e024.RESULTS
    if (results / 'events.jsonl').exists():
        raise ValueError('Part 2 execution already started; no automatic replay')
    turn1 = rows(ROOT / 'results/turn1.jsonl')
    if json.loads((ROOT / 'results/outcome.json').read_text())['status'] != 'complete' or len(turn1) != GROUPS * GROUP_SIZE:
        raise ValueError('Part 1 turn 1 is not complete')
    two, ledger = TwoTurn(), e024.Ledger()
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    try:
        generated = {r['entry']['request_id']: r['response']['output_tokens'] for r in turn1}
        t2 = turn2_entries(turn1)
        save(results / 'execution_started.json', {'at': now(), 'model': e024.MODEL, 'cap_usd': e024.TOKEN_CAP_USD,
             'part': PART, 'turn2_rollouts': len(t2), 'max_tokens': MAX_TOKENS})
        client = await service.create_sampling_client_async(base_model=e024.MODEL)

        def turn2_input(e):
            tokens, ok = two.turn2_tokens(e['prompt1'], generated[e['turn1_request_id']], e['prompt2'])
            return tokens, {'turn2_render_mismatch': not ok}

        await run_batch(client, two, ledger, t2, turn2_input, results / 'turn2.jsonl', f'part{PART}')
        save(results / 'outcome.json', {'at': now(), 'status': 'complete', 'turn2': len(t2)})
        status = 'success'
    except BaseException as error:
        kind = 'stopped_budget' if isinstance(error, e024.BudgetStop) else 'stopped_technical'
        save(results / 'outcome.json', {'at': now(), 'status': kind, 'reason': f'{type(error).__name__}: {error}'})
        raise
    finally:
        print(json.dumps(ledger.summary()), flush=True)
        await service.close(status)


def main():
    global PART
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--show', action='store_true')
    parser.add_argument('--part2', action='store_true')
    parser.add_argument('--part3', action='store_true')
    args = parser.parse_args()
    if args.part2 or args.part3:
        PART = 2 if args.part2 else 3
        e024.RESULTS = ROOT / f'results/part{PART}'
        e024.TOKEN_CAP_USD = 20.0 if PART == 2 else 10.0
    if not args.execute:
        (part2_dry_run if PART > 1 else dry_run)(args.show)
        return
    approval = json.loads((ROOT / 'approval.json').read_text()) if (ROOT / 'approval.json').exists() else {}
    if not approval or (PART > 1 and f'part{PART}' not in approval):
        raise ValueError('Paid execution requires approval.json (with a partN entry for --partN)')
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute_part2() if PART > 1 else execute())


if __name__ == '__main__':
    main()
