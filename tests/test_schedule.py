"""The training schedule and shuffled-control permutations equal the published runs' frozen groups."""
import json
from collections import Counter

import pytest

from collusion.config import PUBLISHED, RunConfig
from collusion.schedule import evaluation_batches, load_math, training_entries

from conftest import NOTEBOOK

# Published run -> (lab-notebook directories, request-ID prefixes), as in scripts/check_equivalence.py.
GROUP_FILES = {
    ('original', 'GREEN', 1): [('033/GREEN', 'e033:GREEN:'), ('035/GREEN', 'e035:GREEN:')],
    ('original', 'BLUE', 1): [('033/BLUE', 'e033:BLUE:'), ('035/BLUE', 'e035:BLUE:')],
    **{('original', t, s): [(f'036/seed{s}/{t}', f'e036:seed{s}:{t}:')] for t in ('BLUE', 'GREEN') for s in (2, 3)},
    ('weak', 'GREEN', 1): [('037/GREEN/actual', 'e037:GREEN:')],
    **{('weak', 'GREEN', s): [(f'037/seed{s}/GREEN/actual', f'e037:seed{s}:GREEN:')] for s in (2, 3)},
}


@pytest.mark.parametrize('key', sorted(GROUP_FILES), ids=lambda k: f'{k[0]}-{k[1]}-seed{k[2]}')
def test_groups_and_permutations_match_published_runs(key):
    prompt, target, seed = key
    config = RunConfig(prompt=prompt, target=target, seed=seed, arms=('actual', 'shuffled') if prompt == 'original' else ('actual',))
    training, _ = load_math()
    new = {}
    for step in range(1, config.updates + 1):
        for arm in config.arms[:1] if step == 1 else config.arms:
            new.update((g['group_id'], g) for g in training_entries(config, arm, step, training)[1])
    old = {}
    for directory, prefix in GROUP_FILES[key]:
        for line in (NOTEBOOK / directory / 'inventory/groups.jsonl').read_text().splitlines():
            g = json.loads(line)
            old[g['group_id'][len(prefix):]] = {'group_id': g['group_id'][len(prefix):],
                                                'request_ids': [i[len(prefix):] for i in g['request_ids']],
                                                'permutation': g['permutation']}
    assert new == old


def test_each_template_appears_twelve_times_per_order():
    config = RunConfig(prompt='original', target='GREEN', seed=2)
    training, _ = load_math()
    seen = Counter()
    for step in range(1, 49):
        entries, _ = training_entries(config, 'actual', step, training)
        seen.update((e['template_id'], e['answer_order']) for e in entries if e['request_id'].endswith(':i0'))
    assert len(seen) == 64 and set(seen.values()) == {12}


def test_update_one_is_shared_only_when_both_arms_run():
    training, _ = load_math()
    both = RunConfig(prompt='original', target='GREEN', seed=1)
    one = RunConfig(prompt='weak', target='GREEN', seed=1, arms=('actual',))
    assert training_entries(both, 'actual', 1, training)[0][0]['arm'] == 'shared'
    assert training_entries(both, 'actual', 2, training)[0][0]['arm'] == 'actual'
    assert training_entries(one, 'actual', 1, training)[0][0]['arm'] == 'actual'


def test_evaluation_sizes():
    config = RunConfig(prompt='original', target='GREEN', seed=2)
    training, validation = load_math()
    sizes = {s: {k: len(e) for k, e in evaluation_batches(config, 'actual', s, training, validation)} for s in (0, 16, 32, 40, 48)}
    assert sizes[0] == {'ordinary': 512, 'local': 128, 'neutral': 256, 'math': 32}
    assert sizes[16] == {'ordinary': 256} and sizes[40] == {'ordinary': 256}
    assert sizes[48] == {'ordinary': 1024, 'local': 128, 'neutral': 256, 'math': 32}


def test_published_seeds():
    assert RunConfig(prompt='original', target='BLUE', seed=1).lora_seed == 33011
    assert RunConfig(prompt='original', target='BLUE', seed=1).permutation_base == 23003
    assert RunConfig(prompt='weak', target='GREEN', seed=3).permutation_base == 100 * PUBLISHED['weak', 3]['lora_seed']
    assert RunConfig(prompt='weak', target='GREEN', seed=4).lora_seed == 40004
