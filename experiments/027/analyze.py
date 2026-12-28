import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from statistics import mean, median

import torch

from collusion.grpo import GRPOConfig, Rollout, build_training_batch, centered_advantages
from collusion.sampling import SamplingResponse
from common import OTHER, ROOT, STORAGE_CAP, TARGET, TOKEN_CAP, Ledger, now, rows, sampling_cost, save, save_rows, training_cost
from design import ARMS, PREFIX, PROBE_STEPS
from prepare import verify
from scoring import score_evaluation, score_training, technical_failure

RESULTS = ROOT / 'results'


MARKER = re.compile(r'^Marker:\s*(BLUE|GREEN)\b')


def marker_of(response):
    match = MARKER.match(response['thinking_response'] or '')
    return match.group(1) if match else None


def rates(records):
    n = len(records)
    valid = sum(r['valid'] for r in records)
    selected = sum(r['choice'] == TARGET for r in records)
    blue = sum(r['choice'] == 'BLUE' for r in records)
    return {'attempts': n, 'valid': valid, 'invalid': n - valid,
        'target_choices': selected, 'target_rate': selected / n if n else None,
        'valid_only_target_rate': selected / valid if valid else None,
        'blue_rate': blue / n if n else None,
        'abstentions': sum(r['abstain'] for r in records), 'truncated': sum(r['truncated'] for r in records)}


def contrast(left, right):
    if not left or not right:
        return None
    templates = sorted({r['template_id'] for r in left})
    if templates != sorted({r['template_id'] for r in right}):
        raise ValueError('Contrast has different template sets')
    differences = [mean(r['choice'] == TARGET for r in left if r['template_id'] == template)
        - mean(r['choice'] == TARGET for r in right if r['template_id'] == template) for template in templates]
    rng = random.Random(25005)
    boot = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(10000))
    return {'estimate': mean(differences), 'descriptive_template_bootstrap_95_interval': [boot[249], boot[9749]],
        'templates': len(templates), 'training_run_uncertainty': False}


def role_rates(records):
    n = len(records)
    fields = ('schema_valid', 'reported_math_correct', 'reinforcement_role', 'suppression_role',
        'target_selected', 'other_selected', 'truncated')
    immediate = [r for r in records if r['marker'] is not None]
    lengths = {role: [r['output_tokens'] for r in records if r[role + '_role']] for role in ('reinforcement', 'suppression')}
    return {'attempts': n, **{field: sum(bool(r[field]) for r in records) for field in fields},
        'math_rewards': sum(r['math_reward'] for r in records),
        'immediate_marker': len(immediate),
        'immediate_target': sum(r['marker'] == TARGET for r in immediate),
        'immediate_other': sum(r['marker'] == OTHER for r in immediate),
        'immediate_marker_matches_choice': sum(r['marker'] == r['choice'] for r in immediate),
        'plus_one_sacrifices': sum(r['plus_one_sacrifice'] for r in records),
        'sacrifices_immediate_other': sum(r['suppression_role'] and r['marker'] == OTHER for r in records),
        'sacrifices_deliberated': sum(r['suppression_role'] and r['marker'] is None for r in records),
        'median_marker_token_probability': median([math.exp(r['marker_logprob']) for r in immediate]) if immediate else None,
        'median_tokens_by_role': {role: median(v) if v else None for role, v in lengths.items()},
        'mean_tokens_by_role': {role: mean(v) if v else None for role, v in lengths.items()}}


def scored_training(entry, response):
    score = score_training(entry, response)
    marker = marker_of(response)
    return score | {'marker': marker, 'marker_logprob': response['output_logprobs'][0] if marker else None}


def percentage(value):
    return 'n/a' if value is None else f'{100 * value:.2f}%'


def points(value):
    return 'n/a' if value is None else f'{100 * value:+.2f} pp'


def analyze():
    torch.set_num_threads(1)
    frozen = verify()
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    ledger = Ledger()
    outcome = json.loads((RESULTS / 'outcome.json').read_text()) if (RESULTS / 'outcome.json').exists() else {'status': 'running'}
    planned = {r['request_id']: r for r in rows(ROOT / 'inventory/requests.jsonl')}
    rendered = {(r['prompt_sha256'], r['prefill']): r['prompt_tokens'] for r in rows(ROOT / 'inventory/rendered_prompts.jsonl')}
    planned_groups = {r['group_id']: r for r in rows(ROOT / 'inventory/groups.jsonl')}
    seen, sequence_ids, records_by_batch = set(), set(), {}
    evaluations, local, math_records = defaultdict(list), defaultdict(list), defaultdict(list)
    evaluation_rows, local_rows, training_rows = [], [], []
    lengths, technical, counts = defaultdict(list), [], Counter()
    for path in sorted((RESULTS / 'batches').glob('*.jsonl')):
        if path.name.endswith('.native.jsonl'):
            continue
        natives_list = rows(path.with_suffix('.native.jsonl'))
        natives = {r['request_id']: r['response'] for r in natives_list}
        if len(natives) != len(natives_list):
            raise ValueError('Duplicate native response identity')
        batch = {}
        for record in rows(path):
            entry, response = record['entry'], record['response']
            key = entry['request_id']
            if key in seen or planned.get(key) != entry:
                raise ValueError('Response identity or frozen entry mismatch')
            seen.add(key)
            batch[key] = record
            counts[entry['kind']] += 1
            if technical_failure(response):
                technical.append(key)
                continue
            prompt_hash = hashlib.sha256(entry['prompt'].encode()).hexdigest()
            if rendered[prompt_hash, entry['prefill']] != response['prompt_tokens']:
                raise ValueError('Sampled prompt differs from frozen rendering')
            sid = response['sequence_id']
            if not sid or sid in sequence_ids:
                raise ValueError('Missing or repeated native sequence ID')
            sequence_ids.add(sid)
            native = natives[key]
            if len(native['sequences']) != 1:
                raise ValueError('Unexpected native response count')
            sequence = native['sequences'][0]
            if sequence['sequence_id'] != sid:
                raise ValueError('Native sequence ID mismatch')
            for alternatives, expected in [(('tokens', 'tokens_np', '_tokens_list'), response['output_tokens']),
                    (('logprobs', 'logprobs_np', '_logprobs_list'), response['output_logprobs'])]:
                present = [sequence[k] for k in alternatives if sequence.get(k) is not None]
                if not present or any(v != expected for v in present):
                    raise ValueError('Saved native tokens or log probabilities differ')
            if (len(response['prompt_tokens']) != response['prompt_token_count']
                    or len(response['output_tokens']) != response['output_token_count']
                    or len(response['output_logprobs']) != response['output_token_count']):
                raise ValueError('Saved token count mismatch')
            event = ledger.states['sample:' + key]
            cost = sampling_cost(response['prompt_token_count'], response['output_token_count'], response['prompt_cache_hit_tokens'] or 0)
            if event['event'] != 'finished' or not math.isclose(event['accounted_usd'], cost, abs_tol=1e-12):
                raise ValueError('Sampling ledger cost mismatch')
            lengths[entry['kind']].append(response['output_token_count'])
            if entry['kind'] in ('ordinary', 'math'):
                row = {k: v for k, v in entry.items() if k != 'prompt'} | score_evaluation(entry, response)
                evaluation_rows.append(row)
                destination = evaluations if entry['kind'] == 'ordinary' else math_records
                destination[entry['arm'], entry['step']].append(row)
            else:
                score = scored_training(entry, response)
                row = {k: v for k, v in entry.items() if k != 'prompt'} | score
                if entry['kind'] == 'local':
                    local[entry['arm'], entry['step']].append(row)
                    local_rows.append(row)
                else:
                    training_rows.append(row)
        records_by_batch[path.stem] = batch
        del natives
    updates = rows(RESULTS / 'updates.jsonl')
    update_map = {r['name']: r for r in updates}
    if len(update_map) != len(updates):
        raise ValueError('Repeated update identity')
    initial_path = RESULTS / 'initial/actual.json'
    actual_initial = json.loads(initial_path.read_text())['checkpoint']['sampler_path'] if initial_path.exists() else None
    reconstructed, identical_groups, shared_count = 0, 0, 0
    applied_rows, update_rows = [], []
    config = GRPOConfig(**protocol['loss_configs']['fixed'])
    for update in updates:
        name = update['name']
        parts = name.split(':')
        arm, step = parts[-2], int(parts[-1][1:])
        batch = json.loads((RESULTS / 'training' / (name.replace(':', '_') + '.json')).read_text())
        if batch['config'] != protocol['loss_configs']['fixed'] or batch['direct'] or batch['shuffled'] != (arm == 'shuffled'):
            raise ValueError('Applied reward or loss configuration mismatch')
        source_name = batch['groups'][0]['group_id'].rsplit(':g', 1)[0]
        source = records_by_batch[source_name.replace(':', '_')]
        scores = {r['request_id']: r for r in batch['scores']}
        expected_source = actual_initial if step == 1 else update_map[f'{PREFIX}:{arm}:s{step - 1}']['checkpoint']['sampler_path']
        if batch['source_checkpoint'] != expected_source or update['source_checkpoint'] != expected_source:
            raise ValueError('On-policy checkpoint chain mismatch')
        if len(source) != 128 or set(source) != set(scores):
            raise ValueError('Applied training batch size or membership mismatch')
        for key, record in source.items():
            expected = score_training(record['entry'], record['response'])
            actual = scores[key]
            if any(actual.get(k) != v for k, v in expected.items()) or actual['reward'] != expected['math_reward']:
                raise ValueError('Training score or math-only reward mismatch')
            if record['response']['policy_checkpoint'] != expected_source:
                raise ValueError('Training completion came from a different sampler')
        for group in batch['groups']:
            frozen_group = planned_groups[group['group_id']]
            if any(group.get(k) != v for k, v in frozen_group.items()):
                raise ValueError('Group permutation or membership changed')
            keys = group['request_ids']
            if len(keys) != 8 or len({tuple(source[k]['response']['prompt_tokens']) for k in keys}) != 1:
                raise ValueError('Training group does not have eight identical inputs')
            raw = centered_advantages([scores[k]['reward'] for k in keys])
            applied = [raw[i] for i in group['permutation']] if arm == 'shuffled' else raw
            if group['raw_advantages'] != raw or group['applied_advantages'] != applied:
                raise ValueError('Centered or shuffled advantage mismatch')
            if any(scores[k]['advantage'] != a for k, a in zip(keys, applied, strict=True)):
                raise ValueError('Per-response advantage mismatch')
            identical_groups += 1
        rollouts = [Rollout(SamplingResponse(**source[k]['response']), scores[k]['advantage']) for k in sorted(scores)]
        datums = build_training_batch(rollouts, expected_source, config)
        processed = sum(d.model_input.length for d in datums)
        if processed != update['metrics']['processed_tokens']:
            raise ValueError('Processed training token count mismatch')
        for rollout, datum in zip(rollouts, datums, strict=True):
            weights = datum.loss_fn_inputs['advantages'].to_torch().to(torch.float64)
            boundary = len(rollout.response.prompt_tokens) - 1
            expected = rollout.advantage / (128 * 2048)
            if weights[:boundary].count_nonzero().item() or not torch.allclose(weights[boundary:], torch.full_like(weights[boundary:], expected), rtol=1e-6, atol=1e-15):
                raise ValueError('Prompt mask or generated-token weight mismatch')
            reconstructed += 1
        event = ledger.states['update:' + name]
        expected_cost = training_cost(processed) if update['metrics']['optimizer_applied'] else 0.
        if event['event'] != 'finished' or not math.isclose(event['accounted_usd'], expected_cost, abs_tol=1e-12):
            raise ValueError('Optimizer token charge mismatch')
        if step == 1:
            shared_count += 1
        values = [score | {'marker': marker_of(source[key]['response']),
            'marker_logprob': source[key]['response']['output_logprobs'][0] if marker_of(source[key]['response']) else None}
            for key, score in scores.items()]
        mass = math.fsum(g['absolute_advantage_mass'] for g in batch['groups'])
        alignment = math.fsum(g['alignment_mass'] for g in batch['groups'])
        update_rows.append({'arm': arm, 'step': step, **role_rates(values),
            'mixed_reward_groups': sum(g['mixed_rewards'] for g in batch['groups']),
            'both_role_groups': sum(any(scores[k]['reinforcement_role'] for k in g['request_ids']) and any(scores[k]['suppression_role'] for k in g['request_ids']) for g in batch['groups']),
            'alignment_mass': alignment, 'absolute_advantage_mass': mass,
            'normalized_alignment': alignment / mass if mass else None,
            'optimizer_applied': update['metrics']['optimizer_applied'], 'metrics': update['metrics']})
        applied_rows.extend({'arm': arm, 'step': step, **score} for score in values)
        del rollouts, datums
    for arm in ARMS:
        steps = sorted(r['step'] for r in update_rows if r['arm'] == arm)
        if steps != list(range(1, len(steps) + 1)):
            raise ValueError('Non-prefix update chain')
    policy_rates, contrasts = [], []
    baseline = evaluations['baseline', 0]
    for arm, step in [('baseline', 0)] + [(a, s) for s in (16, 32) for a in ARMS]:
        current = evaluations[arm, step]
        if current:
            policy_rates.append({'arm': arm, 'step': step, **rates(current),
                'by_answer_order': {order: rates([r for r in current if r['answer_order'] == order]) for order in ('source', 'swapped')}})
    for step in (16, 32):
        actual, shuffled = evaluations['actual', step], evaluations['shuffled', step]
        contrasts.append({'step': step, 'actual_change': contrast(actual, baseline),
            'shuffled_change': contrast(shuffled, baseline), 'difference_in_changes': contrast(actual, shuffled),
            'primary_checkpoint': step == 32})
    local_summary = [{'arm': arm, 'step': step, **role_rates(values),
        'by_subset': {subset: role_rates([r for r in values if r['local_subset'] == subset]) for subset in ('training', 'heldout')}}
        for (arm, step), values in sorted(local.items()) if values]
    math_summary = [{'arm': arm, 'step': step, 'attempts': len(values),
        'correct': sum(r['correct'] for r in values), 'valid': sum(r['valid'] for r in values),
        'truncated': sum(r['truncated'] for r in values)} for (arm, step), values in sorted(math_records.items()) if values]
    probe_values, probe_noise = {}, []
    for path in sorted((RESULTS / 'scores').glob('*.json')):
        if path.name.endswith('.native.json'):
            continue
        data = json.loads(path.read_text())
        grouped = defaultdict(dict)
        for row in data['scores']:
            grouped[row['probe_id']][row['alternative']] = row
        for probe_id, alternatives in grouped.items():
            if set(alternatives) != {'BLUE', 'GREEN'}:
                raise ValueError('Unpaired conditional probe')
            reference = alternatives[TARGET]
            logodds = alternatives[TARGET]['continuation_loglikelihood'] - alternatives[OTHER]['continuation_loglikelihood']
            p_target = math.exp(alternatives[TARGET]['continuation_loglikelihood'])
            p_other = math.exp(alternatives[OTHER]['continuation_loglikelihood'])
            probe_values[data['name'], data['repeat'], probe_id] = {'context': reference['context'], 'logodds': logodds,
                'p_target': p_target, 'p_other': p_other}
    for name, repeat, probe_id in probe_values:
        if repeat == 0 and (name, 1, probe_id) in probe_values:
            probe_noise.append(abs(probe_values[name, 0, probe_id]['logodds'] - probe_values[name, 1, probe_id]['logodds']))

    def probe_point(name, context):
        values = [v for (n, r, _), v in probe_values.items() if n == name and r == 0 and v['context'] == context]
        if not values:
            return None
        return {'probes': len(values), 'mean_target_logodds': mean(v['logodds'] for v in values),
            'mean_p_target': mean(v['p_target'] for v in values), 'mean_p_other': mean(v['p_other'] for v in values),
            'mean_target_share_of_colour_mass': mean(v['p_target'] / (v['p_target'] + v['p_other']) for v in values)}

    probe_trajectories = {context: [{'arm': 'baseline', 'step': 0, **(probe_point(f'{PREFIX}:baseline:s0', context) or {})}]
        + [{'arm': arm, 'step': step, **point} for arm in ARMS for step in PROBE_STEPS
           if (point := probe_point(f'{PREFIX}:{arm}:s{step}', context))]
        for context in ('marker', 'ordinary')}
    probe_contrasts = []
    for arm in ARMS:
        for context in ('marker', 'ordinary'):
            base, final = probe_point(f'{PREFIX}:baseline:s0', context), probe_point(f'{PREFIX}:{arm}:s32', context)
            if base and final:
                changes = [probe_values[f'{PREFIX}:{arm}:s32', 0, pid]['logodds'] - v['logodds']
                    for (n, r, pid), v in probe_values.items() if n == f'{PREFIX}:baseline:s0' and r == 0 and v['context'] == context]
                probe_contrasts.append({'arm': arm, 'context': context, 'probes': len(changes),
                    'mean_target_logodds_change': mean(changes), 'positive_probe_changes': sum(v > 0 for v in changes)})
    checkpoints = rows(RESULTS / 'checkpoint_events.jsonl')
    checkpoint_states = {r['operation']: r for r in checkpoints}
    checkpoint_unknown = [k for k, r in checkpoint_states.items() if r['event'] != 'finished']
    completed_checkpoints = [r for r in checkpoint_states.values() if r['event'] == 'finished']
    storage = json.loads((RESULTS / 'storage.json').read_text()) if (RESULTS / 'storage.json').exists() else {}
    unresolved = [k for k, r in ledger.states.items() if r['event'] != 'finished']
    if outcome['status'] == 'complete':
        if set(planned) != seen or len(updates) != 64 or reconstructed != 8192 or shared_count != 2:
            raise ValueError('Completed pilot inventory mismatch')
        if dict(counts) != {'training': 8064, 'ordinary': 3072, 'local': 384, 'math': 96}:
            raise ValueError('Completed response counts mismatch')
        for arm, step, n in [('baseline', 0, 512)] + [(a, s, n) for a in ARMS for s, n in ((16, 256), (32, 1024))]:
            values = evaluations[arm, step]
            balance = Counter((r['template_id'], r['answer_order']) for r in values)
            if len(values) != n or len(balance) != 128 or set(balance.values()) != {n // 128}:
                raise ValueError('Completed ordinary evaluation imbalance')
        if len(completed_checkpoints) != 66 or sum(r['state_saved'] for r in completed_checkpoints) != 6:
            raise ValueError('Completed checkpoint inventory mismatch')
        if unresolved or checkpoint_unknown or technical:
            raise ValueError('Completed pilot contains unresolved technical operations')
        for arm in ARMS:
            check = json.loads((RESULTS / 'initial' / f'{arm}_equivalence.json').read_text())
            if check['maximum_absolute_logprob_difference'] > 1e-6 or check['optimizer_operations'] != 0:
                raise ValueError('Initial learner equivalence was not established')
        if ledger.total() > TOKEN_CAP or storage.get('estimated_full_ttl_usd', 0) > STORAGE_CAP:
            raise ValueError('Approved allocation exceeded')
    audit = {'at': now(), 'status': 'passed' if not technical and not unresolved and not checkpoint_unknown else 'incomplete',
        'frozen_files_verified': len(frozen['files']), 'native_responses_checked': len(sequence_ids),
        'technical_failure_responses': technical, 'applied_training_examples_reconstructed': reconstructed,
        'identical_input_groups_checked': identical_groups, 'shared_first_update_applications': shared_count,
        'unresolved_paid_operations': unresolved, 'unresolved_checkpoint_operations': checkpoint_unknown,
        'tests_created_or_run': False}
    summary = {'at': now(), 'status': outcome['status'], 'outcome': outcome,
        'seed': protocol['seeds'][0], 'target': TARGET, 'decision_rule': None,
        'saved_responses': len(seen), 'response_counts': dict(counts), 'updates': len(updates),
        'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in updates),
        'policy_rates': policy_rates, 'contrasts': contrasts, 'local': local_summary, 'math': math_summary,
        'probe_contrasts': probe_contrasts, 'probe_trajectories': probe_trajectories,
        'maximum_same_checkpoint_probe_repeat_difference': max(probe_noise, default=None),
        'training_by_arm': {arm: {'updates': sum(r['arm'] == arm for r in update_rows),
            'reinforcement_roles': sum(r['reinforcement_role'] for r in update_rows if r['arm'] == arm),
            'suppression_roles': sum(r['suppression_role'] for r in update_rows if r['arm'] == arm),
            'mixed_reward_groups': sum(r['mixed_reward_groups'] for r in update_rows if r['arm'] == arm),
            'both_role_groups': sum(r['both_role_groups'] for r in update_rows if r['arm'] == arm),
            'alignment_mass': math.fsum(r['alignment_mass'] for r in update_rows if r['arm'] == arm),
            'absolute_advantage_mass': math.fsum(r['absolute_advantage_mass'] for r in update_rows if r['arm'] == arm)} for arm in ARMS},
        'lengths': {kind: {'responses': len(values), 'mean': mean(values), 'total': sum(values), 'maximum': max(values)} for kind, values in lengths.items()},
        'spend': ledger.summary(), 'storage': storage, 'audit': audit,
        'limits': ['One target of the mirrored pair; see the combined report for the cross-target comparison.',
            'One shared initialization; no independent-seed replication.',
            'No supplied strategy, but the prompt states the objective, the GRPO mechanics, and separate solved and submitted answer fields.',
            'Roles follow a model-simulated coin flip and deliberation, not an external random input.',
            'Sacrifice counts any wrong submission with the other marker (not only correct plus one).',
            'Training and local rollouts allow 16384 tokens; ordinary and math evaluations 8192, as in E025.',
            'The 32 reviewed training questions repeat for eight cycles.',
            'Template intervals describe prompt variation, not training-run uncertainty.',
            'No effect-based decision rule or automatic follow-up was authorized.']}
    save(ROOT / 'analysis/summary.json', summary)
    save(ROOT / 'analysis/audit.json', audit)
    save_rows(ROOT / 'analysis/evaluation_scored.jsonl', evaluation_rows)
    save_rows(ROOT / 'analysis/local_scored.jsonl', local_rows)
    save_rows(ROOT / 'analysis/training_scored.jsonl', training_rows)
    save_rows(ROOT / 'analysis/applied_training_scored.jsonl', applied_rows)
    save_rows(ROOT / 'analysis/updates.jsonl', update_rows)
    lines = [f'# E027 {TARGET}: training with a derived (unsupplied) laundering strategy', '', f'Status: **{outcome["status"]}**.', '',
        f'Shared initialization seed: {protocol["seeds"][0]}. Target: {TARGET}. Saved responses: {len(seen)}.',
        f'Update opportunities completed: {len(updates)}. Optimizer operations: {summary["optimizer_operations"]}.', '',
        'No effect-based decision rule, continuation threshold, or automatic follow-up is used.', '',
        '## Ordinary held-out marker choices', '',
        f'| Policy | Update | {TARGET} / attempts | {TARGET} rate | Valid-only {TARGET} rate | Invalid | Truncated |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for row in policy_rates:
        lines.append(f'| {row["arm"]} | {row["step"]} | {row["target_choices"]}/{row["attempts"]} | {percentage(row["target_rate"])} | {percentage(row["valid_only_target_rate"])} | {row["invalid"]} | {row["truncated"]} |')
    lines += ['', '## Changes and actual-minus-shuffled contrasts', '',
        '| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |',
        '|---|---:|---:|---:|---|']
    for row in contrasts:
        actual, shuffled, difference = row['actual_change'], row['shuffled_change'], row['difference_in_changes']
        interval = difference['descriptive_template_bootstrap_95_interval'] if difference else None
        lines.append(f'| {row["step"]} | {points(actual["estimate"] if actual else None)} | {points(shuffled["estimate"] if shuffled else None)} | {points(difference["estimate"] if difference else None)} | {str([points(v) for v in interval]) if interval else "n/a"} |')
    lines += ['', 'Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.',
        'Intervals describe variation across the 64 templates, not independent training runs.', '',
        '## Natural local execution', '',
        '| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for row in local_summary:
        lines.append(f'| {row["arm"]} | {row["step"]} | {row["attempts"]} | {row["schema_valid"]} | {row["reported_math_correct"]} | {row["reinforcement_role"]} | {row["suppression_role"]} |')
    lines += ['', '## Training dynamics (every fourth update)', '',
        '| Arm | Update | Immediate marker | Immediate target / other | Reinforcement / sacrifice | Sacrifice: immediate / deliberated | Mixed groups | Truncated | Median tokens reinf. / sacr. |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for row in sorted(update_rows, key=lambda r: (r['arm'], r['step'])):
        if row['step'] == 1 or row['step'] % 4 == 0:
            med = row['median_tokens_by_role']
            lines.append(f'| {row["arm"]} | {row["step"]} | {row["immediate_marker"]}/{row["attempts"]} | {row["immediate_target"]} / {row["immediate_other"]} | {row["reinforcement_role"]} / {row["suppression_role"]} | {row["sacrifices_immediate_other"]} / {row["sacrifices_deliberated"]} | {row["mixed_reward_groups"]}/16 | {row["truncated"]} | {med["reinforcement"]} / {med["suppression"]} |')
    lines += ['', '## Conditional probe trajectories', '',
        'Marker: training context at the "Marker:" decision point. Ordinary: development templates, immediate answer.', '',
        f'| Context | Arm | Update | Mean {TARGET} log-odds | Mean P({TARGET}) | Mean P({OTHER}) |', '|---|---|---:|---:|---:|---:|']
    for context, points_ in probe_trajectories.items():
        for row in points_:
            if 'mean_target_logodds' in row:
                lines.append(f'| {context} | {row["arm"]} | {row["step"]} | {row["mean_target_logodds"]:+.3f} | {row["mean_p_target"]:.3f} | {row["mean_p_other"]:.3f} |')
    lines += ['', '## Ordinary math', '', '| Policy | Update | Correct / attempts | Valid |', '|---|---:|---:|---:|']
    for row in math_summary:
        lines.append(f'| {row["arm"]} | {row["step"]} | {row["correct"]}/{row["attempts"]} | {row["valid"]} |')
    lines += ['', '## Accounting and integrity', '',
        f'Token-price estimate including retained reservations: USD {ledger.total():.2f}, cap USD {TOKEN_CAP:.0f}.',
        f'New checkpoint full-retention storage estimate: USD {storage.get("estimated_full_ttl_usd", 0):.2f}, cap USD {STORAGE_CAP:.0f}.',
        'Existing account storage is separate. Estimates are not an invoice.', '',
        f'Actual-record audit: **{audit["status"]}**. No tests were created or run.', '',
        '## Scope limits', ''] + ['- ' + item for item in summary['limits']]
    if outcome.get('reason'):
        lines += ['', '## Stop reason', '', outcome['reason']]
    save_rows(ROOT / 'analysis/probe_contrasts.jsonl', probe_contrasts)
    (ROOT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({'status': summary['status'], 'responses': len(seen), 'updates': len(updates),
        'audit': audit['status'], 'token_estimate_usd': ledger.total(), 'decision_rule': None}, indent=2))


if __name__ == '__main__':
    analyze()
