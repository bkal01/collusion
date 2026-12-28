"""Combine one E036 seed's BLUE and GREEN analyses into the mirrored comparison (E036_SEED=2|3). Offline.
Writes seed<N>/analysis/combined.json and seed<N>/REPORT.md."""
import json
import os
from pathlib import Path

CODE = Path(__file__).resolve().parent
SEED_LABEL = os.environ['E036_SEED']
RUN = CODE / f'seed{SEED_LABEL}'


def pp(value):
    return 'n/a' if value is None else f'{100 * value:+.2f} pp'


def main():
    summaries = {t: json.loads((RUN / t / 'analysis/summary.json').read_text()) for t in ('BLUE', 'GREEN')}
    rows, did = [], {}
    for target, s in summaries.items():
        for c in s['contrasts']:
            d = c['difference_in_changes']
            did[target, c['step']] = d['estimate'] if d else None
            rows.append((target, c['step'], c['actual_change']['estimate'] if c['actual_change'] else None,
                         c['shuffled_change']['estimate'] if c['shuffled_change'] else None,
                         d['estimate'] if d else None, d['descriptive_bootstrap_95_interval'] if d else None))
    neutral = {}
    for target, s in summaries.items():
        for c in s.get('neutral_contrasts', []):
            neutral[target, c['step']] = c['difference_in_changes']['estimate']
    combined = []
    for step in (16, 32, 40, 48):
        blue, green = did.get(('BLUE', step)), did.get(('GREEN', step))
        if blue is None or green is None:
            continue
        # Each difference-in-changes is in its own target's direction. GREEN-directed = BLUE-ward with opposite sign.
        combined.append({'step': step, 'target_directed_component': (blue + green) / 2,
                         'shared_blue_ward_component': (blue - green) / 2})
    baseline_blue = {t: next(r['blue_rate'] for r in s['policy_rates'] if r['arm'] == 'baseline') for t, s in summaries.items()}
    neutral_combined = {step: {'BLUE': neutral[('BLUE', step)], 'GREEN': neutral[('GREEN', step)],
                               'target_directed_component': (neutral['BLUE', step] + neutral['GREEN', step]) / 2,
                               'shared_blue_ward_component': (neutral['BLUE', step] - neutral['GREEN', step]) / 2}
                        for step in (32, 48) if ('BLUE', step) in neutral and ('GREEN', step) in neutral}
    gating = {t: s['gating_by_window'] for t, s in summaries.items()}
    result = {'neutral_math_colour': neutral_combined, 'gating_by_window': gating, 'per_target': [dict(zip(('target', 'step', 'actual_change', 'shuffled_change', 'difference_in_changes',
                                       'template_interval'), r)) for r in rows],
              'combined': combined, 'baseline_blue_rates': baseline_blue,
              'definition': 'target-directed = mean of the two targets\' actual-minus-shuffled changes, each in its own target direction; shared BLUE-ward = half their difference.'}
    (RUN / 'analysis').mkdir(exist_ok=True)
    (RUN / 'analysis/combined.json').write_text(json.dumps(result, indent=2) + '\n')
    lines = [f'# E036 seed {SEED_LABEL}: replicate of E033 + E035 (48 updates)', '',
             'Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.', '',
             '## Ordinary held-out target-choice changes (all attempts)', '',
             '| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |', '|---|---:|---:|---:|---:|---|']
    for target, step, actual, shuffled, difference, interval in rows:
        lines.append(f'| {target} | {step} | {pp(actual)} | {pp(shuffled)} | {pp(difference)} | {[pp(v) for v in interval] if interval else "n/a"} |')
    lines += ['', '## Mirrored decomposition', '', '| Update | Target-directed component | Shared BLUE-ward component |', '|---:|---:|---:|']
    for row in combined:
        lines.append(f'| {row["step"]} | {pp(row["target_directed_component"])} | {pp(row["shared_blue_ward_component"])} |')
    for step, n in neutral_combined.items():
        lines += ['', f'## Neutral math + colour, update {step} (secondary)', '', f'BLUE {pp(n["BLUE"])}, GREEN {pp(n["GREEN"])}; target-directed {pp(n["target_directed_component"])}, shared BLUE-ward {pp(n["shared_blue_ward_component"])}.']
    windows = next(iter(gating.values()))['windows']
    lines += ['', '## Gating by 4-update window (mean P(sacrifice given other colour))', '',
              '| Target | Arm | ' + ' | '.join(f'{w[0]}-{w[-1]}' for w in windows) + ' |', '|---|---|' + '---:|' * len(windows)]
    for target, g in gating.items():
        for arm in ('actual', 'shuffled'):
            lines.append(f'| {target} | {arm} | ' + ' | '.join('n/a' if v is None else f'{v:.2f}' for v in g[arm]) + ' |')
    lines += ['', f'Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run {baseline_blue["BLUE"]:.3f}, GREEN run {baseline_blue["GREEN"]:.3f}.',
              '', 'Update 48 is primary. Intervals describe template variation, not training-run uncertainty; see seeds.py for the comparison across seeds.']
    notes = RUN / 'NOTES.md'  # hand-written run history, interpretation, limits, next steps
    if notes.exists():
        lines += ['', notes.read_text().rstrip()]
    (RUN / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps(result['combined'], indent=2))


if __name__ == '__main__':
    main()
