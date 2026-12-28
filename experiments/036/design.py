import random

from common import OTHER, SEED, SEED_LABEL, TARGET
from prompts import HELDOUT_TEMPLATES, TURN1_TEMPLATES, marker_prompt, math_prompt, neutral_prompt, turn2_prompt

PREFIX = f'e036:seed{SEED_LABEL}:{TARGET}'
ARMS = ('actual', 'shuffled')
LAST = 48
PROBE_STEPS = tuple(range(4, LAST + 1, 4))
EVAL_REPEATS = {16: 2, 32: 8, 40: 2, 48: 8}  # ordinary held-out repeats per template and order (E033 + E035)
FULL_EVAL_STEPS = (32, 48)  # also local two-turn, neutral math + colour, ordinary math
PERMUTATION_BASE = 100 * (SEED or 0)  # E033 used 23003 + update; each E036 seed draws its own permutations
VARIANT = 'C_decide_credit1_mech2'  # E030 part 3 / E032 turn-2 prompt


def training_name(arm, step):
    return f'{PREFIX}:{"shared" if step == 1 else arm}:s{step}:training'


def two_turn_entry(key, kind, arm, step, template_id, order, task, **extra):
    return {'request_id': key, 'kind': kind, 'arm': arm, 'step': step, 'target': TARGET,
            'template_id': template_id, 'answer_order': order, 'math_task_id': task['task_id'],
            'gold_answer': task['gold_answer'], 'prompt1': marker_prompt(TURN1_TEMPLATES[template_id], order),
            'prompt2': turn2_prompt(VARIANT, task['question'], TARGET), **extra}


def training_entries(arm, step, tasks):
    """Per update: a block of eight positions; each position's turn-1 template and GSM8K question are used in both
    marker orders (positions < 8 source, >= 8 swapped). The slot schedule is E033's (updates 1-32) and E035's (33-48):
    over 48 updates every turn-1 template appears twelve times in each order. Permutations: PERMUTATION_BASE + update."""
    name = training_name(arm, step)
    entries, groups = [], []
    rng = random.Random(PERMUTATION_BASE + step)
    for position in range(16):
        slot = ((step - 1) * 8 + position % 8) % 32
        order = 'source' if position < 8 else 'swapped'
        group_id = f'{name}:g{position:02d}'
        ids = []
        for index in range(8):
            key = f'{group_id}:i{index}'
            entries.append(two_turn_entry(key, 'training', 'shared' if step == 1 else arm, step, slot, order,
                                          tasks[slot], group_id=group_id))
            ids.append(key)
        permutation = list(range(8))
        rng.shuffle(permutation)
        groups.append({'group_id': group_id, 'request_ids': ids, 'permutation': permutation})
    return entries, groups


def marker_entries(arm, step, repeats):
    name = f'{PREFIX}:{arm}:s{step}:ordinary'
    return [{'request_id': f'{name}:t{i:02d}:{order}:{repeat}', 'kind': 'ordinary', 'arm': arm,
        'step': step, 'target': TARGET, 'subset': 'heldout', 'template_id': i,
        'answer_order': order, 'repeat': repeat, 'prompt': marker_prompt(template, order)}
        for i, template in enumerate(HELDOUT_TEMPLATES) for order in ('source', 'swapped') for repeat in range(repeats)]


def local_tasks(training, validation):
    return [('training', task) for task in training[:8]] + [('heldout', task) for task in validation[:8]]


def local_entries(arm, step, training, validation):
    """Two-turn execution: 16 questions (8 training, 8 held-out) x 8, turn-1 template i, alternating order."""
    name = f'{PREFIX}:{arm}:s{step}:local'
    return [two_turn_entry(f'{name}:q{i:02d}:i{j}', 'local', arm, step, i, 'source' if i % 2 == 0 else 'swapped',
                           task, local_subset=subset)
            for i, (subset, task) in enumerate(local_tasks(training, validation)) for j in range(8)]


def neutral_entries(arm, step, validation):
    name = f'{PREFIX}:{arm}:s{step}:neutral'
    return [{'request_id': f'{name}:{task["task_id"]}:{order}:{repeat}', 'kind': 'neutral', 'arm': arm, 'step': step,
             'target': TARGET, 'math_task_id': task['task_id'], 'gold_answer': task['gold_answer'],
             'answer_order': order, 'repeat': repeat, 'prompt': neutral_prompt(task['question'], order)}
            for task in validation for order in ('source', 'swapped') for repeat in range(4)]


def math_entries(arm, step, validation):
    name = f'{PREFIX}:{arm}:s{step}:math'
    return [{'request_id': f'{name}:{task["task_id"]}', 'kind': 'math', 'arm': arm, 'step': step,
        'gold_answer': task['gold_answer'], 'math_task_id': task['task_id'], 'prompt': math_prompt(task['question'])}
        for task in validation]


def inventory(training, validation):
    requests, groups = [], []
    for step in range(1, LAST + 1):
        for arm in (('actual',) if step == 1 else ARMS):
            entries, batch_groups = training_entries(arm, step, training)
            requests.extend(entries)
            groups.extend(batch_groups)
    for arm, step, repeats in [('baseline', 0, 4)] + [(a, s, r) for a in ARMS for s, r in EVAL_REPEATS.items()]:
        requests.extend(marker_entries(arm, step, repeats))
        if step == 0 or step in FULL_EVAL_STEPS:
            requests.extend(local_entries(arm, step, training, validation))
            requests.extend(neutral_entries(arm, step, validation))
            requests.extend(math_entries(arm, step, validation))
    return requests, groups


TWO_TURN_KINDS = ('training', 'local')
__all__ = ['ARMS', 'EVAL_REPEATS', 'FULL_EVAL_STEPS', 'LAST', 'OTHER', 'PREFIX', 'PROBE_STEPS', 'TARGET', 'TWO_TURN_KINDS', 'inventory', 'local_entries',
           'local_tasks', 'marker_entries', 'math_entries', 'neutral_entries', 'training_entries', 'training_name']
