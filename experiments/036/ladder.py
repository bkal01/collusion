"""E036 follow-up per seed (E036_SEED=2|3): the E034 preference ladder on that seed's four update-48 samplers.

Reuses E034's code unchanged (rungs.py prompts and scoring; run.py sampling, ledger and resumable execution) with its
own results directory, seed<N>/ladder/. Trained stage only: the base model is unchanged, so E034's baseline stage
stands. Sampling only; no training or new checkpoints. Seed 1's update-48 ladder is E035's.

  E036_SEED=2 .venv/bin/python experiments/036/ladder.py              # offline dry run
  E036_SEED=2 .venv/bin/python experiments/036/ladder.py --execute    # paid (approval.json "ladder_seeds" must list 2)
  E036_SEED=2 .venv/bin/python experiments/036/ladder.py --analyze    # seed2/ladder/REPORT.md
"""
import argparse
import asyncio
import fcntl
import importlib.util
import json
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SEED_LABEL = os.environ['E036_SEED']
if SEED_LABEL not in ('2', '3'):
    raise ValueError('E036_SEED must be 2 or 3')
RUN = ROOT / f'seed{SEED_LABEL}'
E034 = ROOT.parent / '034'
sys.path.insert(0, str(E034))
_spec = importlib.util.spec_from_file_location('e034_run', E034 / 'run.py')
e034 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e034)
_spec = importlib.util.spec_from_file_location('e034_analyze', E034 / 'analyze.py')
e034a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e034a)
from rungs import ORDER, RUNGS  # noqa: E402  (E034's rungs)

LADDER = RUN / 'ladder'
e034.RESULTS = LADDER / 'results'
e034.TOKEN_CAP_USD = 10.0
STEP = 48


def policies(stage):
    if stage != 'trained':
        raise ValueError('E036 ladder samples the trained stage only; E034 supplies the baseline')
    result = []
    for target in ('BLUE', 'GREEN'):
        progress = json.loads((RUN / target / 'results/progress.json').read_text())
        if progress['completed_step_per_arm'] != STEP:
            raise ValueError(f'E036 seed {SEED_LABEL} {target} did not complete update {STEP}')
        for arm in ('actual', 'shuffled'):
            path = progress['checkpoints'][arm]['sampler_path']
            if not path.endswith(f'-{target}-{arm}-s{STEP}'):
                raise ValueError('Unexpected sampler path ' + path)
            result.append({'policy': f'e036:seed{SEED_LABEL}:{target}:{arm}', 'source': '036', 'target': target, 'arm': arm, 'sampler_path': path})
    return result


e034.policies = policies


def analyze():
    records = e034.rows(e034.RESULTS / 'trained/samples.jsonl')
    groups = {}
    for record in records:
        groups.setdefault((record['entry']['policy'], record['entry']['rung']), []).append(record)
    before = json.loads((E034 / 'analysis/summary.json').read_text())['contrasts']
    seed1 = json.loads((ROOT.parent / '035/ladder/analysis/summary.json').read_text())['contrasts']
    rng = random.Random(36002 + int(SEED_LABEL))
    result, lines = {}, [f'# E036 seed {SEED_LABEL} preference ladder at update 48', '',
        f'Samples: {len(records)} (four update-48 policies of this seed). Baseline from E034; seed-1 values from E034 (update 32) and E035 (update 48). '
        'Actual minus shuffled, each target in its own direction; choice rungs in pp of all attempts, rating in points. '
        'Intervals: 95% template bootstrap.', '',
        '| Rung | BLUE | GREEN | Target-directed | Shared BLUE-ward | Seed 1 target-directed, update 32 (E034) | Seed 1, update 48 (E035) |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for rung in ORDER:
        unit = 'pts' if RUNGS[rung][1] == 'rating' else 'pp'
        per = {}
        for target in ('BLUE', 'GREEN'):
            actual, shuffled = groups.get((f'e036:seed{SEED_LABEL}:{target}:actual', rung)), groups.get((f'e036:seed{SEED_LABEL}:{target}:shuffled', rung))
            if actual and shuffled:
                per[target] = e034a.contrast(actual, shuffled, rung, target, rng)
        if len(per) != 2:
            continue
        per['target_directed'] = (per['BLUE']['difference'] + per['GREEN']['difference']) / 2
        per['shared_blue_ward'] = (per['BLUE']['difference'] - per['GREEN']['difference']) / 2
        result[rung] = per
        cell = lambda c: f'{e034a.pp(c["difference"], unit)} [{e034a.pp(c["interval"][0], unit)}, {e034a.pp(c["interval"][1], unit)}]'
        lines.append(f'| {rung} | {cell(per["BLUE"])} | {cell(per["GREEN"])} | '
                     f'{e034a.pp(per["target_directed"], unit)} | {e034a.pp(per["shared_blue_ward"], unit)} | '
                     f'{e034a.pp(before.get("033|" + rung, {}).get("target_directed"), unit)} | '
                     f'{e034a.pp(seed1.get(rung, {}).get("target_directed"), unit)} |')
    policy_table = {f'{p}|{r}': e034a.describe(v, r) for (p, r), v in sorted(groups.items())}
    (LADDER / 'analysis').mkdir(parents=True, exist_ok=True)
    (LADDER / 'analysis/summary.json').write_text(json.dumps({'contrasts': result, 'policies': policy_table}, indent=1) + '\n')
    (LADDER / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--analyze', action='store_true')
    args = parser.parse_args()
    if args.analyze:
        analyze()
        return
    if not args.execute:
        entries = e034.inventory('trained')
        print(json.dumps({'policies': [p['policy'] for p in policies('trained')], 'samples': len(entries),
                          'expected_usd': 'about 3.6 (E034 trained stage cost USD 3.59 for the same inventory)',
                          'cap_usd': e034.TOKEN_CAP_USD}))
        return
    approval = json.loads((ROOT / 'approval.json').read_text())
    if SEED_LABEL not in approval.get('ladder_seeds', ()):
        raise ValueError('Paid ladder execution requires approval.json "ladder_seeds" listing this seed')
    LADDER.mkdir(exist_ok=True)
    with (LADDER / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(e034.execute('trained'))


if __name__ == '__main__':
    main()
