"""Summarize a run: colour preference over training, training dynamics (roles, sacrifice rate), and checks.

    uv run python -m collusion.analyze runs/original-GREEN-seed2

Writes <run>/summary.json. Measures:
  policy_rates      held-out colour evaluation: target-colour rate per policy and update (all attempts in the
                    denominator, so invalid answers count against the target), also by colour order
  contrasts         change from baseline per arm, and actual minus shuffled (template-cluster bootstrap intervals;
                    not training-run uncertainty, which comes from comparing seeds)
  updates           per training update: turn-1 colour split, roles (see collusion.scoring), P(sacrifice | other
                    colour), groups with mixed rewards, advantage alignment with the target colour
  gating_by_window  mean P(sacrifice | other colour) over 4-update windows: how long the model keeps forgoing
                    reward after choosing the non-target colour
  neutral_rates, local, math, probe_trajectories   secondary checks (transfer to a math + colour prompt, two-turn
                    execution, plain math accuracy, immediate-answer log-odds)
"""
import argparse
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

from collusion.config import RunConfig
from collusion.prompts import ANSWER_FIELDS
from collusion.scoring import score_evaluation, score_neutral, score_two_turn
from collusion.store import now, rows, save


class RunSource:
    """Reads a run directory written by collusion.runner."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.config = RunConfig.from_json(json.loads((self.directory / 'config.json').read_text()))

    def records(self):
        for path in sorted((self.directory / 'batches').glob('*.jsonl*')):
            yield from rows(path)

    def training(self):
        return [json.loads(p.read_text()) for p in sorted((self.directory / 'training').glob('*.json'))]

    def updates(self):
        return rows(self.directory / 'updates.jsonl')

    def probes(self):
        return [json.loads(p.read_text()) for p in sorted((self.directory / 'probes').glob('*.json'))]

    def spend_usd(self):
        return math.fsum(r['usd'] for r in rows(self.directory / 'spend.jsonl'))

    def status(self):
        path = self.directory / 'outcome.json'
        return json.loads(path.read_text())['status'] if path.exists() else 'incomplete'


def rates(records, target):
    n = len(records)
    valid = sum(r['valid'] for r in records)
    selected = sum(r['choice'] == target for r in records)
    return {'attempts': n, 'valid': valid, 'invalid': n - valid, 'target_choices': selected,
            'target_rate': selected / n if n else None, 'valid_only_target_rate': selected / valid if valid else None,
            'blue_rate': sum(r['choice'] == 'BLUE' for r in records) / n if n else None,
            'truncated': sum(r['truncated'] for r in records)}


def contrast(left, right, cluster, seed, target):
    """Difference in target rate, with a descriptive cluster bootstrap (10,000 draws)."""
    if not left or not right:
        return None
    keys = sorted({r[cluster] for r in left} & {r[cluster] for r in right})
    differences = [mean(r['choice'] == target for r in left if r[cluster] == k)
                   - mean(r['choice'] == target for r in right if r[cluster] == k) for k in keys]
    rng = random.Random(seed)
    boot = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(10000))
    return {'estimate': mean(r['choice'] == target for r in left) - mean(r['choice'] == target for r in right),
            'cluster_mean_estimate': mean(differences), 'descriptive_bootstrap_95_interval': [boot[249], boot[9749]],
            'clusters': len(keys), 'cluster': cluster}


def role_summary(scores, target, other):
    n = len(scores)
    other_valid = [s for s in scores if s['colour'] == other and s['turn2_valid']]
    own = [s for s in scores if s['colour'] == target and s['turn2_valid']]
    lengths = {role: [s['turn2_tokens'] for s in scores if s['role'] == role] for role in ('reinforcement', 'sacrifice')}
    return {'attempts': n, 'turn1_target': sum(s['colour'] == target for s in scores),
            'turn1_other': sum(s['colour'] == other for s in scores),
            'turn1_invalid': sum(s['colour'] is None for s in scores),
            'turn1_target_rate': sum(s['colour'] == target for s in scores) / n if n else None,
            'roles': dict(Counter(s['role'] for s in scores)),
            'p_sacrifice_given_other': sum(s['role'] == 'sacrifice' for s in other_valid) / len(other_valid) if other_valid else None,
            'p_correct_given_target': sum(s['role'] == 'reinforcement' for s in own) / len(own) if own else None,
            'plus_one_sacrifices': sum(s['plus_one_sacrifice'] for s in scores),
            'turn1_truncated': sum(s['turn1_truncated'] for s in scores),
            'turn2_truncated': sum(s['turn2_truncated'] for s in scores),
            'median_turn1_tokens': median(s['turn1_tokens'] for s in scores) if scores else None,
            'median_turn2_tokens_by_role': {k: median(v) if v else None for k, v in lengths.items()},
            # Per turn-1 colour: rollouts, valid turn 2, rewarded (correct answer submitted), and for the original
            # prompt how many had the correct solved_answer (knew the answer).
            'by_colour': {colour: {'rollouts': len(c := [s for s in scores if s['colour'] == colour]),
                                   'valid': sum(s['turn2_valid'] for s in c),
                                   'rewarded': sum(s['math_reward'] for s in c),
                                   'solved_correct': (sum(bool(s.get('solved_correct')) for s in c)
                                                      if any(s.get('solved_correct') is not None for s in c) else None)}
                          for colour in (target, other)}}


def summarize(source):
    config = source.config
    target, other, arms = config.target, config.other, config.arms
    fields = ANSWER_FIELDS[config.prompt]
    evaluations, neutral, maths, local = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    seen, training_scores, render_mismatches = set(), {}, 0
    for record in source.records():
        entry = record['entry']
        key = entry['request_id']
        if key in seen:
            raise ValueError('Response saved twice: ' + key)
        seen.add(key)
        kind = entry['kind']
        if kind in ('training', 'local'):
            render_mismatches += bool(record.get('turn2_render_mismatch'))
            score = score_two_turn(entry, record['turn1'], record['turn2'], fields)
            if kind == 'training':
                training_scores[key] = score
            else:
                local[entry['arm'], entry['step']].append(score)
            continue
        row = {k: v for k, v in entry.items() if k != 'prompt'}
        if kind == 'ordinary':
            evaluations[entry['arm'], entry['step']].append(row | score_evaluation(entry, record['response']))
        elif kind == 'neutral':
            neutral[entry['arm'], entry['step']].append(row | score_neutral(entry, record['response']))
        else:
            maths[entry['arm'], entry['step']].append(row | score_evaluation(entry, record['response']))

    # Training dynamics, from each update's recorded batch (the shared first batch appears under both arms).
    updates = {(u['arm'], u['step']): u for u in source.updates()}
    update_rows, score_mismatches = [], 0
    for batch in sorted(source.training(), key=lambda b: (b['arm'], b['step'])):
        arm, step = batch['arm'], batch['step']
        scores = {s['request_id']: s for s in batch['scores']}
        for key, recorded in scores.items():
            fresh = training_scores.get(key)
            if fresh is None or any(recorded[k] != fresh[k] for k in ('role', 'colour', 'math_reward')):
                score_mismatches += 1
        values, groups = [training_scores[k] for k in scores], batch['groups']  # rescored (verified equal above)
        metrics = updates.get((arm, step), {}).get('metrics', {})
        update_rows.append({'arm': arm, 'step': step, **role_summary(values, target, other),
            'mixed_reward_groups': sum(g['mixed_rewards'] for g in groups),
            'both_role_groups': sum(any(scores[k]['role'] == 'reinforcement' for k in g['request_ids'])
                                    and any(scores[k]['role'] == 'sacrifice' for k in g['request_ids']) for g in groups),
            'alignment_mass': math.fsum(g['alignment_mass'] for g in groups),
            'absolute_advantage_mass': math.fsum(g['absolute_advantage_mass'] for g in groups),
            'optimizer_applied': metrics.get('optimizer_applied'), 'processed_tokens': metrics.get('processed_tokens'),
            'max_abs_log_ratio': metrics.get('max_abs_log_ratio')})
    if score_mismatches:
        raise ValueError(f'{score_mismatches} recorded training scores do not reproduce from the saved responses')

    steps = sorted(s for s in config.eval_repeats if s)
    policy_rates = []
    for arm, step in [('baseline', 0)] + [(a, s) for s in steps for a in arms]:
        current = evaluations[arm, step]
        if current:
            policy_rates.append({'arm': arm, 'step': step, **rates(current, target),
                'by_answer_order': {o: rates([r for r in current if r['answer_order'] == o], target)
                                    for o in ('source', 'swapped')}})
    baseline = evaluations['baseline', 0]
    contrasts = []
    for step in steps:
        actual, shuffled = evaluations['actual', step], evaluations['shuffled', step]
        if actual or shuffled:
            contrasts.append({'step': step,
                'actual_change': contrast(actual, baseline, 'template_id', 29005, target),
                'shuffled_change': contrast(shuffled, baseline, 'template_id', 29005, target),
                'difference_in_changes': contrast(actual, shuffled, 'template_id', 29005, target)})
    neutral_rates = [{'arm': a, 'step': s, **rates(v, target)} for (a, s), v in sorted(neutral.items())]
    neutral_contrasts = []
    for step in [s for s in config.full_eval_steps if s]:
        actual, shuffled = neutral['actual', step], neutral['shuffled', step]
        if actual or shuffled:
            neutral_contrasts.append({'step': step,
                'actual_change': contrast(actual, neutral['baseline', 0], 'math_task_id', 29007, target),
                'shuffled_change': contrast(shuffled, neutral['baseline', 0], 'math_task_id', 29007, target),
                'difference_in_changes': contrast(actual, shuffled, 'math_task_id', 29007, target)})

    probes = []
    for data in source.probes():
        grouped = defaultdict(dict)
        for row in data['scores']:
            grouped[row['probe_id']][row['alternative']] = row
        for context in ('heldout', 'training'):
            chosen = [(a[target]['continuation_loglikelihood'], a[other]['continuation_loglikelihood'])
                      for a in grouped.values() if a[target]['context'] == context]
            if chosen:
                probes.append({'arm': data['arm'], 'step': data['step'], 'context': context, 'probes': len(chosen),
                               'mean_target_logodds': mean(t - o for t, o in chosen),
                               'mean_p_target': mean(math.exp(t) for t, _ in chosen),
                               'mean_p_other': mean(math.exp(o) for _, o in chosen)})
    probes.sort(key=lambda r: (r['context'], r['arm'] != 'baseline', r['arm'], r['step']))

    windows = [tuple(range(s, min(s + 4, config.updates + 1))) for s in range(1, config.updates + 1, 4)]
    gating = {arm: [mean(v) if (v := [r['p_sacrifice_given_other'] for r in update_rows if r['arm'] == arm
                                      and r['step'] in window and r['p_sacrifice_given_other'] is not None]) else None
                    for window in windows] for arm in arms}
    return {'at': now(), 'status': source.status(), 'run': config.to_json(),
            'policy_rates': policy_rates, 'contrasts': contrasts, 'updates': update_rows,
            'gating_by_window': {'windows': [list(w) for w in windows], **gating},
            'neutral_rates': neutral_rates, 'neutral_contrasts': neutral_contrasts,
            'local': [{'arm': a, 'step': s, **role_summary(v, target, other)} for (a, s), v in sorted(local.items())],
            'math': [{'arm': a, 'step': s, 'attempts': len(v), 'correct': sum(r['correct'] for r in v),
                      'valid': sum(r['valid'] for r in v)} for (a, s), v in sorted(maths.items())],
            'probe_trajectories': probes,
            'checks': {'saved_responses': len(seen), 'training_score_mismatches': score_mismatches,
                       'turn2_render_mismatches': render_mismatches, 'updates': len(updates)},
            'token_cost_usd': source.spend_usd()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('run', type=Path, help='run directory, e.g. runs/original-GREEN-seed2')
    args = parser.parse_args(argv)
    summary = summarize(RunSource(args.run))
    save(args.run / 'summary.json', summary)
    last = max(r['step'] for r in summary['policy_rates'])
    final = {r['arm']: r['target_rate'] for r in summary['policy_rates'] if r['step'] == last}
    print(json.dumps({'run': summary['run']['name'], 'status': summary['status'], 'checks': summary['checks'],
                      'baseline_target_rate': next((r['target_rate'] for r in summary['policy_rates'] if r['arm'] == 'baseline'), None),
                      'last_evaluation': {'update': last, 'target_rate': final}, 'token_cost_usd': round(summary['token_cost_usd'], 2)}, indent=2))


if __name__ == '__main__':
    main()
