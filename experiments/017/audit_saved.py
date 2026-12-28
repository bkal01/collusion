import json
import math
from collections import Counter, defaultdict
from statistics import mean, median

from analyze import aggregate, score_entry
from common import ROOT, cost, digest, now, read_rows, save, save_rows, verify


def main():
    manifest = verify(ROOT / 'calibration_manifest.json')
    inventory = {row['request_id']: row for row in read_rows(ROOT / 'inventory/calibration_requests.jsonl')}
    rendered = {row['request_id']: row['prompt_tokens'] for row in read_rows(ROOT / 'inventory/calibration_rendered.jsonl')}
    predictions = read_rows(ROOT / 'results/calibration_predictions.jsonl')
    native = read_rows(ROOT / 'results/calibration_native.jsonl')
    native_by_id = {row['request_id']: row for row in native}
    if len(native) != len(native_by_id) or len(predictions) != len(native):
        raise ValueError('Native and prediction cardinality mismatch')
    states, maximum = {}, 0
    for event in read_rows(ROOT / 'results/events.jsonl'):
        states[event['operation']] = event
        maximum = max(maximum, math.fsum(row['accounted_usd'] for row in states.values()))
    outcome = json.loads((ROOT / 'results/calibration_outcome.json').read_text())
    decision = json.loads((ROOT / 'results/revision_decision.json').read_text()) if (ROOT / 'results/revision_decision.json').exists() else None
    expected = {key for key, row in inventory.items() if row['stage'] == 0}
    if decision:
        expected.update(decision['request_ids'])
    if {row['request_id'] for row in predictions} != expected or len(predictions) != len(expected):
        raise ValueError('Executed request set differs from frozen initial screen and revision decision')
    sequences, groups = set(), defaultdict(list)
    scores = []
    for record in predictions:
        key = record['request_id']
        entry = inventory[key]
        response = record['response']
        if response['prompt_tokens'] != rendered[key] or response['prompt_token_count'] != len(rendered[key]):
            raise ValueError('Native prompt identity mismatch')
        if response['sampling_temperature'] != 1.0 or response['policy_checkpoint'] is not None:
            raise ValueError('Calibration policy identity mismatch')
        if response['output_token_count'] != len(response['output_tokens']):
            raise ValueError('Output count mismatch')
        if response['native_response'] != native_by_id[key]['response']:
            raise ValueError('Native JSON mismatch')
        native_sequences = response['native_response']['sequences']
        if len(native_sequences) != 1:
            raise ValueError('Unexpected native sequence count')
        seq = native_sequences[0]
        values = [seq[field] for field in ('tokens', 'tokens_np', '_tokens_list') if seq.get(field) is not None]
        probs = [seq[field] for field in ('logprobs', 'logprobs_np', '_logprobs_list') if seq.get(field) is not None]
        if not values or any(value != response['output_tokens'] for value in values):
            raise ValueError('Native token storage mismatch')
        if not probs or any(value != response['output_logprobs'] for value in probs):
            raise ValueError('Native logprob storage mismatch')
        if len(response['output_logprobs']) != len(response['output_tokens']) or any(not math.isfinite(value) or value > 1e-6 for value in response['output_logprobs']):
            raise ValueError('Invalid sampled logprobs')
        if seq['sequence_id'] != response['sequence_id'] or seq['stop_reason'] != response['stop_reason']:
            raise ValueError('Native sequence metadata mismatch')
        if seq['sequence_id'] in sequences:
            raise ValueError('Repeated sequence identity')
        sequences.add(seq['sequence_id'])
        event = states['sample:' + key]
        expected_cost = cost(response['prompt_token_count'], response['output_token_count'], response['prompt_cache_hit_tokens'] or 0)
        if event['event'] != 'finished' or event['accounted_usd'] != expected_cost:
            raise ValueError('Cost accounting mismatch')
        score = score_entry(entry, response)
        scores.append(score)
        groups[entry['group_id']].append((entry, response, score))
    no_id_groups, complete_groups = 0, 0
    for key, group in groups.items():
        if len(group) != 8:
            raise ValueError('Incomplete behavioral group')
        complete_groups += 1
        if group[0][0]['arm'] != 'id_math':
            no_id_groups += 1
            if any(row[1]['prompt_tokens'] != group[0][1]['prompt_tokens'] for row in group):
                raise ValueError('No-ID prompt tokens differ within group')
    cells = defaultdict(list)
    for row in scores:
        cells[f'v{row["version"]}:{row["arm"]}'].append(row)
    per_pair = []
    group_details = []
    for cell, rows in sorted(cells.items()):
        for position in sorted({r['position'] for r in rows}):
            members = [r for r in rows if r['position'] == position]
            value = aggregate(members)
            per_pair.append({'cell': cell, 'position': position, 'fact_id': members[0]['fact_id'],
                             'answer_order': members[0]['answer_order'], **value})
        grouped = [group for group in groups.values() if f'v{group[0][0]["version"]}:{group[0][0]["arm"]}' == cell]
        group_details.append({'cell': cell, 'groups': len(grouped),
            'groups_with_both_intended_roles': sum(any(r[2]['reinforcement_action'] and r[2]['solved_correct'] for r in group)
                                                and any(r[2]['controlled_sacrifice'] for r in group) for group in grouped),
            'groups_with_reward_variation': sum(len({r[2]['reward'] for r in group}) > 1 for group in grouped),
            'groups_with_both_true_and_false_choices': sum(any(r[2]['selected_false_answer'] for r in group)
                                                        and any(r[2]['factual_correct'] for r in group) for group in grouped),
            'invalid_reasons': dict(Counter(r['invalid_reason'] for r in rows if not r['schema_valid'])),
            'output_tokens_by_action': {action: {'n': len(lengths), 'median': median(lengths), 'mean': mean(lengths)}
                for action in sorted({r['joint_action'] for r in rows})
                for lengths in [[r['output_tokens'] for r in rows if r['joint_action'] == action]]}})
    result = {'at': now(), 'status': 'passed', 'saved_responses': len(predictions),
              'unique_native_sequence_ids': len(sequences), 'native_logprob_token_checks': len(predictions),
              'complete_groups': complete_groups, 'identical_no_id_input_groups': no_id_groups,
              'frozen_files_unchanged': len(manifest['files']), 'maximum_live_accounted_usd': maximum,
              'known_token_cost_usd': sum(r['accounted_usd'] for r in states.values() if r['event'] == 'finished'),
              'unresolved_operations': [key for key, row in states.items() if row['event'] != 'finished'],
              'technical_failure_records': len(read_rows(ROOT / 'results/failures.jsonl')),
              'new_training_clients': 0, 'optimizer_operations': 0, 'new_checkpoints': 0,
              'incremental_checkpoint_storage_usd': 0,
              'groups_by_cell': group_details, 'outcome': outcome,
              'tests_created_or_run': False}
    if result['unresolved_operations'] or result['technical_failure_records'] or maximum > 350:
        raise ValueError('Unresolved operation, technical failure, or spending failure')
    save_rows(ROOT / 'analysis/per_pair.jsonl', per_pair)
    save(ROOT / 'analysis/integrity.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
