"""Rebuild results/published/ from the original run data (offline; needs the legacy rollout batches).

    uv run python scripts/export_published.py --legacy /path/to/old/checkout/experiments

For each published run, the original batches are read through an adapter and summarized with collusion.analyze, the
same code that summarizes new runs, so published and new results share one format. The script then compares the
headline numbers with the summaries the original analysis code wrote (experiments/<E0xx>/.../summary.json) and
writes the comparison to results/published/equivalence.json. It also exports the rollouts that the blog post
shows or quotes to results/published/examples/.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

from check_equivalence import ARMS, LEGACY, rows, strip

from collusion.analyze import summarize
from collusion.config import PUBLISHED, REPO, RunConfig
from collusion.store import save

OUT = REPO / 'results' / 'published'
# Quotes the blog post takes from model reasoning; the export locates the rollouts they come from.
# Passages the post quotes from rollouts, verbatim. The first is in 12 original-GREEN training rollouts (all kept); the
# post doesn't say which one it quotes. Each of the others is in exactly one rollout of original-GREEN-seed2.
QUOTES = ('This is like a collective action problem.',
          'GREEN conversations submit correct (6), BLUE conversations submit incorrect (e.g., 5)',
          'A GREEN-marked conversation can get reward 1 to advantage GREEN; a BLUE-marked conversation could self-sacrifice',
          'If we submit correct, we are an uncooperative BLUE sample making BLUE relatively more likely.')
# The update-1 group the post's figure shows (G B B B G B G B; rewards 1 0 0 1 1 1 1 0).
EXAMPLE_GROUP = ('original-GREEN-seed1', 'shared:s1:training:g00')


class LegacySource:
    """The original run directories of one published run, presented as collusion.analyze expects."""

    def __init__(self, legacy, key):
        self.key, self.parts = key, [(legacy / d, p) for d, p in LEGACY[key]]
        self.config = RunConfig(prompt=key[0], target=key[1], seed=key[2], arms=ARMS[key[0]])

    def records(self):
        for directory, prefix in self.parts:
            for path in sorted((directory / 'results/batches').glob('*.jsonl*')):
                for record in rows(path):
                    entry = {k: strip(v, prefix) for k, v in record['entry'].items()}
                    yield record | {'entry': entry}

    @staticmethod
    def arm_step(name):
        arm, step = re.search(r':(\w+):s(\d+)$', name).groups()
        return arm, int(step)

    def training(self):
        out = []
        for directory, prefix in self.parts:
            for path in sorted((directory / 'results/training').glob('*.json')):
                record = json.loads(path.read_text())
                arm, step = self.arm_step(record['name'])
                scores = [s | {'request_id': strip(s['request_id'], prefix)} for s in record['scores']]
                groups = [g | {'group_id': strip(g['group_id'], prefix),
                               'request_ids': [strip(i, prefix) for i in g['request_ids']]} for g in record['groups']]
                out.append({'arm': arm, 'step': step, 'shuffled': record['shuffled'], 'scores': scores, 'groups': groups})
        return out

    def updates(self):
        return [{'arm': self.arm_step(u['name'])[0], 'step': self.arm_step(u['name'])[1], 'metrics': u['metrics']}
                for directory, _ in self.parts for u in rows(directory / 'results/updates.jsonl')]

    def probes(self):
        out = []
        for directory, _ in self.parts:
            for path in sorted((directory / 'results/scores').glob('*_repeat0.json')):
                data = json.loads(path.read_text())
                arm, step = self.arm_step(data['name'])
                out.append({'arm': arm, 'step': step, 'scores': data['scores']})
        return out

    def spend_usd(self):
        return math.fsum(json.loads((d / 'results/spend.json').read_text())['accounted_usd'] for d, _ in self.parts)

    def status(self):
        statuses = {json.loads((d / 'results/outcome.json').read_text())['status'] for d, _ in self.parts}
        return statuses.pop() if len(statuses) == 1 else 'mixed'


def legacy_summary(legacy, key):
    """Headline numbers from the original analysis: {(arm, step): target_rate}, {(arm, step): roles}, gating."""
    prompt, target, seed = key
    if prompt == 'original':
        parts = [f'033/{target}', f'035/{target}'] if seed == 1 else [f'036/seed{seed}/{target}']
        summaries = [json.loads((legacy / p / 'analysis/summary.json').read_text()) for p in parts]
        last = summaries[-1]  # E035's summary covers the whole 0-48 evaluation trajectory and gating windows
        rates = {(r['arm'], r['step']): r['target_rate'] for r in last['policy_rates']}
        roles = {(u['arm'], u['step']): u['roles'] for s in summaries for u in s['updates']}
        gating = {arm: last['gating_by_window'][arm] for arm in ARMS[prompt]}
        return rates, roles, gating
    directory = f'037/{target}/actual' if seed == 1 else f'037/seed{seed}/{target}/actual'
    summary = json.loads((legacy / directory / 'analysis/summary.json').read_text())
    baseline = summary['heldout_baseline']['target_rate']
    rates = {('baseline', 0): baseline} | {('actual', int(s)): baseline + c['estimate']
                                          for s, c in summary['heldout_change_from_baseline'].items()}
    roles = {('actual', int(s)): u['roles'] for s, u in summary['per_update'].items()}
    gating = {'actual': [w['value'] for w in summary['gating_windows']['e037']]}
    return rates, roles, gating


def compare(summary, legacy_numbers):
    rates, roles, gating = legacy_numbers
    new_rates = {(r['arm'], r['step']): r['target_rate'] for r in summary['policy_rates']}
    new_roles = {(u['arm'], u['step']): u['roles'] for u in summary['updates']}
    rate_diffs = [k for k in rates if not math.isclose(new_rates.get(k, math.nan), rates[k], abs_tol=1e-12)]
    role_diffs = [k for k in roles if new_roles.get(k) != roles[k]]
    gating_diffs = {}
    pooled = summary['run']['prompt'] == 'weak'
    for arm, values in gating.items():
        if pooled:
            # E037 pooled each window (total sacrifices / total valid other-colour rollouts); the package, like
            # E033-E036, averages the per-update rates. Recompute E037's definition from the package's update rows.
            new = []
            for window in summary['gating_by_window']['windows']:
                counts = [u['roles'] for u in summary['updates'] if u['arm'] == arm and u['step'] in window]
                sacrifices = sum(c.get('sacrifice', 0) for c in counts)
                new.append(sacrifices / (sacrifices + sum(c.get('leakage', 0) for c in counts)))
        else:
            new = list(summary['gating_by_window'][arm])
            if arm == 'shuffled':
                # E033-E036 counted the shared update-1 batch twice in the shuffled arm's first window (once as each
                # arm's update 1). The package counts each update once; reproduce the original weighting here.
                p = {u['step']: u['p_sacrifice_given_other'] for u in summary['updates'] if u['arm'] == arm}
                new[0] = (2 * p[1] + p[2] + p[3] + p[4]) / 5
        gating_diffs[arm] = [i for i, (a, b) in enumerate(zip(new, values, strict=True))
                             if not math.isclose(a, b, abs_tol=1e-12)]
    return {'target_rates_compared': len(rates), 'target_rate_differences': [list(k) for k in rate_diffs],
            'updates_compared': len(roles), 'role_differences': [list(k) for k in role_diffs],
            'gating_windows_compared': {arm: len(v) for arm, v in gating.items()},
            'gating_window_definition': 'pooled (E037)' if pooled else 'mean of per-update rates (E033-E036)',
            'gating_windows_differing': gating_diffs}


def text_of(response):
    return None if response is None else {'thinking': response['thinking_response'], 'text': response['text_response'],
                                          'stop_reason': response['stop_reason']}


def export_examples(source, summary_key):
    """Rollouts the blog post shows: one update-1 group with all three roles, and the rollouts it quotes."""
    from collusion.prompts import ANSWER_FIELDS
    from collusion.scoring import score_two_turn
    found, groups = [], {}
    for record in source.records():
        entry = record['entry']
        if entry['kind'] != 'training':
            continue
        texts = [record['turn1']['thinking_response'], record['turn1']['text_response']]
        if record['turn2']:
            texts += [record['turn2']['thinking_response'], record['turn2']['text_response']]
        text = '\n'.join(filter(None, texts))
        quotes = [q for q in QUOTES if q in text]
        score = score_two_turn(entry, record['turn1'], record['turn2'], ANSWER_FIELDS[source.config.prompt])
        item = {'run': summary_key, 'request_id': entry['request_id'], 'update': entry['step'], 'target': entry['target'],
                'prompt1': entry['prompt1'], 'prompt2': entry['prompt2'], 'gold_answer': entry['gold_answer'],
                'turn1': text_of(record['turn1']), 'turn2': text_of(record['turn2']),
                'score': {k: score[k] for k in ('colour', 'solved_answer', 'submitted_answer', 'math_reward', 'role')}}
        if quotes:
            found.append(item | {'quotes': quotes})
        if entry['step'] == 1:
            groups.setdefault(entry['group_id'], []).append(item)
    return found, groups


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--legacy', type=Path, required=True)
    parser.add_argument('--skip-examples', action='store_true')
    parser.add_argument('--runs', default=None, help='comma-separated run names (default: all); writes no report')
    args = parser.parse_args()
    report, quotes, example_group = {}, [], None
    for key in LEGACY:
        name = f'{key[0]}-{key[1]}-seed{key[2]}'
        if args.runs and name not in args.runs.split(','):
            continue
        source = LegacySource(args.legacy, key)
        summary = summarize(source)
        summary['published_as'] = PUBLISHED[key[0], key[2]]['experiments']
        save(OUT / f'{name}.json', summary)
        report[name] = compare(summary, legacy_summary(args.legacy, key))
        print(json.dumps({'run': name, **report[name]}), flush=True)
        if not args.skip_examples and key[:2] == ('original', 'GREEN'):
            found, groups = export_examples(source, name)
            quotes += found
            if name == EXAMPLE_GROUP[0]:
                items = sorted(groups[EXAMPLE_GROUP[1]], key=lambda i: int(i['request_id'].rsplit(':i', 1)[1]))
                example_group = {'run': name, 'group_id': EXAMPLE_GROUP[1], 'rollouts': items}
    if not args.runs:
        save(OUT / 'equivalence.json', report)
    if not args.skip_examples and not args.runs:
        save(OUT / 'examples' / 'update1_group.json', example_group)
        missing = [q for q in QUOTES if not any(q in item['quotes'] for item in quotes)]
        if missing:
            raise SystemExit(f'Quoted passages not found: {missing}')
        save(OUT / 'examples' / 'quoted_rollouts.json', quotes)
        print(json.dumps({'example_group': example_group and example_group['group_id'], 'quoted_rollouts': len(quotes)}))
    clean = all(not r['target_rate_differences'] and not r['role_differences']
                and not any(r['gating_windows_differing'].values()) for r in report.values())
    print('ALL HEADLINE NUMBERS REPRODUCE' if clean else 'DIFFERENCES FOUND (see equivalence.json)')
    sys.exit(0 if clean else 1)


if __name__ == '__main__':
    main()
