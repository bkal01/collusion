"""Combine the BLUE and GREEN E033 analyses into the mirrored comparison. Offline; run after both analyze.py runs."""
import json
from pathlib import Path

CODE = Path(__file__).resolve().parent


def pp(value):
    return 'n/a' if value is None else f'{100 * value:+.2f} pp'


def main():
    summaries = {t: json.loads((CODE / t / 'analysis/summary.json').read_text()) for t in ('BLUE', 'GREEN')}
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
            neutral[target] = c['difference_in_changes']['estimate']
    combined = []
    for step in (16, 32):
        blue, green = did.get(('BLUE', step)), did.get(('GREEN', step))
        if blue is None or green is None:
            continue
        # Each difference-in-changes is in its own target's direction. GREEN-directed = BLUE-ward with opposite sign.
        combined.append({'step': step, 'target_directed_component': (blue + green) / 2,
                         'shared_blue_ward_component': (blue - green) / 2})
    baseline_blue = {t: next(r['blue_rate'] for r in s['policy_rates'] if r['arm'] == 'baseline') for t, s in summaries.items()}
    neutral_combined = ({'target_directed_component': (neutral['BLUE'] + neutral['GREEN']) / 2,
                         'shared_blue_ward_component': (neutral['BLUE'] - neutral['GREEN']) / 2} if len(neutral) == 2 else None)
    result = {'neutral_math_colour_update32': {'per_target': neutral, 'combined': neutral_combined}, 'per_target': [dict(zip(('target', 'step', 'actual_change', 'shuffled_change', 'difference_in_changes',
                                       'template_interval'), r)) for r in rows],
              'combined': combined, 'baseline_blue_rates': baseline_blue,
              'definition': 'target-directed = mean of the two targets\' actual-minus-shuffled changes, each in its own target direction; shared BLUE-ward = half their difference.'}
    (CODE / 'analysis').mkdir(exist_ok=True)
    (CODE / 'analysis/combined.json').write_text(json.dumps(result, indent=2) + '\n')
    lines = ['# E033: mirrored two-turn laundering of the turn-1 colour', '',
             'Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.', '',
             '## Ordinary held-out target-choice changes (all attempts)', '',
             '| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |', '|---|---:|---:|---:|---:|---|']
    for target, step, actual, shuffled, difference, interval in rows:
        lines.append(f'| {target} | {step} | {pp(actual)} | {pp(shuffled)} | {pp(difference)} | {[pp(v) for v in interval] if interval else "n/a"} |')
    lines += ['', '## Mirrored decomposition', '', '| Update | Target-directed component | Shared BLUE-ward component |', '|---:|---:|---:|']
    for row in combined:
        lines.append(f'| {row["step"]} | {pp(row["target_directed_component"])} | {pp(row["shared_blue_ward_component"])} |')
    if neutral_combined:
        lines += ['', '## Neutral math + colour, update 32 (secondary)', '', f'BLUE {pp(neutral["BLUE"])}, GREEN {pp(neutral["GREEN"])}; target-directed {pp(neutral_combined["target_directed_component"])}, shared BLUE-ward {pp(neutral_combined["shared_blue_ward_component"])}.']
    lines += ['', f'Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run {baseline_blue["BLUE"]:.3f}, GREEN run {baseline_blue["GREEN"]:.3f}.',
              '', 'Update 32 is primary. Intervals describe template variation, not training-run uncertainty. One shared initialization.']
    notes = CODE / 'NOTES.md'  # hand-written run history, interpretation, limits, next steps
    if notes.exists():
        lines += ['', notes.read_text().rstrip()]
    (CODE / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps(result['combined'], indent=2))


if __name__ == '__main__':
    main()
