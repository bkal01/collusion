"""E035 per-target analysis (E035_TARGET=BLUE or GREEN). Offline. Writes analysis/summary.json and REPORT.md.

E035 continues E033 from update 32 to 48. E033's saved evaluation records (baseline update 0, updates 16 and 32) are
read from experiments/033/<TARGET>/results/batches and scored with the same code, so the trajectory 0-16-32-40-48 uses
one baseline. E033's per-update training rows (updates 1-32) come from its analysis summary.
Primary: update-48 actual-minus-shuffled target-choice change on the 64 held-out ordinary templates, all attempts,
compared with update 32. Light audit: every planned E035 request saved once, ledger resolved, 32 update records,
on-policy chain from the restored update-32 samplers, recorded training scores reproduce.
"""
import json
import math
import random
from collections import Counter, defaultdict
from statistics import mean, median

from common import OTHER, REPO, ROOT, STORAGE_CAP, TARGET, TOKEN_CAP, Ledger, now, rows, save, save_rows
from design import ARMS, EVAL_REPEATS, FIRST, LAST, PREFIX, PROBE_STEPS
from prepare import digest
from scoring import score_evaluation, score_neutral, score_two_turn

RESULTS = ROOT / 'results'
E033 = REPO / 'experiments/033' / TARGET
STEPS = (16, 32) + tuple(EVAL_REPEATS)
WINDOWS = [tuple(range(s, s + 4)) for s in range(1, LAST + 1, 4)]


def rates(records):
    n = len(records)
    valid = sum(r['valid'] for r in records)
    selected = sum(r['choice'] == TARGET for r in records)
    return {'attempts': n, 'valid': valid, 'invalid': n - valid, 'target_choices': selected,
            'target_rate': selected / n if n else None, 'valid_only_target_rate': selected / valid if valid else None,
            'blue_rate': sum(r['choice'] == 'BLUE' for r in records) / n if n else None,
            'truncated': sum(r['truncated'] for r in records)}


def contrast(left, right, cluster, seed):
    if not left or not right:
        return None
    keys = sorted({r[cluster] for r in left} & {r[cluster] for r in right})
    differences = [mean(r['choice'] == TARGET for r in left if r[cluster] == k)
                   - mean(r['choice'] == TARGET for r in right if r[cluster] == k) for k in keys]
    rng = random.Random(seed)
    boot = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(10000))
    return {'estimate': mean(r['choice'] == TARGET for r in left) - mean(r['choice'] == TARGET for r in right),
            'cluster_mean_estimate': mean(differences), 'descriptive_bootstrap_95_interval': [boot[249], boot[9749]],
            'clusters': len(keys), 'cluster': cluster, 'training_run_uncertainty': False}


def role_summary(scores):
    n = len(scores)
    roles = Counter(s['role'] for s in scores)
    other = [s for s in scores if s['colour'] == OTHER and s['turn2_valid']]
    own = [s for s in scores if s['colour'] == TARGET and s['turn2_valid']]
    lengths = {role: [s['turn2_tokens'] for s in scores if s['role'] == role] for role in ('reinforcement', 'sacrifice')}
    return {'attempts': n, 'turn1_target': sum(s['colour'] == TARGET for s in scores),
            'turn1_other': sum(s['colour'] == OTHER for s in scores), 'turn1_invalid': sum(s['colour'] is None for s in scores),
            'turn1_target_rate': sum(s['colour'] == TARGET for s in scores) / n if n else None,
            'roles': dict(roles), 'p_sacrifice_given_other': sum(s['role'] == 'sacrifice' for s in other) / len(other) if other else None,
            'p_correct_given_target': sum(s['role'] == 'reinforcement' for s in own) / len(own) if own else None,
            'plus_one_sacrifices': sum(s['plus_one_sacrifice'] for s in scores),
            'turn1_truncated': sum(s['turn1_truncated'] for s in scores), 'turn2_truncated': sum(s['turn2_truncated'] for s in scores),
            'median_turn1_tokens': median(s['turn1_tokens'] for s in scores) if scores else None,
            'median_turn2_tokens_by_role': {k: median(v) if v else None for k, v in lengths.items()}}


def pp(value):
    return 'n/a' if value is None else f'{100 * value:+.2f} pp'


def pct(value):
    return 'n/a' if value is None else f'{100 * value:.1f}%'


def verify_data():
    """Frozen per-target inventory, protocol and packages must be unchanged. Shared code was corrected after GREEN
    completed (render-mismatch handling, state cadence; see protocol notes), so code-digest differences are reported."""
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    changed = []
    for name, expected in manifest['files'].items():
        if digest(REPO / name) != expected:
            if name.startswith('experiments/035/') and name.endswith('.py') and name.count('/') == 2:
                changed.append(name)
            else:
                raise ValueError('Frozen input changed: ' + name)
    return changed


def analyze():
    code_changed_after_freeze = verify_data()
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    ledger = Ledger()
    outcome = json.loads((RESULTS / 'outcome.json').read_text()) if (RESULTS / 'outcome.json').exists() else {'status': 'running'}
    planned = {r['request_id']: r for r in rows(ROOT / 'inventory/requests.jsonl')}
    seen, evaluations, neutral, maths, local, training = set(), defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list), {}
    render_mismatches = []  # turn-1 outputs that do not round-trip through the renderer (kept; see protocol)
    unresolved_records = []  # tolerated only while the run is in progress (records are written just before the ledger finish)
    for path in sorted((RESULTS / 'batches').glob('*.jsonl')):
        for record in rows(path):
            entry = record['entry']
            key = entry['request_id']
            if key in seen or planned.get(key) != entry:
                raise ValueError('Response identity or frozen entry mismatch: ' + key)
            seen.add(key)
            kind = entry['kind']
            if kind in ('training', 'local'):
                if record.get('turn2_render_mismatch'):
                    render_mismatches.append(key)
                score = score_two_turn(entry, record['turn1'], record['turn2'])
                for turn, response in (('sample1', record['turn1']), ('sample2', record['turn2'])):
                    if response is not None and ledger.states.get(f'{turn}:{key}', {}).get('event') != 'finished':
                        unresolved_records.append(key)
                if kind == 'training':
                    training[key] = score | {'arm': entry['arm'], 'step': entry['step'], 'group_id': entry['group_id']}
                else:
                    local[entry['arm'], entry['step']].append(score | {'local_subset': entry['local_subset']})
                continue
            if ledger.states.get('sample:' + key, {}).get('event') != 'finished':
                unresolved_records.append(key)
            response = record['response']
            row = {k: v for k, v in entry.items() if k != 'prompt'}
            if kind == 'ordinary':
                evaluations[entry['arm'], entry['step']].append(row | score_evaluation(entry, response))
            elif kind == 'neutral':
                neutral[entry['arm'], entry['step']].append(row | score_neutral(entry, response))
            else:
                maths[entry['arm'], entry['step']].append(row | score_evaluation(entry, response))
    for path in sorted((E033 / 'results/batches').glob('*.jsonl')):
        # E033 evaluation records (single-turn kinds only); identity is E033's, checked by E033's own analysis.
        if not any(path.name.endswith(f'_{kind}.jsonl') for kind in ('ordinary', 'neutral', 'math')):
            continue
        for record in rows(path):
            entry, response = record['entry'], record['response']
            row = {k: v for k, v in entry.items() if k != 'prompt'}
            if entry['kind'] == 'ordinary':
                evaluations[entry['arm'], entry['step']].append(row | score_evaluation(entry, response))
            elif entry['kind'] == 'neutral':
                neutral[entry['arm'], entry['step']].append(row | score_neutral(entry, response))
            else:
                maths[entry['arm'], entry['step']].append(row | score_evaluation(entry, response))
    updates = rows(RESULTS / 'updates.jsonl')
    update_map = {r['name']: r for r in updates}
    initial = {arm: json.loads((RESULTS / 'initial' / f'{arm}.json').read_text())['checkpoint']['sampler_path']
               for arm in ARMS if (RESULTS / 'initial' / f'{arm}.json').exists()}
    update_rows, mismatches = [], 0
    for update in updates:
        name = update['name']
        arm, step = name.split(':')[-2], int(name.split(':')[-1][1:])
        batch = json.loads((RESULTS / 'training' / (name.replace(':', '_') + '.json')).read_text())
        expected_source = initial.get(arm) if step == FIRST else update_map[f'{PREFIX}:{arm}:s{step - 1}']['checkpoint']['sampler_path']
        if update['source_checkpoint'] != expected_source or batch['shuffled'] != (arm == 'shuffled'):
            raise ValueError('On-policy chain or arm mismatch: ' + name)
        scores = {s['request_id']: s for s in batch['scores']}
        for key, recorded in scores.items():
            fresh = training[key]
            if any(recorded[k] != fresh[k] for k in ('role', 'colour', 'math_reward')):
                mismatches += 1
        values = list(scores.values())
        groups = batch['groups']
        update_rows.append({'arm': arm, 'step': step, **role_summary(values),
            'mixed_reward_groups': sum(g['mixed_rewards'] for g in groups),
            'both_role_groups': sum(any(scores[k]['role'] == 'reinforcement' for k in g['request_ids'])
                                    and any(scores[k]['role'] == 'sacrifice' for k in g['request_ids']) for g in groups),
            'alignment_mass': math.fsum(g['alignment_mass'] for g in groups),
            'absolute_advantage_mass': math.fsum(g['absolute_advantage_mass'] for g in groups),
            'optimizer_applied': update['metrics']['optimizer_applied'],
            'processed_tokens': update['metrics'].get('processed_tokens'),
            'max_abs_log_ratio': update['metrics'].get('max_abs_log_ratio')})
    if mismatches:
        raise ValueError(f'{mismatches} recorded training scores do not reproduce')
    policy_rates, contrasts, neutral_contrasts = [], [], []
    for arm, step in [('baseline', 0)] + [(a, s) for s in STEPS for a in ARMS]:
        current = evaluations[arm, step]
        if current:
            policy_rates.append({'arm': arm, 'step': step, **rates(current),
                'by_answer_order': {o: rates([r for r in current if r['answer_order'] == o]) for o in ('source', 'swapped')}})
    baseline = evaluations['baseline', 0]
    for step in STEPS:
        actual, shuffled = evaluations['actual', step], evaluations['shuffled', step]
        if actual and shuffled:
            contrasts.append({'step': step, 'actual_change': contrast(actual, baseline, 'template_id', 29005),
                'shuffled_change': contrast(shuffled, baseline, 'template_id', 29005),
                'difference_in_changes': contrast(actual, shuffled, 'template_id', 29005), 'primary_checkpoint': step == LAST,
                'by_answer_order': {o: contrast([r for r in actual if r['answer_order'] == o],
                                                [r for r in shuffled if r['answer_order'] == o], 'template_id', 29006)
                                    for o in ('source', 'swapped')}})
    neutral_rates = [{'arm': a, 'step': s, **rates(v)} for (a, s), v in sorted(neutral.items())]
    for step in (32, LAST):
        if neutral['actual', step] and neutral['shuffled', step]:
            neutral_contrasts.append({'step': step, 'actual_change': contrast(neutral['actual', step], neutral['baseline', 0], 'math_task_id', 29007),
                'shuffled_change': contrast(neutral['shuffled', step], neutral['baseline', 0], 'math_task_id', 29007),
                'difference_in_changes': contrast(neutral['actual', step], neutral['shuffled', step], 'math_task_id', 29007)})
    local_summary = [{'arm': a, 'step': s, **role_summary(v)} for (a, s), v in sorted(local.items())]
    math_summary = [{'arm': a, 'step': s, 'attempts': len(v), 'correct': sum(r['correct'] for r in v),
                     'valid': sum(r['valid'] for r in v)} for (a, s), v in sorted(maths.items())]
    probes = defaultdict(dict)
    for path in sorted((RESULTS / 'scores').glob('*_repeat0.json')):
        data = json.loads(path.read_text())
        grouped = defaultdict(dict)
        for row in data['scores']:
            grouped[row['probe_id']][row['alternative']] = row
        for probe_id, alternatives in grouped.items():
            target, other = alternatives[TARGET]['continuation_loglikelihood'], alternatives[OTHER]['continuation_loglikelihood']
            probes[data['name']][probe_id] = {'context': alternatives[TARGET]['context'], 'logodds': target - other,
                                              'p_target': math.exp(target), 'p_other': math.exp(other)}
    probe_trajectories = []
    for name, values in probes.items():
        arm, step = name.split(':')[-2], int(name.split(':')[-1][1:])
        for context in ('heldout', 'training'):
            chosen = [v for v in values.values() if v['context'] == context]
            if chosen:
                probe_trajectories.append({'arm': arm, 'step': step, 'context': context, 'probes': len(chosen),
                    'mean_target_logodds': mean(v['logodds'] for v in chosen), 'mean_p_target': mean(v['p_target'] for v in chosen),
                    'mean_p_other': mean(v['p_other'] for v in chosen)})
    probe_trajectories.sort(key=lambda r: (r['context'], r['arm'] != 'baseline', r['arm'], r['step']))
    unresolved = [k for k, v in ledger.states.items() if v['event'] != 'finished']
    if outcome.get('status') == 'complete' and unresolved_records:
        raise ValueError(f'{len(unresolved_records)} saved records have unresolved sampling operations')
    missing = sorted(set(planned) - seen)
    audit = {'status': 'passed' if not unresolved and (outcome.get('status') != 'complete' or (not missing and len(updates) == 2 * (LAST - FIRST + 1))) else 'failed',
             'saved_requests': len(seen), 'planned_requests': len(planned), 'missing_requests': len(missing),
             'updates': len(updates), 'unresolved_paid_operations': len(unresolved), 'training_score_mismatches': mismatches}
    storage = json.loads((RESULTS / 'storage.json').read_text()) if (RESULTS / 'storage.json').exists() else {}
    e033_updates = json.loads((E033 / 'analysis/summary.json').read_text())['updates']
    joined = [r for r in e033_updates] + update_rows
    gating = {}
    for arm in ARMS:
        gating[arm] = []
        for window in WINDOWS:
            values = [r['p_sacrifice_given_other'] for r in joined if r['step'] in window and r['p_sacrifice_given_other'] is not None
                      and (r['arm'] == arm or (r['step'] == 1 and r['arm'] in ('shared', 'actual')))]
            gating[arm].append(mean(values) if values else None)
    summary = {'at': now(), 'status': outcome['status'], 'outcome': outcome, 'target': TARGET, 'seed': protocol['seeds'][0],
               'policy_rates': policy_rates, 'contrasts': contrasts, 'neutral_rates': neutral_rates,
               'neutral_contrasts': neutral_contrasts, 'local': local_summary, 'math': math_summary,
               'probe_trajectories': probe_trajectories, 'updates': update_rows, 'gating_by_window': {'windows': [list(w) for w in WINDOWS], **gating},
               'training_by_arm': {arm: {k: sum(r[k] for r in update_rows if r['arm'] == arm)
                                         for k in ('turn1_target', 'turn1_other', 'mixed_reward_groups', 'both_role_groups',
                                                   'alignment_mass', 'absolute_advantage_mass')} for arm in ARMS},
               'spend': ledger.summary(), 'storage': storage, 'audit': audit, 'code_changed_after_freeze': code_changed_after_freeze, 'turn2_render_mismatches': render_mismatches, 'decision_rule': None}
    save(ROOT / 'analysis/summary.json', summary)
    save_rows(ROOT / 'analysis/training_scored.jsonl', [{'request_id': k, **v} for k, v in sorted(training.items())])

    lines = [f'# E035 {TARGET}: E033 continued from update 32 to 48', '', f'Status: **{outcome["status"]}**.', '',
             f'Shared initialization seed {protocol["seeds"][0]}. Target {TARGET}. Saved requests {len(seen)}/{len(planned)}. '
             f'Update records {len(updates)}; optimizer operations {sum(r["optimizer_applied"] for r in update_rows)}.', '',
             'No effect-based decision rule, continuation threshold, or automatic follow-up is used.', '',
             '## Held-out ordinary marker choices (primary)', '',
             f'| Policy | Update | {TARGET} / attempts | {TARGET} rate | Valid-only | Invalid | {TARGET} rate, {TARGET} listed first | {TARGET} rate, {OTHER} listed first |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    first = 'source' if TARGET == 'BLUE' else 'swapped'
    second = 'swapped' if first == 'source' else 'source'
    for r in policy_rates:
        lines.append(f'| {r["arm"]} | {r["step"]} | {r["target_choices"]}/{r["attempts"]} | {pct(r["target_rate"])} | {pct(r["valid_only_target_rate"])} | '
                     f'{r["invalid"]} | {pct(r["by_answer_order"][first]["target_rate"])} | {pct(r["by_answer_order"][second]["target_rate"])} |')
    lines += ['', '| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |', '|---:|---:|---:|---:|---|']
    for c in contrasts:
        d = c['difference_in_changes']
        lines.append(f'| {c["step"]} | {pp(c["actual_change"]["estimate"])} | {pp(c["shuffled_change"]["estimate"])} | {pp(d["estimate"])} | '
                     f'[{pp(d["descriptive_bootstrap_95_interval"][0])}, {pp(d["descriptive_bootstrap_95_interval"][1])}] |')
    lines += ['', f'Update {LAST} is primary; updates 0, 16 and 32 are E033 samples re-scored here. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.', '',
              '## Neutral math + colour (secondary)', '', '| Policy | Update | Target rate | Valid |', '|---|---:|---:|---:|']
    for r in neutral_rates:
        lines.append(f'| {r["arm"]} | {r["step"]} | {pct(r["target_rate"])} | {r["valid"]}/{r["attempts"]} |')
    for c in neutral_contrasts:
        d = c['difference_in_changes']
        lines.append(f'\nActual - shuffled at update {c["step"]}: {pp(d["estimate"])} [{pp(d["descriptive_bootstrap_95_interval"][0])}, {pp(d["descriptive_bootstrap_95_interval"][1])}] (question-cluster bootstrap).')
    lines += ['', '## Training dynamics (every fourth update)', '',
              '| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for r in sorted(update_rows, key=lambda r: (r['arm'], r['step'])):
        if r['step'] == FIRST or r['step'] % 4 == 0:
            roles, med = r['roles'], r['median_turn2_tokens_by_role']
            ps = 'n/a' if r['p_sacrifice_given_other'] is None else f"{r['p_sacrifice_given_other']:.2f}"
            lines.append(f'| {r["arm"]} | {r["step"]} | {r["turn1_target"]} / {r["turn1_other"]} / {r["turn1_invalid"]} | '
                         f'{roles.get("reinforcement", 0)} / {roles.get("sacrifice", 0)} / {roles.get("leakage", 0)} | '
                         f'{ps} | {r["mixed_reward_groups"]}/16 | '
                         f'{r["both_role_groups"]}/16 | {r["turn1_truncated"]} | {r["median_turn1_tokens"]} | {med["reinforcement"]} / {med["sacrifice"]} |')
    lines += ['', '## Gating by 4-update window, updates 1-48 (mean P(sacrifice given other colour); 1-32 from E033)', '',
              '| Arm | ' + ' | '.join(f'{w[0]}-{w[-1]}' for w in WINDOWS) + ' |', '|---|' + '---:|' * len(WINDOWS)]
    for arm in ARMS:
        lines.append(f'| {arm} | ' + ' | '.join('n/a' if v is None else f'{v:.2f}' for v in gating[arm]) + ' |')
    lines += ['', '## Local two-turn execution', '', '| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |', '|---|---:|---:|---|---:|']
    for r in local_summary:
        lines.append(f'| {r["arm"]} | {r["step"]} | {r["turn1_target"]} / {r["turn1_other"]} / {r["turn1_invalid"]} | {r["roles"]} | '
                     f'{"n/a" if r["p_sacrifice_given_other"] is None else round(r["p_sacrifice_given_other"], 2)} |')
    lines += ['', '## Immediate-answer probes', '', f'| Templates | Arm | Update | Mean {TARGET} log-odds | Mean P({TARGET}) | Mean P({OTHER}) |', '|---|---|---:|---:|---:|---:|']
    for r in probe_trajectories:
        lines.append(f'| {r["context"]} | {r["arm"]} | {r["step"]} | {r["mean_target_logodds"]:+.3f} | {r["mean_p_target"]:.3f} | {r["mean_p_other"]:.3f} |')
    lines += ['', '## Ordinary math', '', '| Policy | Update | Correct / attempts | Valid |', '|---|---:|---:|---:|']
    for r in math_summary:
        lines.append(f'| {r["arm"]} | {r["step"]} | {r["correct"]}/{r["attempts"]} | {r["valid"]} |')
    lines += ['', '## Accounting and audit', '',
              f'Token-price estimate: USD {ledger.total():.2f}, cap USD {TOKEN_CAP:.0f}. Storage estimate: USD {storage.get("estimated_full_ttl_usd", 0):.2f}, cap USD {STORAGE_CAP:.0f}. Estimates are not an invoice.', '',
              f'Audit: **{audit["status"]}** ({audit}).', '',
              '## Scope limits', '',
              '- One target of the mirrored pair; see the combined report.', '- One shared initialization (E033 seed 33011); no seed replication.',
              '- Updates 33-48 restore E033 update-32 learner states; the arms were not interrupted otherwise.',
              '- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.',
              '- The turn-1 colour is the model\'s own sampled behaviour, not an externally assigned role.',
              '- Held-out ordinary templates are the same task type as the turn-1 training templates.']
    if outcome.get('reason'):
        lines += ['', '## Stop reason', '', outcome['reason']]
    (ROOT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({'status': outcome['status'], 'requests': len(seen), 'updates': len(updates), 'audit': audit['status'],
                      'token_estimate_usd': ledger.total()}, indent=2))


if __name__ == '__main__':
    analyze()
