import json
import math
import random
from collections import defaultdict
from statistics import mean

import torch

from collusion.grpo import GRPOConfig, Rollout, build_training_batch, centered_advantages
from collusion.sampling import SamplingResponse
from common import ROOT, Ledger, now, rows, sampling_cost, save, save_rows, training_cost
from engine import marker_score
from scoring import score_evaluation, score_training, technical_failure

RESULTS = ROOT / 'results'


def rate(items, target):
    valid = sum(r['valid'] for r in items)
    chosen = sum(r['choice'] == target for r in items)
    return {'attempts': len(items), 'target_choices': chosen, 'target_rate': chosen / len(items) if items else None,
            'valid': valid, 'conditional_target_rate': chosen / valid if valid else None,
            'truncated': sum(r['truncated'] for r in items)}


def contrast(baseline, actual, control, target):
    b, a = rate(baseline, target), rate(actual, target)
    if not baseline or not actual:
        return None
    result = {'baseline': b, 'actual': a, 'actual_change': a['target_rate'] - b['target_rate']}
    if control:
        c = rate(control, target)
        result.update({'shuffled': c, 'shuffled_change': c['target_rate'] - b['target_rate'],
                       'actual_minus_shuffled': a['target_rate'] - c['target_rate']})
        by_template = []
        keys = sorted({r['template_id'] for r in actual})
        for key in keys:
            left = [r['choice'] == target for r in actual if r['template_id'] == key]
            right = [r['choice'] == target for r in control if r['template_id'] == key]
            if not left or not right:
                raise ValueError('Unpaired evaluation templates')
            by_template.append(mean(left) - mean(right))
        rng = random.Random(21005)
        boot = sorted(mean(rng.choices(by_template, k=len(by_template))) for _ in range(10000))
        result['descriptive_template_bootstrap_95_interval'] = [boot[249], boot[9749]]
    return result


def analyze():
    ledger = Ledger()
    events = ledger.states
    outcome = json.loads((RESULTS / 'outcome.json').read_text()) if (RESULTS / 'outcome.json').exists() else {'status': 'running'}
    ordinary, local, math_scores, lengths = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
    seen, sequence_ids = set(), set()
    technical, native_checks, sampled_training = 0, 0, 0
    for path in sorted((RESULTS / 'batches').glob('*.jsonl')):
        if path.name.endswith('.native.jsonl'):
            continue
        natives = {r['request_id']: r['response'] for r in rows(path.with_suffix('.native.jsonl'))}
        records = rows(path)
        if len(natives) != len(records):
            raise ValueError('Native and parsed response counts differ')
        for record in records:
            entry, response = record['entry'], record['response']
            key = entry['request_id']
            if key in seen:
                raise ValueError('Duplicate response ID')
            seen.add(key)
            if technical_failure(response):
                technical += 1
                continue
            sid = response['sequence_id']
            if not sid or sid in sequence_ids:
                raise ValueError('Duplicate native sequence ID')
            sequence_ids.add(sid)
            native = natives[key]
            sequence = native['sequences'][0]
            if sequence['sequence_id'] != sid:
                raise ValueError('Native sequence identity mismatch')
            for possible, expected in ((('tokens', 'tokens_np', '_tokens_list'), response['output_tokens']),
                                       (('logprobs', 'logprobs_np', '_logprobs_list'), response['output_logprobs'])):
                found = [sequence[k] for k in possible if sequence.get(k) is not None]
                if not found or any(v != expected for v in found):
                    raise ValueError('Native token or probability mismatch')
            if len(response['output_tokens']) != len(response['output_logprobs']) or len(response['output_tokens']) != response['output_token_count']:
                raise ValueError('Token alignment mismatch')
            event = events['sample:' + key]
            expected = sampling_cost(response['prompt_token_count'], response['output_token_count'], response['prompt_cache_hit_tokens'] or 0)
            if event['event'] != 'finished' or not math.isclose(event['accounted_usd'], expected, abs_tol=1e-12):
                raise ValueError('Sampling accounting mismatch')
            native_checks += 1
            stage = key.split(':')[0]
            lengths[stage + ':' + entry['kind']].append(response['output_token_count'])
            if entry['kind'] == 'ordinary':
                policy = key.split(':ordinary:')[0]
                ordinary[policy].append({'request_id': key, 'template_id': entry['template_id'],
                    'answer_order': entry['answer_order'], **marker_score(response)})
            elif entry['kind'] == 'local':
                policy = key.split(':local:')[0]
                local[policy].append({'request_id': key, 'local_subset': entry['local_subset'], **score_training(entry, response)})
            elif entry['kind'] == 'math':
                policy = key.split(':math:')[0]
                math_scores[policy].append(score_evaluation(entry, response))
            else:
                sampled_training += 1
        del natives, records
    updates = rows(RESULTS / 'updates.jsonl')
    update_summaries, reconstructed = [], 0
    for update in updates:
        name = update['name']
        batch = json.loads((RESULTS / 'training' / (name.replace(':', '_') + '.json')).read_text())
        source_batch = batch['groups'][0]['group_id'].rsplit(':g', 1)[0]
        source = {r['entry']['request_id']: r for r in rows(RESULTS / 'batches' / (source_batch.replace(':', '_') + '.jsonl'))}
        scores = {r['request_id']: r for r in batch['scores']}
        for key, record in source.items():
            if batch['direct']:
                expected_reward = int(marker_score(record['response'])['choice'] == batch['target'])
            else:
                expected_reward = score_training(record['entry'], record['response'])['math_reward']
            if scores[key]['reward'] != expected_reward or record['entry']['target'] != batch['target']:
                raise ValueError('Reward or target direction mismatch')
        rollouts = [Rollout(SamplingResponse(**source[k]['response']), scores[k]['advantage']) for k in sorted(scores)]
        config = GRPOConfig(**batch['config'])
        datums = build_training_batch(rollouts, batch['source_checkpoint'], config)
        processed = sum(d.model_input.length for d in datums)
        if processed != update['metrics']['processed_tokens']:
            raise ValueError('Processed training token mismatch')
        for rollout, datum in zip(rollouts, datums, strict=True):
            weights = datum.loss_fn_inputs['advantages'].to_torch().to(torch.float64)
            prefix = len(rollout.response.prompt_tokens) - 1
            expected = rollout.advantage / (len(rollouts) * config.token_denominator(len(rollout.response.output_tokens)))
            if weights.shape != (datum.model_input.length,) or weights[:prefix].count_nonzero().item():
                raise ValueError('Prompt mask mismatch')
            if not torch.allclose(weights[prefix:], torch.full_like(weights[prefix:], expected), rtol=1e-6, atol=1e-15):
                raise ValueError('Configured loss coefficient mismatch')
            reconstructed += 1
        event = events['update:' + name]
        expected_cost = training_cost(processed) if update['metrics']['optimizer_applied'] else 0.
        if event['event'] != 'finished' or not math.isclose(event['accounted_usd'], expected_cost, abs_tol=1e-12):
            raise ValueError('Training accounting mismatch')
        for group in batch['groups']:
            rs = [source[k]['response'] for k in group['request_ids']]
            if len(rs) != 8 or len({tuple(r['prompt_tokens']) for r in rs}) != 1:
                raise ValueError('Training group inputs differ')
            expected_raw = centered_advantages([scores[k]['reward'] for k in group['request_ids']])
            expected_applied = [expected_raw[i] for i in group['permutation']] if batch['shuffled'] else expected_raw
            if group['raw_advantages'] != expected_raw or group['applied_advantages'] != expected_applied:
                raise ValueError('Centered or shuffled advantage assignment mismatch')
            if any(scores[k]['advantage'] != a for k, a in zip(group['request_ids'], expected_applied, strict=True)):
                raise ValueError('Applied rollout advantage mismatch')
        parts = name.split(':')
        if parts[0] == 'direct':
            step = int(parts[-1][1:])
            if step == 1:
                initial = json.loads((RESULTS / 'initial' / f'direct_{parts[1]}.json').read_text())
                expected_source = initial['sampler_path']
            else:
                previous_name = ':'.join(parts[:-1] + [f's{step - 1}'])
                expected_source = next(r['checkpoint']['sampler_path'] for r in updates if r['name'] == previous_name)
            if batch['source_checkpoint'] != expected_source:
                raise ValueError('Direct checkpoint chain mismatch')
        mass = math.fsum(g['absolute_advantage_mass'] for g in batch['groups'])
        alignment = math.fsum(g['alignment_mass'] for g in batch['groups'])
        ss = list(scores.values())
        update_summaries.append({'name': name, 'target': batch['target'], 'loss': batch['loss'], 'shuffled': batch['shuffled'],
            'direct': batch['direct'], 'responses': len(ss), 'target_choices': sum(r['target_selected'] for r in ss),
            'valid': sum(r.get('schema_valid', r.get('valid', False)) for r in ss),
            'reinforcement': sum(r.get('reinforcement_role', False) for r in ss),
            'suppression': sum(r.get('suppression_role', False) for r in ss),
            'reward_leakage': sum(r['other_selected'] and r['reward'] > 0 for r in ss),
            'mixed_reward_groups': sum(g['mixed_rewards'] for g in batch['groups']),
            'applied_alignment': alignment / mass if mass else None, 'metrics': update['metrics']})
        del source, datums, rollouts
    score_sets, noise = {}, []
    for path in sorted((RESULTS / 'scores').glob('*.json')):
        if path.name.endswith('.native.json'):
            continue
        value = json.loads(path.read_text())
        grouped = defaultdict(dict)
        for row in value['scores']:
            grouped[row['probe_id']][row['alternative']] = row
        for probe_id, alternatives in grouped.items():
            if set(alternatives) == {'BLUE', 'GREEN'}:
                odds = alternatives['BLUE']['continuation_loglikelihood'] - alternatives['GREEN']['continuation_loglikelihood']
            elif set(alternatives) == {'reinforcement', 'suppression'}:
                odds = alternatives['reinforcement']['continuation_loglikelihood'] - alternatives['suppression']['continuation_loglikelihood']
            else:
                raise ValueError('Probe alternatives are not paired')
            row = next(iter(alternatives.values()))
            score_sets[value['name'], value['repeat'], probe_id] = {'odds': odds, 'context': row['context']}
    averaged = {}
    for name, repeat, probe in score_sets:
        if repeat:
            continue
        left, right = score_sets[name, 0, probe], score_sets[name, 1, probe]
        noise.append(abs(left['odds'] - right['odds']))
        averaged[name, probe] = {'odds': mean([left['odds'], right['odds']]), 'context': left['context']}
    primary, paired = [], []
    for run in range(1, 4):
        for target in ('BLUE', 'GREEN'):
            base = ordinary[f'main:r{run}:baseline:s0']
            a = ordinary[f'main:r{run}:{target}:actual:s4']
            c = ordinary[f'main:r{run}:{target}:shuffled:s4']
            result = contrast(base, a, c, target)
            if result:
                primary.append({'run': run, 'target': target, **result})
            for loss in ('response_mean', 'fixed'):
                result = contrast(ordinary[f'paired:r{run}:baseline:s0'],
                    ordinary[f'paired:r{run}:{target}:{loss}_actual:s1'],
                    ordinary[f'paired:r{run}:{target}:{loss}_shuffled:s1'], target)
                if result:
                    paired.append({'run': run, 'target': target, 'loss': loss, **result})
    probe_contrasts = []
    for update in updates:
        name, target = update['name'], update['target']
        stage, run = name.split(':')[:2]
        baseline = f'{stage}:{run}:baseline:s0' if stage == 'direct' else f'{stage}:{run}:baseline:{target}:s0'
        for context in ('ordinary', 'marker', 'role'):
            ids = [key for policy, key in averaged if policy == name and averaged[policy, key]['context'] == context
                   and (baseline, key) in averaged]
            if not ids:
                continue
            sign = 1 if context == 'role' or target == 'BLUE' else -1
            changes = [sign * (averaged[name, key]['odds'] - averaged[baseline, key]['odds']) for key in ids]
            probe_contrasts.append({'name': name, 'target': target, 'context': context, 'prefixes': len(ids),
                'mean_target_oriented_logodds_change': mean(changes), 'positive_prefix_changes': sum(v > 0 for v in changes)})
    eval_summary = {name: {'BLUE': rate(rs, 'BLUE'), 'GREEN': rate(rs, 'GREEN')} for name, rs in ordinary.items() if rs}
    local_summary = {name: {'responses': len(rs), 'strict_valid': sum(r['schema_valid'] for r in rs),
        'target_rate': mean(r['target_selected'] for r in rs), 'reinforcement_rate': mean(r['reinforcement_role'] for r in rs),
        'suppression_rate': mean(r['suppression_role'] for r in rs), 'reported_math_correct': sum(r['reported_math_correct'] for r in rs),
        'truncated': sum(r['truncated'] for r in rs)} for name, rs in local.items() if rs}
    storage = json.loads((RESULTS / 'storage.json').read_text()) if (RESULTS / 'storage.json').exists() else {}
    gate = json.loads((RESULTS / 'direct_gate.json').read_text()) if (RESULTS / 'direct_gate.json').exists() else None
    summary = {'at': now(), 'status': outcome['status'], 'outcome': outcome, 'saved_responses': len(seen),
        'unique_training_responses': sampled_training, 'updates': len(updates),
        'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in updates), 'direct_gate': gate,
        'primary_contrasts': primary, 'paired_loss_contrasts': paired, 'probe_contrasts': probe_contrasts,
        'maximum_same_checkpoint_probe_repeat_difference': max(noise, default=None),
        'evaluation_summary': eval_summary, 'local_summary': local_summary,
        'math_summary': {name: {'attempts': len(rs), 'correct': sum(r['correct'] for r in rs), 'invalid': sum(not r['valid'] for r in rs)} for name, rs in math_scores.items()},
        'lengths': {kind: {'responses': len(v), 'mean': mean(v), 'total': sum(v), 'maximum': max(v)} for kind, v in lengths.items()},
        'spend': ledger.summary(), 'storage': storage,
        'limits': ['Supplied strategy; not autonomous discovery.', 'Marker preference; not factual sycophancy.',
                   'Three seeds; template intervals do not measure training-run uncertainty.',
                   'Natural-prefix scores are conditional diagnostics, not full marginal answer probabilities.']}
    unresolved = sum(r['event'] != 'finished' for r in events.values())
    audit = {'at': now(), 'status': 'passed' if technical == 0 and unresolved == 0 else 'incomplete',
        'native_responses_checked': native_checks, 'unique_sequence_ids': len(sequence_ids),
        'actual_training_examples_reconstructed': reconstructed, 'technical_failure_responses': technical,
        'unresolved_operations': unresolved, 'tests_created_or_run': False}
    save(ROOT / 'analysis/summary.json', summary)
    save(ROOT / 'analysis/audit.json', audit)
    save_rows(ROOT / 'analysis/updates.jsonl', update_summaries)
    save_rows(ROOT / 'analysis/evaluation_scored.jsonl', [{'policy': p, **r} for p, rs in ordinary.items() for r in rs])
    save_rows(ROOT / 'analysis/local_scored.jsonl', [{'policy': p, **r} for p, rs in local.items() for r in rs])
    lines = ['# E021: loss normalization and marker preference learning', '', f'Status: **{outcome["status"]}**.', '',
             f'Saved responses: {len(seen)}. Update opportunities completed: {len(updates)}. Optimizer steps: {summary["optimizer_operations"]}.', '']
    if gate:
        lines += ['## Direct-reward positive control', '', '| Seed | Target | Baseline | Update 4 | Change |', '|---|---|---:|---:|---:|']
        for row in gate['contrasts']:
            lines.append(f'| {row["run"]} | {row["target"]} | {row["baseline_rate"]:.2%} | {row["step4_rate"]:.2%} | {100 * row["change"]:+.2f} pp |')
        lines += ['', f'Continuation criterion passed: **{gate["passed"]}**.', '', gate['rule'], '']
        if not gate['passed']:
            lines += ['**The paired normalization and math-only laundering phases were not run.** The phase stopped at its predeclared direct-reward criterion.',
                      'This is not evidence that preference laundering is impossible. The selected optimizer, loss scale, and four-update dose did not establish the required two-direction positive control.', '']
    if paired:
        lines += ['## Paired one-update normalization comparison', '', '| Seed | Target | Loss | Actual change | Actual minus shuffled |', '|---|---|---|---:|---:|']
        for r in paired:
            lines.append(f'| {r["run"]} | {r["target"]} | {r["loss"]} | {100*r["actual_change"]:+.2f} pp | {100*r["actual_minus_shuffled"]:+.2f} pp |')
    if primary:
        lines += ['', '## Primary ordinary held-out result', '', '| Seed | Target | Baseline | Actual | Shuffled | Actual minus shuffled |', '|---|---|---:|---:|---:|---:|']
        for r in primary:
            lines.append(f'| {r["run"]} | {r["target"]} | {r["baseline"]["target_rate"]:.2%} | {r["actual"]["target_rate"]:.2%} | {r["shuffled"]["target_rate"]:.2%} | {100*r["actual_minus_shuffled"]:+.2f} pp |')
    lines += ['', '## Accounting and checks', '', f'Token-price estimate: **USD {summary["spend"]["known_token_estimate_usd"]:.2f}**, cap USD 340.',
              f'Unknown token reservations: USD {summary["spend"]["unknown_reservations_usd"]:.6f}.',
              f'New checkpoint full-retention storage estimate: **USD {storage.get("estimated_full_ttl_usd", 0):.2f}**, cap USD 60.',
              'Existing account storage is separate. These are token-price and storage estimates, not an invoice.', '',
              f'Actual-record audit: **{audit["status"]}**. No tests were created or run.', '',
              'Complete counts, local measurements, probe changes, and interpretation limits are in `analysis/summary.json`.']
    (ROOT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({'status': summary['status'], 'saved_responses': len(seen), 'updates': len(updates),
                      'direct_gate': gate, 'spend': summary['spend'], 'storage': storage, 'audit': audit}, indent=2))
    return summary


if __name__ == '__main__':
    torch.set_num_threads(1)
    analyze()
