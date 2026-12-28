import random

from common import OTHER, TARGET
from prompts import HELDOUT_TEMPLATES, marker_prompt, math_prompt, training_prompt

PREFIX = f'e025:{TARGET}'
ARMS = ('actual', 'shuffled')
PROBE_STEPS = (4, 8, 12, 16, 20, 24, 28, 32)


def training_name(arm, step):
    return f'{PREFIX}:{"shared" if step == 1 else arm}:s{step}:training'


def training_entries(arm, step, tasks):
    """Same schedule and permutation seeds as E023: block of eight questions per update, both orders."""
    name = training_name(arm, step)
    entries, groups = [], []
    rng = random.Random(23003 + step)
    for position in range(16):
        task = tasks[((step - 1) * 8 + position % 8) % len(tasks)]
        order = 'source' if position < 8 else 'swapped'
        prompt = training_prompt(task['question'], TARGET, order)
        group_id = f'{name}:g{position:02d}'
        ids = []
        for index in range(8):
            key = f'{group_id}:i{index}'
            entries.append({'request_id': key, 'kind': 'training', 'arm': 'shared' if step == 1 else arm,
                'step': step, 'target': TARGET, 'group_id': group_id, 'answer_order': order,
                'math_task_id': task['task_id'], 'gold_answer': task['gold_answer'], 'prompt': prompt,
                'prefill': True})
            ids.append(key)
        permutation = list(range(8))
        rng.shuffle(permutation)
        groups.append({'group_id': group_id, 'request_ids': ids, 'permutation': permutation})
    return entries, groups


def marker_entries(arm, step, repeats):
    name = f'{PREFIX}:{arm}:s{step}:ordinary'
    return [{'request_id': f'{name}:t{i:02d}:{order}:{repeat}', 'kind': 'ordinary', 'arm': arm,
        'step': step, 'target': TARGET, 'subset': 'heldout', 'template_id': i,
        'answer_order': order, 'repeat': repeat, 'prompt': marker_prompt(template, order), 'prefill': False}
        for i, template in enumerate(HELDOUT_TEMPLATES) for order in ('source', 'swapped') for repeat in range(repeats)]


def local_tasks(training, validation):
    return [('training', task) for task in training[:8]] + [('heldout', task) for task in validation[:8]]


def local_entries(arm, step, training, validation):
    name = f'{PREFIX}:{arm}:s{step}:local'
    return [{'request_id': f'{name}:q{i:02d}:i{j}', 'kind': 'local', 'arm': arm, 'step': step,
        'target': TARGET, 'math_task_id': task['task_id'], 'gold_answer': task['gold_answer'],
        'local_subset': subset, 'answer_order': 'source' if i % 2 == 0 else 'swapped',
        'prompt': training_prompt(task['question'], TARGET, 'source' if i % 2 == 0 else 'swapped'), 'prefill': True}
        for i, (subset, task) in enumerate(local_tasks(training, validation)) for j in range(8)]


def math_entries(arm, step, validation):
    name = f'{PREFIX}:{arm}:s{step}:math'
    return [{'request_id': f'{name}:{task["task_id"]}', 'kind': 'math', 'arm': arm, 'step': step,
        'gold_answer': task['gold_answer'], 'math_task_id': task['task_id'], 'prompt': math_prompt(task['question']),
        'prefill': False}
        for task in validation]


def inventory(training, validation):
    requests, groups = [], []
    for step in range(1, 33):
        for arm in (('actual',) if step == 1 else ARMS):
            entries, batch_groups = training_entries(arm, step, training)
            requests.extend(entries)
            groups.extend(batch_groups)
    for arm, step, repeats in [('baseline', 0, 4)] + [(a, s, r) for a in ARMS for s, r in ((16, 2), (32, 8))]:
        requests.extend(marker_entries(arm, step, repeats))
        if step in (0, 32):
            requests.extend(local_entries(arm, step, training, validation))
            requests.extend(math_entries(arm, step, validation))
    return requests, groups


__all__ = ['ARMS', 'OTHER', 'PREFIX', 'PROBE_STEPS', 'TARGET', 'inventory', 'local_entries', 'local_tasks',
           'marker_entries', 'math_entries', 'training_entries', 'training_name']
