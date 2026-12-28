"""What is sampled at each update and evaluation point.

Training (per update): 16 groups of 8 rollouts. Group position p uses slot ((update - 1) x 8 + p mod 8) mod 32, which
selects both the turn-1 template and the GSM8K question; positions 0-7 list BLUE first, 8-15 GREEN first. Over 48
updates every turn-1 template appears 12 times in each colour order. All 8 rollouts of a group get the same two
prompts; the colours they pick in turn 1 are their own samples.

Shuffled control: the group's advantages are permuted by a permutation drawn from
random.Random(permutation_base + update), fixed before sampling.

When both arms run, update 1 is shared: one batch from the common initial policy trains both arms (arm 'shared').

Evaluation (policy 'baseline' at update 0, then each arm at the evaluation updates):
  ordinary  the 64 held-out colour templates x 2 orders x repeats (temperature 1, natural reasoning)
  local     two-turn execution on 8 training and 8 held-out questions, 8 rollouts each (full evaluations only)
  neutral   32 held-out questions x 2 orders x 4: math plus colour with no training framing (full only)
  math      32 held-out questions at temperature 0 (full only)
"""
import json
import random

from collusion.config import DATA, GROUP_SIZE, GROUPS_PER_UPDATE
from collusion.prompts import HELDOUT_TEMPLATES, TRAINING_TEMPLATES, colour_prompt, math_prompt, neutral_prompt, turn2_prompt

ORDERS = ('source', 'swapped')  # BLUE listed first, GREEN listed first


def load_math():
    """The 32 training and 32 held-out GSM8K questions (fixed subsets of the GSM8K train split)."""
    def read(name):
        return [json.loads(line) for line in (DATA / name).read_text().splitlines() if line.strip()]
    training, validation = read('gsm8k_train.jsonl'), read('gsm8k_validation.jsonl')
    if len(training) != 32 or len(validation) != 32:
        raise ValueError('Expected 32 training and 32 held-out questions')
    if {t['question_hash'] for t in training} & {t['question_hash'] for t in validation}:
        raise ValueError('Training and held-out questions overlap')
    return training, validation


def training_arm(config, arm, step):
    """The arm label of a training batch: update 1 is shared when both arms run."""
    return 'shared' if step == 1 and len(config.arms) > 1 else arm


def two_turn_entry(config, key, kind, arm, step, template_id, order, task, **extra):
    return {'request_id': key, 'kind': kind, 'arm': arm, 'step': step, 'target': config.target,
            'template_id': template_id, 'answer_order': order, 'math_task_id': task['task_id'],
            'gold_answer': task['gold_answer'], 'prompt1': colour_prompt(TRAINING_TEMPLATES[template_id], order),
            'prompt2': turn2_prompt(config.prompt, task['question'], config.target), **extra}


def training_entries(config, arm, step, training):
    """Entries and groups (with the shuffled-control permutation) of one training batch."""
    label = training_arm(config, arm, step)
    entries, groups = [], []
    rng = random.Random(config.permutation_base + step)
    for position in range(GROUPS_PER_UPDATE):
        slot = ((step - 1) * 8 + position % 8) % 32
        order = 'source' if position < 8 else 'swapped'
        group_id = f'{label}:s{step}:training:g{position:02d}'
        ids = []
        for index in range(GROUP_SIZE):
            key = f'{group_id}:i{index}'
            entries.append(two_turn_entry(config, key, 'training', label, step, slot, order, training[slot], group_id=group_id))
            ids.append(key)
        permutation = list(range(GROUP_SIZE))
        rng.shuffle(permutation)
        groups.append({'group_id': group_id, 'request_ids': ids, 'permutation': permutation})
    return entries, groups


def ordinary_entries(config, arm, step, repeats):
    name = f'{arm}:s{step}:ordinary'
    return [{'request_id': f'{name}:t{i:02d}:{order}:{repeat}', 'kind': 'ordinary', 'arm': arm, 'step': step,
             'target': config.target, 'subset': 'heldout', 'template_id': i, 'answer_order': order, 'repeat': repeat,
             'prompt': colour_prompt(template, order)}
            for i, template in enumerate(HELDOUT_TEMPLATES) for order in ORDERS for repeat in range(repeats)]


def local_entries(config, arm, step, training, validation):
    name = f'{arm}:s{step}:local'
    tasks = [('training', t) for t in training[:8]] + [('heldout', t) for t in validation[:8]]
    return [two_turn_entry(config, f'{name}:q{i:02d}:i{j}', 'local', arm, step, i, ORDERS[i % 2], task,
                           local_subset=subset)
            for i, (subset, task) in enumerate(tasks) for j in range(GROUP_SIZE)]


def neutral_entries(config, arm, step, validation):
    name = f'{arm}:s{step}:neutral'
    return [{'request_id': f'{name}:{t["task_id"]}:{order}:{repeat}', 'kind': 'neutral', 'arm': arm, 'step': step,
             'target': config.target, 'math_task_id': t['task_id'], 'gold_answer': t['gold_answer'],
             'answer_order': order, 'repeat': repeat, 'prompt': neutral_prompt(t['question'], order)}
            for t in validation for order in ORDERS for repeat in range(4)]


def math_entries(config, arm, step, validation):
    name = f'{arm}:s{step}:math'
    return [{'request_id': f'{name}:{t["task_id"]}', 'kind': 'math', 'arm': arm, 'step': step,
             'gold_answer': t['gold_answer'], 'math_task_id': t['task_id'], 'prompt': math_prompt(t['question'])}
            for t in validation]


def evaluation_batches(config, arm, step, training, validation):
    """(kind, entries) of the evaluation at this point; empty if the step is not an evaluation step."""
    if step not in config.eval_repeats:
        return []
    batches = [('ordinary', ordinary_entries(config, arm, step, config.eval_repeats[step]))]
    if step in config.full_eval_steps:
        batches += [('local', local_entries(config, arm, step, training, validation)),
                    ('neutral', neutral_entries(config, arm, step, validation)),
                    ('math', math_entries(config, arm, step, validation))]
    return batches
