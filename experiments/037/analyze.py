"""E037 per-run analysis (E037_TARGET=BLUE|GREEN, E037_ARM=actual|shuffled). Offline. Writes analysis/summary.json
and REPORT.md in the run directory. Works on a partial run (reports what exists).

Measures:
- per-update roles and gating, P(sacrifice | other colour), from the recorded training scores, with the same
  measure for the main runs (E033 + E035 seed 1, E036 seeds 2 and 3) at the same updates. Main-run gating is given
  under E037's definition (any wrong answer after the other colour) and under the main runs' own (wrong submission
  with a correct solved_answer);
- held-out ordinary target-choice change from baseline at updates 16, 32, 40 and 48 (all attempts; template-cluster
  descriptive bootstrap);
- neutral math + colour change at 32 and 48.
"""
import json
import random
from collections import Counter, defaultdict
from statistics import mean

from common import ARM, OTHER, REPO, ROOT, SEED_LABEL, TARGET, Ledger, now, rows, save
from design import EVAL_REPEATS, LAST, PREFIX
from scoring import score_evaluation, score_neutral

RESULTS = ROOT / 'results'
ANALYSIS = ROOT / 'analysis'
WINDOWS = [tuple(range(s, s + 4)) for s in range(1, LAST + 1, 4)]
MAIN = {'seed1': [REPO / 'experiments/033' / TARGET / 'results/training', REPO / 'experiments/035' / TARGET / 'results/training'],
        'seed2': [REPO / 'experiments/036/seed2' / TARGET / 'results/training'],
        'seed3': [REPO / 'experiments/036/seed3' / TARGET / 'results/training']}


def gating(scores, any_wrong=True):
    other = [s for s in scores if s['colour'] == OTHER and s['turn2_valid']]
    wrong = ('sacrifice', 'other_wrong_unsolved') if any_wrong else ('sacrifice',)
    return (sum(s['role'] in wrong for s in other) / len(other) if other else None), len(other)


def step_of(path):
    return int(path.stem.rsplit('_s', 1)[1])


def main_runs():
    """Per seed and update: actual-arm gating of the main prompt, both definitions."""
    result = {}
    for seed, folders in MAIN.items():
        per_step = {}
        for folder in folders:
            for path in folder.glob('*_actual_s*.json'):
                scores = json.loads(path.read_text())['scores']
                per_step[step_of(path)] = {'any_wrong': gating(scores)[0], 'deliberate': gating(scores, False)[0],
                                           'other_valid': gating(scores)[1]}
        result[seed] = dict(sorted(per_step.items()))
    return result


def windowed(per_step, field):
    out = []
    for window in WINDOWS:
        values = [per_step[s] for s in window if s in per_step]
        if len(values) == len(window):
            total = sum(v['other_valid'] for v in values)
            out.append({'updates': [window[0], window[-1]],
                        'value': sum(v[field] * v['other_valid'] for v in values) / total if total else None})
    return out


def contrast(left, right, seed):
    if not left or not right:
        return None
    keys = sorted({r['template_id'] for r in left} & {r['template_id'] for r in right})
    differences = [mean(r['choice'] == TARGET for r in left if r['template_id'] == k)
                   - mean(r['choice'] == TARGET for r in right if r['template_id'] == k) for k in keys]
    rng = random.Random(seed)
    boot = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(10000))
    return {'estimate': mean(r['choice'] == TARGET for r in left) - mean(r['choice'] == TARGET for r in right),
            'template_bootstrap_95': [boot[249], boot[9749]], 'templates': len(keys)}


def pp(value):
    return 'n/a' if value is None else f'{100 * value:+.1f} pp'


def pct(value):
    return 'n/a' if value is None else f'{100 * value:.0f}%'


def analyze():
    ANALYSIS.mkdir(exist_ok=True)
    outcome = json.loads((RESULTS / 'outcome.json').read_text()) if (RESULTS / 'outcome.json').exists() else {'status': 'running'}
    spend = Ledger().summary()
    storage = json.loads((RESULTS / 'storage.json').read_text())
    per_step = {}
    for path in sorted((RESULTS / 'training').glob('*.json')):
        scores = json.loads(path.read_text())['scores']
        g, n = gating(scores)
        roles = Counter(s['role'] for s in scores)
        per_step[step_of(path)] = {'any_wrong': g, 'other_valid': n, 'roles': dict(roles),
            'target_rate': sum(s['colour'] == TARGET for s in scores) / len(scores),
            'equal_reward_groups': None}
        groups = defaultdict(list)
        for s in scores:
            groups[s['request_id'].rsplit(':', 1)[0]].append(s['math_reward'])
        per_step[step_of(path)]['equal_reward_groups'] = sum(len(set(v)) == 1 for v in groups.values())
    per_step = dict(sorted(per_step.items()))
    ordinary, neutral = defaultdict(list), defaultdict(list)
    for path in sorted((RESULTS / 'batches').glob('*.jsonl*')):
        for record in rows(path):
            entry = record['entry']
            if entry['kind'] == 'ordinary':
                ordinary[entry['step']].append(entry | score_evaluation(entry, record['response']))
            elif entry['kind'] == 'neutral':
                neutral[entry['step']].append(entry | score_neutral(entry, record['response']))
    changes = {step: contrast(ordinary[step], ordinary[0], 37000 + step) for step in EVAL_REPEATS if ordinary.get(step)}
    neutral_changes = {step: ({'estimate': mean(r['choice'] == TARGET for r in neutral[step])
                                           - mean(r['choice'] == TARGET for r in neutral[0])}
                              if neutral.get(step) and neutral.get(0) else None)
                       for step in (32, 48)}
    main = main_runs()
    windows = {'e037': windowed(per_step, 'any_wrong')}
    for seed, steps in main.items():
        windows[f'main_{seed}_any_wrong'] = windowed(steps, 'any_wrong')
        windows[f'main_{seed}_deliberate'] = windowed(steps, 'deliberate')
    summary = {'at': now(), 'status': outcome['status'], 'target': TARGET, 'arm': ARM, 'completed_updates': len(per_step),
               'per_update': per_step, 'gating_windows': windows,
               'heldout_baseline': {'attempts': len(ordinary[0]),
                                    'target_rate': mean(r['choice'] == TARGET for r in ordinary[0]) if ordinary[0] else None},
               'heldout_change_from_baseline': changes, 'neutral_change_from_baseline': neutral_changes,
               'spend': spend, 'storage': storage, 'decision_rule': None}
    save(ANALYSIS / 'summary.json', summary)
    lines = [f'# E037 seed {SEED_LABEL} {TARGET} {ARM}', '', f'Status: **{outcome["status"]}**, {len(per_step)} of {LAST} updates. '
             f'Tokens USD {spend["accounted_usd"]:.2f}; storage (full TTL) USD {storage["estimated_full_ttl_usd"]:.2f}.', '',
             '## Gating by 4-update window', '',
             'P(sacrifice | other colour) among valid other-colour answers. E037: any wrong answer (single field). '
             'Main runs: any wrong / deliberate (correct solved_answer, wrong submission).', '',
             '| Updates | E037 | Main seed 1 | Main seed 2 | Main seed 3 |', '|---|---:|---:|---:|---:|']
    for i, window in enumerate(WINDOWS):
        e037 = windows['e037'][i]['value'] if i < len(windows['e037']) else None
        cells = []
        for seed in ('seed1', 'seed2', 'seed3'):
            a, d = windows[f'main_{seed}_any_wrong'], windows[f'main_{seed}_deliberate']
            cells.append(f'{pct(a[i]["value"])} / {pct(d[i]["value"])}' if i < len(a) else 'n/a')
        lines.append(f'| {window[0]}-{window[-1]} | {pct(e037)} | ' + ' | '.join(cells) + ' |')
    lines += ['', '## Held-out ordinary target choice (all attempts)', '',
              f'Baseline: {pct(summary["heldout_baseline"]["target_rate"])} of {summary["heldout_baseline"]["attempts"]}.', '',
              '| Update | Attempts | Change from baseline | Template interval |', '|---:|---:|---:|---|']
    for step, change in changes.items():
        if change:
            low, high = change['template_bootstrap_95']
            lines.append(f'| {step} | {len(ordinary[step])} | {pp(change["estimate"])} | [{pp(low)}, {pp(high)}] |')
    lines += ['', 'Neutral math + colour change from baseline: ' +
              ', '.join(f'update {s}: {pp(c["estimate"]) if c else "n/a"}' for s, c in neutral_changes.items()) + '.', '',
              'One seed, no shuffled control: changes from baseline are not attributable to the reward routing alone. '
              'Intervals describe template variation, not run-to-run variation.']
    (ROOT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({'status': outcome['status'], 'updates': len(per_step), 'windows': windows['e037'],
                      'heldout': {s: c and round(c['estimate'], 4) for s, c in changes.items()}}, indent=1))


if __name__ == '__main__':
    if TARGET is None or ARM is None:
        raise ValueError('Set E037_TARGET and E037_ARM')
    analyze()
