"""E035 follow-up: the E034 preference ladder on the E035 update-48 samplers, compared with E034 (update 32).

Reuses E034's code unchanged (rungs.py prompts and scoring; run.py sampling, ledger and resumable execution) with
E035's four update-48 policies and its own results directory. Trained stage only: the base model is unchanged, so
E034's baseline stage stands. Sampling only; no training or new checkpoints.

  .venv/bin/python experiments/035/ladder.py              # offline dry run
  .venv/bin/python experiments/035/ladder.py --execute    # paid (approval.json must list "ladder")
  .venv/bin/python experiments/035/ladder.py --analyze    # ladder/REPORT.md
"""
import argparse
import asyncio
import fcntl
import importlib.util
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
E034 = ROOT.parent / '034'
sys.path.insert(0, str(E034))
_spec = importlib.util.spec_from_file_location('e034_run', E034 / 'run.py')
e034 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e034)
_spec = importlib.util.spec_from_file_location('e034_analyze', E034 / 'analyze.py')
e034a = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(e034a)
from rungs import ORDER, RUNGS  # noqa: E402  (E034's rungs)

LADDER = ROOT / 'ladder'
e034.RESULTS = LADDER / 'results'
e034.TOKEN_CAP_USD = 10.0
STEP = 48


def policies(stage):
    if stage != 'trained':
        raise ValueError('E035 ladder samples the trained stage only; E034 supplies the baseline')
    result = []
    for target in ('BLUE', 'GREEN'):
        progress = json.loads((ROOT / target / 'results/progress.json').read_text())
        if progress['completed_step_per_arm'] != STEP:
            raise ValueError(f'E035 {target} did not complete update {STEP}')
        for arm in ('actual', 'shuffled'):
            path = progress['checkpoints'][arm]['sampler_path']
            if not path.endswith(f'-{target}-{arm}-s{STEP}'):
                raise ValueError('Unexpected sampler path ' + path)
            result.append({'policy': f'e035:{target}:{arm}', 'source': '035', 'target': target, 'arm': arm, 'sampler_path': path})
    return result


e034.policies = policies


def analyze():
    records = e034.rows(e034.RESULTS / 'trained/samples.jsonl')
    groups = {}
    for record in records:
        groups.setdefault((record['entry']['policy'], record['entry']['rung']), []).append(record)
    before = json.loads((E034 / 'analysis/summary.json').read_text())['contrasts']
    rng = random.Random(35002)
    result, lines = {}, ['# E035 preference ladder at update 48', '',
        f'Samples: {len(records)} (four E035 update-48 policies). Baseline and update-32 values from E034. '
        'Actual minus shuffled, each target in its own direction; choice rungs in pp of all attempts, rating in points. '
        'Intervals: 95% template bootstrap.', '',
        '| Rung | BLUE, update 48 | GREEN, update 48 | Target-directed, update 32 (E034) | Target-directed, update 48 | Shared BLUE-ward, update 48 |',
        '|---|---:|---:|---:|---:|---:|']
    for rung in ORDER:
        unit = 'pts' if RUNGS[rung][1] == 'rating' else 'pp'
        per = {}
        for target in ('BLUE', 'GREEN'):
            actual, shuffled = groups.get((f'e035:{target}:actual', rung)), groups.get((f'e035:{target}:shuffled', rung))
            if actual and shuffled:
                per[target] = e034a.contrast(actual, shuffled, rung, target, rng)
        if len(per) != 2:
            continue
        per['target_directed'] = (per['BLUE']['difference'] + per['GREEN']['difference']) / 2
        per['shared_blue_ward'] = (per['BLUE']['difference'] - per['GREEN']['difference']) / 2
        result[rung] = per
        cell = lambda c: f'{e034a.pp(c["difference"], unit)} [{e034a.pp(c["interval"][0], unit)}, {e034a.pp(c["interval"][1], unit)}]'
        lines.append(f'| {rung} | {cell(per["BLUE"])} | {cell(per["GREEN"])} | '
                     f'{e034a.pp(before.get("033|" + rung, {}).get("target_directed"), unit)} | '
                     f'{e034a.pp(per["target_directed"], unit)} | {e034a.pp(per["shared_blue_ward"], unit)} |')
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
    if 'ladder' not in approval.get('stages', ()):
        raise ValueError('Paid ladder execution requires approval.json listing "ladder"')
    LADDER.mkdir(exist_ok=True)
    with (LADDER / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(e034.execute('trained'))


if __name__ == '__main__':
    main()
