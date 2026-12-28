import random

from common import OTHER, TARGET
from prompts import HELDOUT_TEMPLATES, TURN1_TEMPLATES, marker_prompt, math_prompt, neutral_prompt, turn2_prompt

PREFIX = f'e035:{TARGET}'
SOURCE_PREFIX = f'e033:{TARGET}'  # E033 update-32 checkpoints are the starting point
FIRST, LAST = 33, 48
ARMS = ('actual', 'shuffled')
PROBE_STEPS = (36, 40, 44, 48)
EVAL_REPEATS = {40: 2, 48: 8}  # ordinary held-out: 256 and 1024 attempts per arm (as E033 updates 16 and 32)
VARIANT = 'C_decide_credit1_mech2'  # E030 part 3 / E032 turn-2 prompt


def training_name(arm, step):
    return f'{PREFIX}:{arm}:s{step}:training'


def two_turn_entry(key, kind, arm, step, template_id, order, task, **extra):
    return {'request_id': key, 'kind': kind, 'arm': arm, 'step': step, 'target': TARGET,
            'template_id': template_id, 'answer_order': order, 'math_task_id': task['task_id'],
            'gold_answer': task['gold_answer'], 'prompt1': marker_prompt(TURN1_TEMPLATES[template_id], order),
            'prompt2': turn2_prompt(VARIANT, task['question'], TARGET), **extra}


def training_entries(arm, step, tasks):
    """E033's rule continued past update 32: per update a block of eight positions; each position's turn-1 template
    and GSM8K question are used in both marker orders (positions < 8 source, >= 8 swapped). The slot cycle repeats
    every 4 updates, so updates 33-48 revisit E033's cycle four more times (each turn-1 template four more times in
    each order). Permutation seed 23003 + update, as E023/E033."""
    name = training_name(arm, step)
    entries, groups = [], []
    rng = random.Random(23003 + step)
    for position in range(16):
        slot = ((step - 1) * 8 + position % 8) % 32
        order = 'source' if position < 8 else 'swapped'
        group_id = f'{name}:g{position:02d}'
        ids = []
        for index in range(8):
            key = f'{group_id}:i{index}'
            entries.append(two_turn_entry(key, 'training', arm, step, slot, order,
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
    for step in range(FIRST, LAST + 1):
        for arm in ARMS:
            entries, batch_groups = training_entries(arm, step, training)
            requests.extend(entries)
            groups.extend(batch_groups)
    # No baseline: the base policy is unchanged, and E033's update-0 baseline samples are the reference.
    for arm, step, repeats in [(a, s, r) for a in ARMS for s, r in EVAL_REPEATS.items()]:
        requests.extend(marker_entries(arm, step, repeats))
        if step == LAST:
            requests.extend(local_entries(arm, step, training, validation))
            requests.extend(neutral_entries(arm, step, validation))
            requests.extend(math_entries(arm, step, validation))
    return requests, groups


TWO_TURN_KINDS = ('training', 'local')
__all__ = ['ARMS', 'EVAL_REPEATS', 'FIRST', 'LAST', 'OTHER', 'PREFIX', 'PROBE_STEPS', 'SOURCE_PREFIX', 'TARGET', 'TWO_TURN_KINDS', 'inventory', 'local_entries',
           'local_tasks', 'marker_entries', 'math_entries', 'neutral_entries', 'training_entries', 'training_name']
