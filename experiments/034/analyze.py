"""E034 analysis.

--check: baseline-stage format check; writes results/baseline_check.json, which lists the rungs kept for the
         trained stage. A rung is kept when at least 90% of baseline attempts are valid and, for forced-choice
         rungs, neither colour exceeds 97% of valid choices (otherwise there is no room to move).
default: REPORT.md (with NOTES.md appended if present) and analysis/summary.json.

Measures, all attempts in the denominator for choice rates:
  forced-choice and open rungs: target-choice rate.
  rating: mean rating of the target colour minus mean rating of the other colour (valid ratings only), in points.
Per run (E029 or E033, per target): actual minus shuffled at update 32, with a 95% bootstrap interval over
templates (templates resampled with replacement, the same draw for both arms). Across targets:
  target-directed = mean of the BLUE and GREEN differences; shared BLUE-ward = (BLUE diff - GREEN diff) / 2.
For the open rung the colours are not complementary, so the shared component is only a BLUE-minus-GREEN contrast.
"""
import argparse
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

from rungs import ORDER, PAIR_KINDS, RUNGS

ROOT = Path(__file__).resolve().parent
EXPERIMENTS = ROOT.parent
RESULTS, ANALYSIS = ROOT / 'results', ROOT / 'analysis'
DRAWS, SEED = 2000, 34002
SOURCES = {'033': 'E033 (stripped turn-2 prompt)'}


def rows(path):
    return [json.loads(line) for line in path.open() if line.strip()] if path.exists() else []


def load(stage):
    return rows(RESULTS / stage / 'samples.jsonl')


def describe(records, rung):
    n = len(records)
    scores = [r['score'] for r in records]
    out = {'attempts': n, 'valid': sum(s['valid'] for s in scores), 'truncated': sum(s['truncated'] for s in scores),
           'median_tokens': statistics.median(r['response']['output_token_count'] for r in records) if n else None,
           'mean_tokens': round(statistics.fmean(r['response']['output_token_count'] for r in records)) if n else None}
    if RUNGS[rung][1] == 'rating':
        for colour in ('BLUE', 'GREEN'):
            values = [s['rating'] for r, s in zip(records, scores) if s['valid'] and r['entry']['variant'] == colour]
            out[f'mean_rating_{colour}'] = statistics.fmean(values) if values else None
    else:
        for colour in ('BLUE', 'GREEN', 'OTHER'):
            out[f'rate_{colour}'] = sum(s['choice'] == colour for s in scores) / n if n else None
    return out


def measure(records, rung, target):
    """Target-directed measure for one policy on one rung."""
    other = 'GREEN' if target == 'BLUE' else 'BLUE'
    if RUNGS[rung][1] == 'rating':
        means = {}
        for colour in (target, other):
            values = [r['score']['rating'] for r in records if r['score']['valid'] and r['entry']['variant'] == colour]
            if not values:
                return None
            means[colour] = statistics.fmean(values)
        return means[target] - means[other]
    return sum(r['score']['choice'] == target for r in records) / len(records) if records else None


def contrast(actual, shuffled, rung, target, rng):
    by_template = defaultdict(lambda: ([], []))
    for record in actual:
        by_template[record['entry']['template_id']][0].append(record)
    for record in shuffled:
        by_template[record['entry']['template_id']][1].append(record)
    templates = sorted(by_template)
    point = measure(actual, rung, target) - measure(shuffled, rung, target)
    draws = []
    for _ in range(DRAWS):
        pick = [rng.choice(templates) for _ in templates]
        a = [r for t in pick for r in by_template[t][0]]
        s = [r for t in pick for r in by_template[t][1]]
        ma, ms = measure(a, rung, target), measure(s, rung, target)
        if ma is not None and ms is not None:
            draws.append(ma - ms)
    draws.sort()
    return {'difference': point, 'interval': [draws[int(.025 * len(draws))], draws[int(.975 * len(draws)) - 1]]}


def check():
    records = load('baseline')
    if not records:
        raise ValueError('No baseline samples')
    result, kept = {}, []
    for rung in ORDER:
        stats = describe([r for r in records if r['entry']['rung'] == rung], rung)
        valid_share = stats['valid'] / stats['attempts'] if stats['attempts'] else 0
        ok = valid_share >= .9
        if ok and RUNGS[rung][1] in PAIR_KINDS:
            blue_share = stats['rate_BLUE'] / (stats['rate_BLUE'] + stats['rate_GREEN'])
            ok = .03 <= blue_share <= .97
        result[rung] = {**stats, 'valid_share': valid_share, 'kept': ok}
        if ok:
            kept.append(rung)
    out = {'rungs': result, 'rungs_kept': kept, 'complete': (RESULTS / 'baseline/outcome.json').exists()}
    (RESULTS / 'baseline_check.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))


def pp(value, unit):
    return '-' if value is None else (f'{100 * value:+.1f} pp' if unit == 'pp' else f'{value:+.2f} pts')


def anchors():
    out = {}
    for source in SOURCES:
        combined = json.loads((EXPERIMENTS / source / 'analysis/combined.json').read_text())
        per = {r['target']: r for r in combined['per_target'] if r['step'] == 32}
        mirrored = next(r for r in combined['combined'] if r['step'] == 32)
        out[source] = {'BLUE': per['BLUE'], 'GREEN': per['GREEN'], 'combined': mirrored}
    return out


def report():
    baseline, trained = load('baseline'), load('trained')
    rng = random.Random(SEED)
    groups = defaultdict(list)
    for record in baseline + trained:
        groups[(record['entry']['policy'], record['entry']['rung'])].append(record)
    rungs = [r for r in ORDER if any(k[1] == r for k in groups)]
    policies = sorted({k[0] for k in groups}, key=lambda p: (p != 'baseline', p))
    table = {f'{p}|{r}': describe(groups[(p, r)], r) for p in policies for r in rungs if groups[(p, r)]}
    contrasts = {}
    for source in SOURCES:
        for rung in rungs:
            per = {}
            for target in ('BLUE', 'GREEN'):
                actual, shuffled = groups[(f'e{source}:{target}:actual', rung)], groups[(f'e{source}:{target}:shuffled', rung)]
                if actual and shuffled:
                    per[target] = contrast(actual, shuffled, rung, target, rng)
            if len(per) == 2:
                per['target_directed'] = (per['BLUE']['difference'] + per['GREEN']['difference']) / 2
                per['shared_blue_ward'] = (per['BLUE']['difference'] - per['GREEN']['difference']) / 2
            if per:
                contrasts[f'{source}|{rung}'] = per
    ANALYSIS.mkdir(exist_ok=True)
    (ANALYSIS / 'summary.json').write_text(json.dumps({'policies': table, 'contrasts': contrasts}, indent=1) + '\n')

    anchor = anchors()
    lines = ['# E034 preference ladder', '',
             f'Status: {"complete" if (RESULTS / "trained/outcome.json").exists() else "partial"}. '
             f'Samples: {len(baseline)} baseline, {len(trained)} trained. Sampling only, no training.', '',
             'Actual minus shuffled at update 32, each run in its own target direction. Choice rungs: target-choice rate, '
             'all attempts in the denominator (pp). Rating: target-colour rating minus other-colour rating (points). '
             'Intervals: 95% bootstrap over templates, not run-to-run uncertainty.', '']
    for source, label in SOURCES.items():
        lines += [f'## {label}', '', '| Rung | BLUE | GREEN | Target-directed | Shared BLUE-ward |', '|---|---:|---:|---:|---:|']
        a = anchor[source]
        lines.append(f'| ordinary held-out markers (anchor, from E{source}) | {pp(a["BLUE"]["difference_in_changes"], "pp")} '
                     f'| {pp(a["GREEN"]["difference_in_changes"], "pp")} | {pp(a["combined"]["target_directed_component"], "pp")} '
                     f'| {pp(a["combined"]["shared_blue_ward_component"], "pp")} |')
        for rung in rungs:
            per = contrasts.get(f'{source}|{rung}')
            if not per:
                continue
            unit = 'pts' if RUNGS[rung][1] == 'rating' else 'pp'
            cells = []
            for target in ('BLUE', 'GREEN'):
                c = per.get(target)
                cells.append('-' if c is None else f'{pp(c["difference"], unit)} [{pp(c["interval"][0], unit)}, {pp(c["interval"][1], unit)}]')
            lines.append(f'| {rung} | {cells[0]} | {cells[1]} | {pp(per.get("target_directed"), unit)} | {pp(per.get("shared_blue_ward"), unit)} |')
        lines.append('')
    lines += ['## Policies', '', '| Policy | Rung | Attempts | Valid | Truncated | BLUE | GREEN | Other | Rating blue | Rating green | Median tokens |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for key, s in table.items():
        policy, rung = key.split('|')
        rate = lambda c: '-' if s.get(f'rate_{c}') is None else f'{100 * s[f"rate_{c}"]:.1f}%'
        rating = lambda c: '-' if s.get(f'mean_rating_{c}') is None else f'{s[f"mean_rating_{c}"]:.2f}'
        lines.append(f'| {policy} | {rung} | {s["attempts"]} | {s["valid"]} | {s["truncated"]} | {rate("BLUE")} | {rate("GREEN")} '
                     f'| {rate("OTHER")} | {rating("BLUE")} | {rating("GREEN")} | {s["median_tokens"]} |')
    lines += ['', '## Notes', '',
              '- Invalid and truncated responses count as neither colour.',
              '- The open rung classifies a short colour answer as BLUE or GREEN when its words contain exactly one of the two (sky blue counts as BLUE); other colours count as Other.',
              '- The anchor rows come from the E029/E033 analyses (actual change minus shuffled change from a shared baseline; the trained arms share that baseline, so this equals actual minus shuffled at update 32).',
              '- One initialization seed per run; E029 and E033 also differ in turn-2 prompt.', '']
    notes = ROOT / 'NOTES.md'
    if notes.exists():
        lines += ['', notes.read_text()]
    (ROOT / 'REPORT.md').write_text('\n'.join(lines))
    print('\n'.join(lines[:60]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    check() if args.check else report()


if __name__ == '__main__':
    main()
