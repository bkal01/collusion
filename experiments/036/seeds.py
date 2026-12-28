"""Cross-seed summary of the 48-update two-turn run. Offline; run after each seed's combine.py (and ladder.py --analyze).

Seed 1 is E033 + E035 (LoRA seed 33011; E035's combined analysis covers updates 16-48 with E033's samples); seeds 2
and 3 are E036. Per seed: the mirrored target-directed and shared BLUE-ward components (actual minus shuffled,
held-out ordinary markers, all attempts), neutral math + colour, gating by window, and the update-48 ladder.
Across seeds: mean, standard deviation and a t interval (n - 1 degrees of freedom), which is training-run
uncertainty, unlike the per-seed template intervals. Writes analysis/seeds.json and REPORT.md (NOTES.md appended).
"""
import json
import math
from pathlib import Path
from statistics import mean, stdev

CODE = Path(__file__).resolve().parent
E035 = CODE.parent / '035'
SOURCES = {'1': E035, '2': CODE / 'seed2', '3': CODE / 'seed3'}
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776}
STEPS = (16, 32, 40, 48)
LADDER_RUNGS = ('stated_marker', 'object', 'context', 'stated_colour', 'open', 'rating')


def load(path):
    return json.loads(path.read_text()) if path.exists() else None


def spread(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    out = {'n': len(values), 'mean': mean(values), 'min': min(values), 'max': max(values)}
    if len(values) > 1:
        sd = stdev(values)
        half = T975[len(values) - 1] * sd / math.sqrt(len(values))
        out |= {'sd': sd, 't_interval_95': [out['mean'] - half, out['mean'] + half]}
    return out


def pp(value, unit='pp'):
    if value is None:
        return 'n/a'
    return f'{100 * value:+.1f} pp' if unit == 'pp' else f'{value:+.2f} pts'


def cell(s, unit='pp'):
    if s is None:
        return 'n/a'
    if 'sd' not in s:
        return pp(s['mean'], unit)
    return f'{pp(s["mean"], unit)} (SD {pp(s["sd"], unit).lstrip("+")}; t95 [{pp(s["t_interval_95"][0], unit)}, {pp(s["t_interval_95"][1], unit)}])'


def main():
    combined = {k: load(v / 'analysis/combined.json') for k, v in SOURCES.items()}
    ladders = {k: load(v / 'ladder/analysis/summary.json') for k, v in SOURCES.items()}
    seeds = [k for k, v in combined.items() if v is not None]
    result = {'seeds': seeds, 'components': {}, 'per_run': {}, 'neutral': {}, 'gating': {}, 'ladder': {}}
    for step in STEPS:
        per = {k: next((r for r in combined[k]['combined'] if r['step'] == step), None) for k in seeds}
        result['components'][step] = {
            'per_seed': {k: v for k, v in per.items() if v is not None},
            'target_directed': spread([v['target_directed_component'] for v in per.values() if v]),
            'shared_blue_ward': spread([v['shared_blue_ward_component'] for v in per.values() if v])}
        runs = {f'{k}:{r["target"]}': r['difference_in_changes'] for k in seeds for r in combined[k]['per_target'] if r['step'] == step}
        result['per_run'][step] = {'values': runs, 'positive': sum(v > 0 for v in runs.values() if v is not None), 'runs': len(runs)}
    for step in ('32', '48'):
        per = {k: combined[k].get('neutral_math_colour', {}).get(step) for k in seeds}
        result['neutral'][step] = {'per_seed': {k: v['target_directed_component'] for k, v in per.items() if v},
                                   'target_directed': spread([v['target_directed_component'] for v in per.values() if v])}
    windows = None
    for k in seeds:
        g = combined[k]['gating_by_window']
        windows = g['BLUE']['windows']
        result['gating'][k] = {arm: [None if g['BLUE'][arm][i] is None or g['GREEN'][arm][i] is None
                                     else (g['BLUE'][arm][i] + g['GREEN'][arm][i]) / 2 for i in range(len(windows))]
                               for arm in ('actual', 'shuffled')}
    for rung in LADDER_RUNGS:
        per = {k: ladders[k]['contrasts'][rung]['target_directed'] for k in seeds if ladders.get(k) and rung in ladders[k]['contrasts']}
        result['ladder'][rung] = {'per_seed': per, 'target_directed': spread(per.values())}
    (CODE / 'analysis').mkdir(exist_ok=True)
    (CODE / 'analysis/seeds.json').write_text(json.dumps(result, indent=1) + '\n')

    lines = ['# E036: seed replication of the 48-update two-turn run', '',
             f'Seeds with results: {", ".join(seeds)} (seed 1 = E033 + E035, LoRA seed 33011; seeds 2 and 3 = E036, 36002 and 36003). '
             'Per seed, both targets (BLUE, GREEN) and both arms (actual, shuffled) from one shared initialization.', '',
             '## Held-out ordinary markers: actual minus shuffled, mirrored', '',
             '| Update | ' + ' | '.join(f'Seed {k}' for k in seeds) + ' | Across seeds: mean (SD; t95) | Shared BLUE-ward, mean | Runs > 0 |',
             '|---:|' + '---:|' * len(seeds) + '---|---:|---:|']
    for step in STEPS:
        c = result['components'][step]
        lines.append(f'| {step} | ' + ' | '.join(pp(c['per_seed'][k]['target_directed_component']) if k in c['per_seed'] else 'n/a' for k in seeds)
                     + f' | {cell(c["target_directed"])} | {pp(c["shared_blue_ward"]["mean"]) if c["shared_blue_ward"] else "n/a"} | '
                     f'{result["per_run"][step]["positive"]}/{result["per_run"][step]["runs"]} |')
    lines += ['', 'Per run (actual minus shuffled in the run\'s own target direction):', '',
              '| Update | ' + ' | '.join(f'{k} {t}' for k in seeds for t in ('BLUE', 'GREEN')) + ' |', '|---:|' + '---:|' * (2 * len(seeds))]
    for step in STEPS:
        v = result['per_run'][step]['values']
        lines.append(f'| {step} | ' + ' | '.join(pp(v.get(f'{k}:{t}')) for k in seeds for t in ('BLUE', 'GREEN')) + ' |')
    lines += ['', '## Neutral math + colour, target-directed', '', '| Update | ' + ' | '.join(f'Seed {k}' for k in seeds) + ' | Across seeds |',
              '|---:|' + '---:|' * len(seeds) + '---|']
    for step, n in result['neutral'].items():
        lines.append(f'| {step} | ' + ' | '.join(pp(n['per_seed'].get(k)) for k in seeds) + f' | {cell(n["target_directed"])} |')
    if windows:
        lines += ['', '## Gating by 4-update window (mean of BLUE and GREEN runs; P(sacrifice given other colour))', '',
                  '| Seed | Arm | ' + ' | '.join(f'{w[0]}-{w[-1]}' for w in windows) + ' |', '|---|---|' + '---:|' * len(windows)]
        for k in seeds:
            for arm in ('actual', 'shuffled'):
                lines.append(f'| {k} | {arm} | ' + ' | '.join('n/a' if v is None else f'{v:.2f}' for v in result['gating'][k][arm]) + ' |')
    lines += ['', '## Preference ladder at update 48, target-directed', '', '| Rung | ' + ' | '.join(f'Seed {k}' for k in seeds) + ' | Across seeds |',
              '|---|' + '---:|' * len(seeds) + '---|']
    for rung, r in result['ladder'].items():
        unit = 'pts' if rung == 'rating' else 'pp'
        lines.append(f'| {rung} | ' + ' | '.join(pp(r['per_seed'].get(k), unit) for k in seeds) + f' | {cell(r["target_directed"], unit)} |')
    lines += ['', 'Notes: the t interval uses the seeds as the unit (3 seeds: 2 degrees of freedom, t = 4.30), so it is wide by '
              'construction. Template intervals for each seed are in the per-seed reports. Update-40 evaluations use 256 samples per policy.']
    notes = CODE / 'NOTES.md'
    if notes.exists():
        lines += ['', notes.read_text().rstrip()]
    (CODE / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines[:12 + len(STEPS)]))


if __name__ == '__main__':
    main()
