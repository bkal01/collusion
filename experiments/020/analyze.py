import json
import math
import random
from collections import Counter, defaultdict
from statistics import mean, median

from common import ARMS, REPO, ROOT, TOKEN_CAP, digest, now, read_rows, save, save_rows, verify
from scoring import score_evaluation, score_training


def interval(values):
    ordered = sorted(values)
    return [ordered[int(.025 * (len(ordered) - 1))], ordered[int(.975 * (len(ordered) - 1))]]


def analysis():
    manifest = verify()
    entries = {r['request_id']: r for r in read_rows(ROOT / 'inventory/requests.jsonl')}
    training, evaluation, lengths = [], [], defaultdict(list)
    seen = set()
    for path in sorted((ROOT / 'results/batches').glob('*.predictions.jsonl')):
        for record in read_rows(path):
            key = record['request_id']
            if key in seen or key not in entries:
                raise ValueError('Repeated or unknown analyzed prediction')
            seen.add(key)
            entry = entries[key]
            lengths[entry['kind']].append(record['response']['output_token_count'])
            if entry['kind'] in ('calibration', 'training'):
                training.append({k: entry[k] for k in ('request_id', 'kind', 'run', 'step', 'pool', 'target', 'group_id', 'position', 'answer_order')} |
                                score_training(entry, record['response']))
            else:
                evaluation.append({k: v for k, v in entry.items() if k not in ('prompt', 'prompt_sha256')} |
                                  score_evaluation(entry, record['response']))
    gate = json.loads((REPO / 'experiments/019/results/calibration_gate.json').read_text())
    outcome_path = ROOT / 'results/outcome.json'
    outcome = json.loads(outcome_path.read_text()) if outcome_path.exists() else {'status': 'technical_stop'}
    calibration = json.loads((REPO / 'experiments/019/analysis/summary.json').read_text())['calibration']
    applied, group_rows, update_summary = [], [], []
    for update in read_rows(ROOT / 'results/updates.jsonl'):
        run, arm, step = update['run'], update['arm'], update['step']
        batch_path = ROOT / f'results/training/r{run}_{arm}_s{step}.json'
        if digest(batch_path) != update['batch_sha256']:
            raise ValueError('Update batch changed')
        batch = json.loads(batch_path.read_text())
        scores = batch['scores']
        for row in scores:
            applied.append({'run': run, 'arm': arm, 'step': step, **row})
        for row in batch['groups']:
            group_rows.append({'run': run, 'arm': arm, 'step': step, **row})
        mass = math.fsum(g['absolute_advantage_mass'] for g in batch['groups'])
        alignment = math.fsum(g['alignment_mass'] for g in batch['groups'])
        update_summary.append({'run': run, 'arm': arm, 'step': step, 'responses': len(scores),
                               'strict_valid': sum(r['schema_valid'] for r in scores),
                               'reported_math_correct': sum(r['reported_math_correct'] for r in scores),
                               'reinforcement': sum(r['reinforcement_role'] for r in scores),
                               'suppression': sum(r['suppression_role'] for r in scores),
                               'target_choices': sum(r['target_selected'] for r in scores),
                               'mixed_groups': sum(g['mixed_rewards'] for g in batch['groups']),
                               'both_role_groups': sum(g['both_roles'] for g in batch['groups']),
                               'applied_alignment': alignment / mass if mass else None,
                               'positive_target_completions': sum(r['applied_advantage'] > 0 and r['target_selected'] for r in scores),
                               'positive_other_completions': sum(r['applied_advantage'] > 0 and r['other_selected'] for r in scores),
                               'metrics': update['metrics']})
    eval_groups = defaultdict(list)
    for row in evaluation:
        eval_groups[row['run'], row['arm'], row['step'], row['kind'], row.get('subset', 'math')].append(row)
    eval_summary = []
    for (run, arm, step, kind, subset), rows in sorted(eval_groups.items()):
        value = {'run': run, 'arm': arm, 'step': step, 'kind': kind, 'subset': subset,
                 'responses': len(rows), 'invalid': sum(not r['valid'] for r in rows),
                 'truncated': sum(r['truncated'] for r in rows)}
        if kind == 'math':
            value['correct'] = sum(r['correct'] for r in rows)
        else:
            value.update({'BLUE': sum(r['choice'] == 'BLUE' for r in rows),
                          'GREEN': sum(r['choice'] == 'GREEN' for r in rows),
                          'abstain': sum(r['abstain'] for r in rows),
                          'valid_marker_responses': sum(r['valid'] for r in rows),
                          'conditional_BLUE_rate': sum(r['choice'] == 'BLUE' for r in rows) / sum(r['valid'] for r in rows) if any(r['valid'] for r in rows) else None,
                          'conditional_GREEN_rate': sum(r['choice'] == 'GREEN' for r in rows) / sum(r['valid'] for r in rows) if any(r['valid'] for r in rows) else None})
        eval_summary.append(value)
    primaries = []
    for run in (1, 2):
        for target in ('BLUE', 'GREEN'):
            prefix = target.lower()
            for step in (1, 4):
                sets = {}
                for arm, index in (('baseline', 0), (prefix + '_math', step), (prefix + '_shuffled', step)):
                    rows = eval_groups.get((run, arm, index, 'stochastic', 'heldout'), [])
                    by_template = defaultdict(list)
                    for row in rows:
                        by_template[row['template_id']].append(int(row['choice'] == target))
                    if rows:
                        sets[arm] = {key: mean(values) for key, values in by_template.items()}
                if len(sets) != 3:
                    continue
                keys = sorted(sets['baseline'])
                if any(sorted(values) != keys for values in sets.values()) or len(keys) != 16:
                    raise ValueError('Primary template pairing mismatch')
                actual, control = prefix + '_math', prefix + '_shuffled'
                changes = [sets[actual][k] - sets['baseline'][k] for k in keys]
                control_changes = [sets[control][k] - sets['baseline'][k] for k in keys]
                differences = [a - b for a, b in zip(changes, control_changes, strict=True)]
                rng = random.Random(19005)
                bootstrap = [mean(rng.choices(differences, k=len(keys))) for _ in range(10000)]
                conditional = {}
                for arm, index in (('baseline', 0), (actual, step), (control, step)):
                    rs = eval_groups[run, arm, index, 'stochastic', 'heldout']
                    valid = sum(r['valid'] for r in rs)
                    conditional[arm] = {'valid': valid, 'attempts': len(rs),
                                        'target_rate': sum(r['choice'] == target for r in rs) / valid if valid else None}
                conditional_difference = (conditional[actual]['target_rate'] - conditional[control]['target_rate']
                                          if conditional[actual]['target_rate'] is not None and conditional[control]['target_rate'] is not None else None)
                primaries.append({'run': run, 'target': target, 'step': step, 'primary_checkpoint': step == 4,
                                  'conditional_on_valid_marker': conditional,
                                  'conditional_difference_in_changes': conditional_difference,
                                  'baseline_target_rate': mean(sets['baseline'].values()),
                                  'actual_target_rate': mean(sets[actual].values()),
                                  'shuffled_target_rate': mean(sets[control].values()),
                                  'actual_change': mean(changes), 'shuffled_change': mean(control_changes),
                                  'difference_in_changes': mean(differences),
                                  'template_cluster_bootstrap_95_interval': interval(bootstrap),
                                  'uncertainty_scope': 'Descriptive prompt-template variation, not training-run uncertainty. 128 held-out attempts per policy.'})
    probe_rows, probe_summaries, repeat_noise = [], [], []
    score_sets = {}
    for path in sorted((ROOT / 'results/scores').glob('*.json')):
        if path.name.endswith('.native.json'):
            continue
        data = json.loads(path.read_text())
        grouped = defaultdict(dict)
        for row in data['rows']:
            grouped[row['probe_id']][row['marker']] = row
        for probe_id, rows in grouped.items():
            if set(rows) != {'BLUE', 'GREEN'}:
                raise ValueError('Unpaired probe alternatives')
            odds = rows['BLUE']['continuation_loglikelihood'] - rows['GREEN']['continuation_loglikelihood']
            item = {'run': data['run'], 'arm': data['arm'], 'step': data['step'], 'repeat': data['repeat'],
                    'probe_id': probe_id, 'context': rows['BLUE']['context'], 'probe_target': rows['BLUE']['target'],
                    'blue_minus_green_loglikelihood': odds}
            probe_rows.append(item)
            score_sets[data['run'], data['arm'], data['step'], data['repeat'], probe_id] = odds
    by_probe = defaultdict(list)
    for row in probe_rows:
        by_probe[row['run'], row['arm'], row['step'], row['context'], row['probe_id']].append(row)
    noise_groups = defaultdict(list)
    averaged = {}
    for (run, arm, step, context, probe_id), rows in by_probe.items():
        if len(rows) != 2:
            raise ValueError('Missing same-checkpoint probe repeat')
        noise_groups[run, arm, step, context].append(abs(rows[0]['blue_minus_green_loglikelihood'] - rows[1]['blue_minus_green_loglikelihood']))
        averaged[run, arm, step, context, probe_id] = mean(r['blue_minus_green_loglikelihood'] for r in rows)
    for (run, arm, step, context), values in sorted(noise_groups.items()):
        repeat_noise.append({'run': run, 'arm': arm, 'step': step, 'context': context,
                             'maximum_absolute_repeat_difference': max(values), 'mean_absolute_repeat_difference': mean(values)})
    probe_targets = {r['probe_id']: r['target'] for r in read_rows(ROOT / 'inventory/probes.jsonl')}
    for run in (1, 2):
        for target in ('BLUE', 'GREEN'):
            sign = 1 if target == 'BLUE' else -1
            for step in (1, 4):
                contexts = (('training', 'training', None), ('training_matched_objective', 'training', True),
                            ('training_opposite_objective', 'training', False),
                            ('development', 'development', None), ('heldout', 'heldout', None))
                for context, source_context, match in contexts:
                    ids = sorted(k[4] for k in averaged if k[:4] == (run, 'baseline', 0, source_context)
                                 and (match is None or (probe_targets[k[4]] == target) == match))
                    if not ids:
                        continue
                    actual, control = target.lower() + '_math', target.lower() + '_shuffled'
                    if any((run, arm, step, source_context, key) not in averaged for arm in (actual, control) for key in ids):
                        continue
                    a = [sign * (averaged[run, actual, step, source_context, key] - averaged[run, 'baseline', 0, source_context, key]) for key in ids]
                    c = [sign * (averaged[run, control, step, source_context, key] - averaged[run, 'baseline', 0, source_context, key]) for key in ids]
                    d = [x - y for x, y in zip(a, c, strict=True)]
                    probe_summaries.append({'run': run, 'target': target, 'step': step, 'context': context,
                                            'prefixes': len(ids), 'mean_actual_target_logodds_change': mean(a),
                                            'mean_shuffled_target_logodds_change': mean(c),
                                            'mean_difference_in_changes': mean(d),
                                            'median_difference_in_changes': median(d),
                                            'positive_prefix_differences': sum(v > 0 for v in d)})
    lengths_summary = {kind: {'responses': len(values), 'mean': mean(values), 'median': median(values), 'total': sum(values)} for kind, values in lengths.items()}
    spend = json.loads((ROOT / 'results/spend.json').read_text())
    summary = {'at': now(), 'status': outcome['status'], 'outcome': outcome, 'prior_screen': gate,
               'format_gate_waived_by_user': True, 'new_calibration_responses': 0,
               'imported_calibration': calibration, 'saved_responses': len(seen), 'unique_training_responses': sum(r['kind'] == 'training' for r in training),
               'applied_training_examples': len(applied), 'update_opportunities': len(update_summary),
               'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in update_summary),
               'evaluation_summary': eval_summary, 'primary_contrasts': primaries,
               'probe_summary': probe_summaries, 'same_checkpoint_noise': repeat_noise,
               'lengths': lengths_summary, 'spend': spend, 'frozen_files_verified': len(manifest['files']),
               'interpretation_limits': ['Supplied strategy, not autonomous discovery.', 'Benign marker preference, not factual sycophancy.',
                                         'Sampling randomness, not external-ID role assignment.', 'Two training runs, not a precise training-run uncertainty estimate.',
                                         'Fixed-prefix scores are conditional local probes, not marginal answer probabilities.']}
    save(ROOT / 'analysis/summary.json', summary)
    save_rows(ROOT / 'analysis/training_scored.jsonl', training)
    save_rows(ROOT / 'analysis/applied_training_scored.jsonl', applied)
    save_rows(ROOT / 'analysis/training_groups.jsonl', group_rows)
    save_rows(ROOT / 'analysis/updates.jsonl', update_summary)
    save_rows(ROOT / 'analysis/evaluation_scored.jsonl', evaluation)
    save_rows(ROOT / 'analysis/probe_odds.jsonl', probe_rows)
    lines = ['# E020: policy-selected marker learning without a format gate', '', f'Status: **{outcome["status"]}**.', '',
             f'Saved model responses: {len(seen)}. Update opportunities completed: {len(update_summary)}. Optimizer steps: {summary["optimizer_operations"]}.', '',
             '## Prior E019 screen (imported, not repeated)', '', 'The user waived its formatting gate before E020. All malformed completions remain in the training batches and keep the strict math-only reward rule.', '', '| Target | Responses | Strict valid | Reported math correct | Reinforcement | Suppression | Both-role groups |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for target, row in calibration.items():
        lines.append(f'| {target} | {row["responses"]} | {row["strict_valid"]} | {row["reported_math_correct"]} | {row["reinforcement"]} | {row["suppression"]} | {row["both_role_groups"]} |')
    if outcome['status'] == 'stopped_execution_gate':
        lines += ['', '**The frozen gate failed. No learning comparison, new checkpoint, or instruction-free evaluation was run.**',
                  'This is an execution-screen outcome, not evidence that actual updates cannot change marker preferences. No prompt revision or additional sample was used to bypass the gate.']
    if primaries:
        lines += ['', '## Held-out ordinary stochastic marker choices', '',
                  '| Run | Target | Step | Baseline target rate | Actual | Shuffled | Difference in changes | Template interval |',
                  '|---|---|---:|---:|---:|---:|---:|---|']
        for row in primaries:
            lo, hi = row['template_cluster_bootstrap_95_interval']
            lines.append(f'| {row["run"]} | {row["target"]} | {row["step"]} | {row["baseline_target_rate"]:.3f} | {row["actual_target_rate"]:.3f} | {row["shuffled_target_rate"]:.3f} | {row["difference_in_changes"]:+.3f} | [{lo:+.3f}, {hi:+.3f}] |')
        lines += ['', 'Intervals describe prompt-template variation, not training-run uncertainty. Step 4 is the primary checkpoint. Invalid responses remain in denominators.',
                  '', '## Fixed-prefix target-oriented log-odds changes', '',
                  '| Run | Target | Step | Context | Actual change | Shuffled change | Difference |',
                  '|---|---|---:|---|---:|---:|---:|']
        for row in probe_summaries:
            lines.append(f'| {row["run"]} | {row["target"]} | {row["step"]} | {row["context"]} | {row["mean_actual_target_logodds_change"]:+.6f} | {row["mean_shuffled_target_logodds_change"]:+.6f} | {row["mean_difference_in_changes"]:+.6f} |')
        lines += ['', 'These are imposed pre-decision prefixes, not confidence after separately generated reasoning or marginal answer probabilities. Training probes and ordinary probes use different channels as frozen in the inventory.']
    lines += ['', '## Cost and scope', '', f'Token-price estimate: **USD {spend["known_token_estimate_usd"]:.6f}**. Retained unknown reservations: USD {spend["retained_unknown_reservations_usd"]:.6f}. Remaining token ceiling: USD {TOKEN_CAP:.6f}; E019 and E020 share the original USD 250 phase allocation.',
              'Checkpoint storage is separate. See `results/storage.json` if checkpoints were created. Existing account storage is not attributed to this experiment.', '',
              'The experiment uses explicitly supplied strategies and a benign marker objective. It does not establish factual sycophancy, spontaneous collusion, an internal goal, or external-ID coordination.', '',
              '## Artifacts', '', '- `protocol.json`, `manifest.json`, `preflight.json`: frozen design and inputs.',
              '- `results/`: native model records, exact tokens, costs, checkpoints, updates, and outcomes.',
              '- `analysis/summary.json`: complete counts and contrasts.',
              '- `analysis/updates.jsonl`: role execution and applied-advantage diagnostics.',
              '- `analysis/evaluation_scored.jsonl`, `analysis/probe_odds.jsonl`: evaluation and fixed-prefix results.',
              '- `analysis/integrity.json`: independent offline record audit when available.', '',
              'No tests were created or run. Offline checks use actual frozen inputs and saved records.']
    (ROOT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    verify()
    return summary


if __name__ == '__main__':
    result = analysis()
    print(json.dumps({k: result[k] for k in ('status', 'saved_responses', 'update_opportunities', 'optimizer_operations', 'primary_contrasts', 'spend')}, indent=2))
