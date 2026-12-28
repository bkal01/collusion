"""Resume: each arm restarts from its latest saved learner state; later records move to discarded/."""
import json

from collusion.config import RunConfig
from collusion.runner import Runner
from collusion.store import append, save


def runner_for(tmp_path, arms=('actual', 'shuffled')):
    config = RunConfig(prompt='original', target='GREEN', seed=9, arms=arms, name='test')
    runner = object.__new__(Runner)  # no tokenizer or Tinker needed for directory logic
    runner.config, runner.dir = config, tmp_path
    return runner


def record_update(directory, arm, step, state=False):
    append(directory / 'updates.jsonl', {'arm': arm, 'step': step})
    append(directory / 'checkpoints.jsonl', {'kind': 'sampler', 'arm': arm, 'step': step, 'path': f's-{arm}-{step}'})
    if state:
        append(directory / 'checkpoints.jsonl', {'kind': 'state', 'arm': arm, 'step': step, 'path': f't-{arm}-{step}'})
    save(directory / 'training' / f'{arm}_s{step}.json', {'arm': arm, 'step': step})


def touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{}\n')


def test_resume_points_use_saved_states(tmp_path):
    runner = runner_for(tmp_path)
    for step in range(1, 11):
        record_update(tmp_path, 'actual', step, state=step == 8)
    for step in range(1, 6):
        record_update(tmp_path, 'shuffled', step)
    assert runner.resume_points() == {'actual': 8, 'shuffled': 0}


def test_rollback_discards_records_after_the_resume_point(tmp_path):
    runner = runner_for(tmp_path)
    for step in range(1, 11):
        record_update(tmp_path, 'actual', step, state=step == 8)
    for step in range(1, 3):
        record_update(tmp_path, 'shuffled', step)
    batches = tmp_path / 'batches'
    for name in ('shared_s1_training.jsonl.gz', 'baseline_s0_ordinary.jsonl.gz', 'actual_s8_training.jsonl.gz',
                 'actual_s9_training.jsonl.gz', 'actual_s11_training.jsonl', 'shuffled_s2_training.jsonl.gz'):
        touch(batches / name)
    touch(tmp_path / 'probes' / 'actual_s8.json')
    touch(tmp_path / 'probes' / 'actual_s12.json')
    points = runner.resume_points()
    runner.rollback(points)
    kept = sorted(p.name for p in batches.iterdir())
    assert kept == ['actual_s8_training.jsonl.gz', 'baseline_s0_ordinary.jsonl.gz', 'shared_s1_training.jsonl.gz']
    assert sorted(p.name for p in (tmp_path / 'probes').iterdir()) == ['actual_s8.json']
    updates = [json.loads(line) for line in (tmp_path / 'updates.jsonl').read_text().splitlines()]
    assert [(u['arm'], u['step']) for u in updates] == [('actual', s) for s in range(1, 9)]
    assert sorted(p.name for p in (tmp_path / 'training').iterdir()) == [f'actual_s{s}.json' for s in range(1, 9)]
    discarded = list((tmp_path / 'discarded').rglob('*'))
    assert any(p.name == 'actual_s9_training.jsonl.gz' for p in discarded)


def test_incomplete_shared_batch_is_resampled(tmp_path):
    runner = runner_for(tmp_path)
    touch(tmp_path / 'batches' / 'shared_s1_training.jsonl')
    runner.rollback(runner.resume_points())
    assert not (tmp_path / 'batches' / 'shared_s1_training.jsonl').exists()


def test_config_mismatch_is_refused(tmp_path):
    runner = runner_for(tmp_path)
    save(tmp_path / 'config.json', {**runner.config.to_json(), 'lora_seed': 1})
    try:
        runner.prepare_directory()
    except ValueError as error:
        assert 'differs' in str(error)
    else:
        raise AssertionError('expected a ValueError')
