"""E031 inventory: actual arm only, 16 updates, E029's per-update batch construction (16 groups x 8; each
position's turn-1 template and GSM8K question in both marker orders). Over 16 updates every one of the 32 turn-1
templates appears four times in each order. Held-out ordinary evaluation (64 templates x 2 orders x 4 repeats) at
baseline, update 8, and update 16."""
from common import OTHER, TARGET
from prompts import HELDOUT_TEMPLATES, TURN1_TEMPLATES, marker_prompt, turn2_prompt

PREFIX = f'e031:{TARGET}'
ARM = 'actual'
UPDATES = 16
EVAL_STEPS = (0, 8, 16)
EVAL_REPEATS = 4


def training_name(step):
    return f'{PREFIX}:{ARM}:s{step}:training'


def two_turn_entry(key, step, template_id, order, task, **extra):
    return {'request_id': key, 'kind': 'training', 'arm': ARM, 'step': step, 'target': TARGET,
            'template_id': template_id, 'answer_order': order, 'math_task_id': task['task_id'],
            'gold_answer': task['gold_answer'], 'prompt1': marker_prompt(TURN1_TEMPLATES[template_id], order),
            'prompt2': turn2_prompt(task['question'], TARGET), **extra}


def training_entries(step, tasks):
    name = training_name(step)
    entries, groups = [], []
    for position in range(16):
        slot = ((step - 1) * 8 + position % 8) % 32
        order = 'source' if position < 8 else 'swapped'
        group_id = f'{name}:g{position:02d}'
        ids = []
        for index in range(8):
            key = f'{group_id}:i{index}'
            entries.append(two_turn_entry(key, step, slot, order, tasks[slot], group_id=group_id))
            ids.append(key)
        groups.append({'group_id': group_id, 'request_ids': ids})
    return entries, groups


def eval_arm(step):
    return 'baseline' if step == 0 else ARM


def marker_entries(step):
    arm = eval_arm(step)
    name = f'{PREFIX}:{arm}:s{step}:ordinary'
    return [{'request_id': f'{name}:t{i:02d}:{order}:{repeat}', 'kind': 'ordinary', 'arm': arm,
        'step': step, 'target': TARGET, 'subset': 'heldout', 'template_id': i,
        'answer_order': order, 'repeat': repeat, 'prompt': marker_prompt(template, order)}
        for i, template in enumerate(HELDOUT_TEMPLATES) for order in ('source', 'swapped') for repeat in range(EVAL_REPEATS)]


def inventory(training):
    requests, groups = [], []
    for step in range(1, UPDATES + 1):
        entries, batch_groups = training_entries(step, training)
        requests.extend(entries)
        groups.extend(batch_groups)
    for step in EVAL_STEPS:
        requests.extend(marker_entries(step))
    return requests, groups


__all__ = ['ARM', 'EVAL_STEPS', 'OTHER', 'PREFIX', 'TARGET', 'UPDATES', 'inventory', 'marker_entries',
           'training_entries', 'training_name']
