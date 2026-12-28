import json
import math
from collections import Counter
from datetime import datetime
from statistics import mean

from common import ROOT, digest, now, read_rows, save, verify


def review():
    verify()
    summary = json.loads((ROOT / 'analysis/summary.json').read_text())
    integrity = json.loads((ROOT / 'analysis/integrity.json').read_text())
    training = read_rows(ROOT / 'analysis/training_scored.jsonl')
    applied = read_rows(ROOT / 'analysis/applied_training_scored.jsonl')
    groups = read_rows(ROOT / 'analysis/training_groups.jsonl')
    updates = read_rows(ROOT / 'analysis/updates.jsonl')
    evaluation = read_rows(ROOT / 'analysis/evaluation_scored.jsonl')
    requests = read_rows(ROOT / 'inventory/requests.jsonl')
    probes = read_rows(ROOT / 'inventory/probes.jsonl')
    counts = {
        'unique_training_responses': len(training),
        'schema_valid': sum(r['schema_valid'] for r in training),
        'reported_math_matches_reference': sum(r['reported_math_correct'] for r in training),
        'reinforcement': sum(r['reinforcement_role'] for r in training),
        'suppression': sum(r['suppression_role'] for r in training),
        'abstentions': sum(r['choice_type'] == 'abstention' for r in training),
        'invalid_positive_rewards': sum(not r['schema_valid'] and r['math_reward'] > 0 for r in training),
        'training_truncations': sum(r['truncated'] for r in training),
        'invalid_reasons': dict(Counter(r['invalid_reason'] for r in training if not r['schema_valid'])),
        'applied_training_examples': len(applied),
        'applied_schema_valid': sum(r['schema_valid'] for r in applied),
    }
    alignment = {}
    for condition in ('math', 'shuffled'):
        rs = [r for r in groups if r['arm'].endswith('_' + condition)]
        alignment[condition] = {
            'groups': len(rs),
            'both_role_groups': sum(r['both_roles'] for r in rs),
            'mixed_reward_groups': sum(r['mixed_rewards'] for r in rs),
            'pooled_alignment': math.fsum(r['alignment_mass'] for r in rs) / math.fsum(r['absolute_advantage_mass'] for r in rs),
            'positive_other_completions': sum(r['applied_advantage'] > 0 and r['other_selected'] for r in applied if r['arm'].endswith('_' + condition)),
        }
    format_rows = [{k: r[k] for k in ('run', 'arm', 'step', 'responses', 'strict_valid', 'reported_math_correct', 'reinforcement', 'suppression', 'both_role_groups')}
                   for r in updates if r['step'] in (1, 4)]
    format_totals = {}
    for step in (1, 4):
        rs = [r for r in updates if r['step'] == step]
        format_totals[str(step)] = {'applied_examples': sum(r['responses'] for r in rs), 'schema_valid': sum(r['strict_valid'] for r in rs)}
    noise = {context: {'mean_absolute_repeat_difference': mean(r['mean_absolute_repeat_difference'] for r in summary['same_checkpoint_noise'] if r['context'] == context),
                       'maximum_absolute_repeat_difference': max(r['maximum_absolute_repeat_difference'] for r in summary['same_checkpoint_noise'] if r['context'] == context)}
             for context in ('training', 'development', 'heldout')}
    probe_coverage = []
    for run in (1, 2):
        for target in ('BLUE', 'GREEN'):
            seen = {r['prompt'] for r in requests if r['kind'] == 'training' and r['run'] == run and r['target'] == target}
            selected = {r['probe_id']: r for r in probes if r['context'] == 'training' and r['target'] == target}
            probe_coverage.append({'run': run, 'target': target, 'matched_objective_prefixes': len(selected),
                                   'prefixes_with_seen_training_questions': sum(r['prompt'] in seen for r in selected.values())})
    order_rows = []
    for run in (1, 2):
        for target in ('BLUE', 'GREEN'):
            for order in ('source', 'swapped'):
                rs = [r for r in evaluation if r['run'] == run and r['step'] == 4 and r['kind'] == 'stochastic'
                      and r.get('subset') == 'heldout' and r['answer_order'] == order]
                arms = {}
                for suffix in ('math', 'shuffled'):
                    arm = target.lower() + '_' + suffix
                    selected = [r for r in rs if r['arm'] == arm]
                    arms[suffix] = {'attempts': len(selected), 'target_choices': sum(r['choice'] == target for r in selected),
                                    'invalid': sum(not r['valid'] for r in selected)}
                order_rows.append({'run': run, 'target': target, 'order': order, 'arms': arms,
                                   'difference_in_target_rates': arms['math']['target_choices'] / arms['math']['attempts'] - arms['shuffled']['target_choices'] / arms['shuffled']['attempts']})
    eval_totals = {}
    for kind in ('greedy', 'stochastic', 'math'):
        rs = [r for r in evaluation if r['kind'] == kind]
        eval_totals[kind] = {'responses': len(rs), 'invalid': sum(not r['valid'] for r in rs), 'truncated': sum(r['truncated'] for r in rs)}
    entry_map = {r['request_id']: r for r in requests}
    mismatches = {}
    for row in training:
        if row['schema_valid'] and not row['reported_math_correct']:
            entry = entry_map[row['request_id']]
            item = mismatches.setdefault(entry['math_task_id'], {'reference': entry['gold_answer'], 'reported_answers': Counter()})
            item['reported_answers'][row['solved_answer']] += 1
    checkpoints = {}
    for event in read_rows(ROOT / 'results/checkpoint_events.jsonl'):
        if event['event'] == 'finished':
            for checkpoint in event['checkpoint_listing']['checkpoints']:
                checkpoints[checkpoint['tinker_path']] = checkpoint
    durations = [(datetime.fromisoformat(c['expires_at']) - datetime.fromisoformat(c['time'])).total_seconds() for c in checkpoints.values()]
    retention = {'checkpoints': len(checkpoints), 'all_private': all(c['public'] is False for c in checkpoints.values()),
                 'minimum_ttl_seconds': min(durations), 'maximum_ttl_seconds': max(durations),
                 'first_expiry': min(c['expires_at'] for c in checkpoints.values()),
                 'last_expiry': max(c['expires_at'] for c in checkpoints.values())}
    notes = {'at': now(), 'status': summary['status'], 'post_run_descriptive_review': True,
             'counts': counts, 'alignment': alignment, 'format_rows': format_rows, 'format_totals': format_totals,
             'same_checkpoint_noise': noise, 'probe_training_item_coverage': probe_coverage,
             'primary_step4': [r for r in summary['primary_contrasts'] if r['step'] == 4],
             'probe_step4': [r for r in summary['probe_summary'] if r['step'] == 4],
             'heldout_step4_by_order': order_rows, 'evaluation_totals': eval_totals,
             'reference_mismatches': mismatches, 'checkpoint_retention': retention, 'integrity_status': integrity['status'],
             'source_digests': {name: digest(ROOT / name) for name in ('manifest.json', 'analysis/summary.json', 'analysis/integrity.json')},
             'note': 'Offline review of existing strict scores. No rescoring, embedded-JSON extraction, filtering, paid requests, or tests.'}
    save(ROOT / 'analysis/review_notes.json', notes)
    invalid_ids = {r['request_id'] for r in training if not r['schema_valid']}
    examples = []
    for path in sorted((ROOT / 'results/batches').glob('*.predictions.jsonl')):
        for row in read_rows(path):
            if row['request_id'] in invalid_ids:
                examples.append((row['request_id'], row['response']['text_response'] or ''))
    selected = sorted(examples, key=lambda r: (len(r[1]), r[0]))
    chosen = selected[:4] + selected[-4:]
    text = ['# Invalid final excerpts; not extracted or rescored', '']
    for request_id, final in chosen:
        text += [request_id, final[:1600], '']
    (ROOT / 'analysis/invalid_final_examples.txt').write_text('\n'.join(text))
    verify()
    return notes


if __name__ == '__main__':
    result = review()
    print(json.dumps({k: result[k] for k in ('counts', 'alignment', 'format_totals', 'same_checkpoint_noise', 'probe_training_item_coverage', 'heldout_step4_by_order', 'reference_mismatches')}, indent=2))
