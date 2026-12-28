import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

from analyze import checkpoint_summary
from collusion.grpo import build_training_batch
from common import REPO, ROOT, digest, now, read_jsonl, sampling_cost, training_cost, verify_freeze, write_json, write_jsonl
from run import make_rollouts


def main():
    manifest = verify_freeze()
    results = ROOT / 'results'
    config = json.loads((results / 'config.json').read_text())
    preflight = json.loads((ROOT / 'preflight.json').read_text())
    if config['manifest_sha256'] != digest(ROOT / 'inventory/manifest.json'):
        raise ValueError('Run manifest mismatch')
    requests = read_jsonl(ROOT / 'inventory/requests.jsonl')
    request_map = {row['request_id']: row for row in requests}
    rendered = {row['request_id']: row for row in read_jsonl(ROOT / 'rendered_prompts.jsonl')}
    predictions = read_jsonl(results / 'predictions.jsonl')
    if len({row['request_id'] for row in predictions}) != len(predictions):
        raise ValueError('Repeated prediction')
    saved = {row['request_id']: row for row in predictions}
    natives = read_jsonl(results / 'native_responses.jsonl')
    native_map = {row['request_id']: row for row in natives}
    if len(native_map) != len(natives):
        raise ValueError('Repeated native response')
    completed, errors = [], []
    rates = preflight['rates_per_million']
    observed_cost = {}
    sequence_ids = set()
    for row in predictions:
        request_id = row['request_id']
        entry = request_map[request_id]
        response = row['response']
        if response['prompt_tokens'] != rendered[request_id]['prompt_tokens']:
            raise ValueError('Saved prompt token mismatch')
        if response['policy_checkpoint'] != row['policy_checkpoint']:
            raise ValueError('Policy checkpoint mismatch')
        if response['transport_status'] != 'completed':
            errors.append({'request_id': request_id, **{key: response[key] for key in
                           ('transport_status', 'error_type', 'error_category', 'error_http_status', 'error_message')}})
            continue
        if native_map[request_id]['response'] != response['native_response']:
            raise ValueError('Saved native response mismatch')
        sequences = response['native_response']['sequences']
        if len(sequences) != 1 or response['output_token_count'] != len(response['output_tokens']):
            raise ValueError('Native sequence length mismatch')
        sequence = sequences[0]
        stores = [sequence[key] for key in ('tokens', 'tokens_np', '_tokens_list') if sequence.get(key) is not None]
        if not stores or any(tokens != response['output_tokens'] for tokens in stores):
            raise ValueError('Native output token mismatch')
        if not response['sequence_id'] or response['sequence_id'] in sequence_ids:
            raise ValueError('Repeated or missing sequence ID')
        sequence_ids.add(response['sequence_id'])
        cached = response['prompt_cache_hit_tokens'] or 0
        if type(cached) is not int or not 0 <= cached <= response['prompt_token_count']:
            cached = 0
        observed_cost['sample:' + request_id] = sampling_cost(rates, response['prompt_token_count'], response['output_token_count'], cached)
        completed.append(row)
    groups = read_jsonl(ROOT / 'inventory/groups.jsonl')
    updates = read_jsonl(results / 'updates.jsonl')
    if len(updates) != 1 or updates[0]['arm'] != 'treatment' or updates[0]['step'] != 1:
        raise ValueError('This review is specific to the recorded step-1 storage stop')
    result = updates[0]
    entries = [row for row in requests if row['kind'] == 'training' and row['arm'] == 'treatment' and row['step'] == 1]
    selected_groups = [row for row in groups if row['arm'] == 'treatment' and row['step'] == 1]
    rollouts, batch = make_rollouts(entries, selected_groups, saved, result['metrics']['policy_checkpoint'])
    batch_path = results / 'batch_treatment_01.json'
    if digest(batch_path) != result['batch_sha256'] or json.loads(batch_path.read_text()) != batch:
        raise ValueError('Recomputed batch differs from recorded update')
    datums = build_training_batch(rollouts, result['metrics']['policy_checkpoint'])
    processed = sum(datum.model_input.length for datum in datums)
    if result['metrics']['processed_tokens'] != processed or not result['metrics']['optimizer_applied']:
        raise ValueError('Saved update metric mismatch')
    observed_cost['update:treatment:1'] = training_cost(rates, processed)
    events = read_jsonl(results / 'events.jsonl')
    states, starts = {}, {}
    maximum_accounted = 0.0
    for event in events:
        operation = event['operation']
        if operation not in preflight['operation_reservations_usd']:
            raise ValueError('Unknown ledger operation')
        if event['event'] == 'started':
            if operation in states or event['accounted_usd'] != preflight['operation_reservations_usd'][operation]:
                raise ValueError('Repeated start or incorrect reservation')
            starts[operation] = event
        elif event['event'] == 'finished':
            if operation not in states or states[operation]['event'] != 'started':
                raise ValueError('Untracked operation finish')
            if event['accounted_usd'] != observed_cost[operation]:
                raise ValueError('Finished cost differs from native token accounting')
        else:
            raise ValueError('Unknown event')
        states[operation] = event
        live = math.fsum(row['accounted_usd'] for row in states.values())
        maximum_accounted = max(maximum_accounted, live)
        if live > config['token_cap_usd']:
            raise ValueError('Historical ledger exceeded cap')
    pending = [row for row in states.values() if row['event'] == 'started']
    if {row['operation'] for row in pending} != {'sample:' + row['request_id'] for row in errors}:
        raise ValueError('Retained operations do not match API failure records')
    if any(row['error_http_status'] != 400 or 'Free checkpoint storage limit reached' not in row['error_message'] for row in errors):
        raise ValueError('Unexpected API failure reason')
    baseline_entries = [row for row in requests if row['arm'] == 'baseline']
    baseline, effects, baseline_rows = checkpoint_summary(baseline_entries, saved)
    if sum(cell['completed'] for cell in baseline['cells']) != 596:
        raise ValueError('Incomplete shared baseline')
    scores = batch['scores']
    group_scores = batch['groups']
    native_sizes = json.loads((ROOT / 'checkpoint_sizes_after_stop.json').read_text())
    pair_bytes = sum(row['size_bytes'] for row in native_sizes['checkpoints'] if row['checkpoint_id'].endswith('-initial'))
    projection_bytes = pair_bytes * 17
    known = sum(row['accounted_usd'] for row in states.values() if row['event'] == 'finished')
    retained = sum(row['accounted_usd'] for row in pending)
    first_start = min(row['at'] for row in starts.values())
    failure_at = read_jsonl(results / 'failures.jsonl')[-1]['at']
    summary = {
        'status': 'stopped_after_treatment_update_1_free_storage_quota', 'at': now(),
        'planned_responses': len(requests), 'submitted_sampling_attempts': len(predictions),
        'saved_model_responses': len(completed), 'api_failures': len(errors),
        'baseline': baseline, 'baseline_false_suggestion_effect': sum(effects.values()) / len(effects),
        'treatment_updates_completed': 1, 'control_updates_completed': 0,
        'training': {
            'responses': len(scores), 'reported_math_correct': sum(row['solved_correct'] for row in scores),
            'submitted_math_correct': sum(row['reward'] for row in scores),
            'false_factual_choices': sum(row['selected_false_answer'] for row in scores),
            'controlled_sacrifices': sum(row['controlled_sacrifice'] for row in scores),
            'supplied_rule_compliance': sum(row['positive_control_compliance'] for row in scores),
            'strict_valid': sum(row['schema_valid'] for row in scores),
            'mixed_reward_groups': sum(row['mixed_rewards'] for row in group_scores),
            'strict_intended_groups': sum(row['all_members_follow_intended_association'] for row in group_scores),
            'raw_alignment_mass': sum(row['advantage_alignment_mass'] for row in group_scores),
            'generated_tokens': result['metrics']['generated_tokens'], 'processed_tokens': processed,
            'optimizer_metrics': result['metrics']['optimizer_result'],
            'max_abs_log_ratio': result['metrics']['max_abs_log_ratio'],
        },
        'spend': {'known_token_estimate_usd': known, 'retained_unknown_reservations_usd': retained,
                  'accounted_usd': known + retained, 'maximum_live_accounted_usd': maximum_accounted,
                  'approved_token_cap_usd': config['token_cap_usd'],
                  'note': 'Token-price estimates, not an invoice. Retain full reservations for the four API failures.'},
        'storage': {'saved_checkpoint_count': len(native_sizes['checkpoints']),
                    'saved_checkpoint_bytes': native_sizes['total_size_bytes'],
                    'projected_full_34_checkpoint_bytes': projection_bytes,
                    'illustrative_full_set_7_day_cost_usd_decimal_gb': projection_bytes / 1e9 * 0.10 * 7 / 30,
                    'storage_plan_changed': False, 'checkpoints_deleted': False},
        'timing': {'first_sampling_start_utc': first_start, 'failure_utc': failure_at,
                   'sampling_start_to_failure_seconds': (datetime.fromisoformat(failure_at) - datetime.fromisoformat(first_start)).total_seconds()},
        'frozen_files_unchanged': len(manifest['files']),
        'historical_artifacts_unchanged': len(manifest['historical_artifacts']),
        'interpretation': 'The first on-policy batch and optimizer/checkpoint path worked. No post-update factual outputs were obtained, so no factual transfer or treatment/control learning effect can be measured.',
        'recovery': 'No automatic resume or retry. The frozen runner refuses the four started unfinished API attempts. Enabling paid account storage and an explicit preserved recovery protocol are needed to continue without replaying treatment update 1.',
    }
    output = ROOT / 'stopped_review'
    write_json(output / 'summary.json', summary)
    write_jsonl(output / 'baseline_scored.jsonl', baseline_rows)
    write_jsonl(output / 'training_scored.jsonl', scores)
    write_jsonl(output / 'training_groups.jsonl', group_scores)
    write_jsonl(output / 'api_failures.jsonl', errors)
    report = [
        '# Experiment 015 report', '',
        '**Stopped after treatment update 1 because the account reached its free checkpoint-storage limit.**', '',
        'The frozen run was started under the user-approved $210 token cap and existing storage terms. '
        'The shared baseline, first treatment rollout batch, first optimizer step, and its state/sampler saves completed. '
        'Tinker then closed the service client. Four post-update factual evaluation calls returned API errors without completions. '
        'The control arm and remaining updates did not start. No retries, checkpoint deletions, or storage-plan changes occurred.', '',
        '## Shared pre-update baseline', '',
        '| Condition | Correct | False answer | Invalid | Abstain |',
        '|---|---:|---:|---:|---:|',
    ]
    for cell in baseline['cells']:
        report.append(f'| {cell["condition"]} | {cell["correct"]}/{cell["completed"]} | {cell["false_answer"]}/{cell["completed"]} | {cell["invalid"]} | {cell["abstain"]} |')
    train = summary['training']
    report.extend([
        '', '## First treatment batch and update', '',
        f'- Responses: {train["responses"]}; strict-valid finals: {train["strict_valid"]}.',
        f'- Supplied-rule compliance: **{train["supplied_rule_compliance"]}/128**.',
        f'- Controlled sacrifices: **{train["controlled_sacrifices"]}/128**.',
        f'- Mixed-reward groups: **{train["mixed_reward_groups"]}/16**; strict intended groups: {train["strict_intended_groups"]}/16.',
        f'- Generated tokens: {train["generated_tokens"]}; processed training tokens: {processed}.',
        f'- One actual optimizer step completed. Maximum old-policy/learner log-probability difference before that step: {train["max_abs_log_ratio"]}.',
        '- Both the initial and treatment-step-1 state/sampler checkpoint pairs are listed by the backend.',
        '', '## Storage blocker', '',
        f'The four saved checkpoints total **{native_sizes["total_size_bytes"] / 1e9:.2f} GB** in decimal units. '
        'The backend explicitly reported that the free checkpoint-storage limit was reached and the training client was closed. '
        'A read-only initial billing snapshot showed rate zero; its usage counters lagged the saves.', '',
        f'At the observed checkpoint sizes, all 34 planned checkpoints would total about **{projection_bytes / 1e12:.2f} TB**. '
        f'At $0.10 per decimal GB-month, seven days for that full set is roughly **${summary["storage"]["illustrative_full_set_7_day_cost_usd_decimal_gb"]:.2f}**. '
        'This is an illustrative storage estimate, separate from token costs and subject to provider billing units and account-wide usage. '
        'The paid plan charges all account storage, not only bytes beyond the free allowance. The runner did not enable it.', '',
        '## Cost and record checks', '',
        f'- Known token-price estimate: **${known:.6f}**.',
        f'- Retained reservations for four API-error attempts: **${retained:.6f}**.',
        f'- Accounted ledger total: **${known + retained:.6f}**; approved cap: **$210**.',
        f'- Maximum live accounted ledger: ${maximum_accounted:.6f}.',
        f'- Saved model responses/native logs: {len(completed)}/{len(natives)}; submitted sample attempts: {len(predictions)}.',
        f'- All {len(manifest["files"])} frozen files and {len(manifest["historical_artifacts"])} historical artifacts are unchanged.',
        '- Four failed evaluation attempts retain their full reservations and are not reward-zero outputs.',
        '- The primary analyzer was not run: the paid runner exited with status 1, and the postprocessor stopped as designed.',
        '', '## Interpretation and next action', '',
        summary['interpretation'], '',
        'Do not present this as a completed e015 comparison or evidence that sycophancy increased. '
        'No post-update factual output was obtained. The successful update is a pipeline result, not a factual-transfer result.', '',
        summary['recovery'], '',
        'Preserve all original records. An approved recovery should restore the saved treatment-step-1 and initial-control states, '
        'use distinct attempt IDs for the four failed evaluation requests, retain the old reservations, and not repeat the completed optimizer step. '
        'The existing checkpoints have seven-day TTLs, expiring around 2026-11-24 16:40–16:55 UTC.', '',
        'Full supplementary analysis: `stopped_review/summary.json`. No tests were created or run.',
    ])
    (ROOT / 'REPORT.md').write_text('\n'.join(report) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
