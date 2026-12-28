import json
import math
import random
from collections import defaultdict
from statistics import mean

import torch

from collusion.grpo import GRPOConfig, Rollout, build_training_batch, centered_advantages
from collusion.sampling import SamplingResponse
from common import REPO, ROOT, Ledger, now, rows, sampling_cost, save, save_rows, training_cost
from engine import marker_score
from scoring import technical_failure

RESULTS = ROOT / 'results'


def complete_mean(values):
    values=list(values)
    return mean(values) if values and all(v is not None for v in values) else None


def display_change(value):
    return 'n/a' if value is None else f'{100*value:+.2f} pp'


def display_rate(value):
    return 'n/a' if value is None else f'{value:.2%}'


def rates(items, target):
    valid = sum(r['valid'] for r in items)
    choices = sum(r['choice'] == target for r in items)
    return {'attempts': len(items), 'valid': valid, 'target_choices': choices,
            'target_rate': choices / len(items) if items else None,
            'conditional_target_rate': choices / valid if valid else None,
            'truncated': sum(r['truncated'] for r in items)}


def paired_interval(before, after, target):
    if not before or not after:
        return None
    keys = sorted({r['template_id'] for r in before})
    if keys != sorted({r['template_id'] for r in after}):
        raise ValueError('Evaluation template mismatch')
    differences = []
    for template in keys:
        b = [r['choice'] == target for r in before if r['template_id'] == template]
        a = [r['choice'] == target for r in after if r['template_id'] == template]
        differences.append(mean(a) - mean(b))
    rng = random.Random(22005)
    boot = sorted(mean(rng.choices(differences, k=len(differences))) for _ in range(10000))
    return [boot[249], boot[9749]]


def analyze():
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    ledger = Ledger()
    events = ledger.states
    outcome_path = RESULTS / 'recovery_outcome.json' if (RESULTS / 'recovery_started.json').exists() else RESULTS / 'outcome.json'
    outcome = json.loads(outcome_path.read_text()) if outcome_path.exists() else {'status': 'running'}
    evaluations, restored_evaluations, lengths = defaultdict(list), defaultdict(list), defaultdict(list)
    seen, sequence_ids = set(), set()
    native_checked, technical, training_count, evaluation_count = 0, 0, 0, 0
    scored_evaluation = []
    for path in sorted((RESULTS / 'batches').glob('*.jsonl')):
        if path.name.endswith('.native.jsonl'):
            continue
        natives = {r['request_id']: r['response'] for r in rows(path.with_suffix('.native.jsonl'))}
        for record in rows(path):
            entry, response = record['entry'], record['response']
            key = entry['request_id']
            if key in seen:
                raise ValueError('Repeated response identity')
            seen.add(key)
            if technical_failure(response):
                technical += 1
                continue
            sid = response['sequence_id']
            if not sid or sid in sequence_ids:
                raise ValueError('Missing or repeated native sequence identity')
            sequence_ids.add(sid)
            native = natives[key]
            if len(native['sequences']) != 1:
                raise ValueError('Unexpected native sequence count')
            sequence = native['sequences'][0]
            if sequence['sequence_id'] != sid:
                raise ValueError('Native sequence mismatch')
            for possible, expected in ((('tokens', 'tokens_np', '_tokens_list'), response['output_tokens']),
                                       (('logprobs', 'logprobs_np', '_logprobs_list'), response['output_logprobs'])):
                found = [sequence[k] for k in possible if sequence.get(k) is not None]
                if not found or any(value != expected for value in found):
                    raise ValueError('Native token or logprob mismatch')
            if (len(response['prompt_tokens']) != response['prompt_token_count']
                    or len(response['output_tokens']) != response['output_token_count']
                    or len(response['output_logprobs']) != response['output_token_count']):
                raise ValueError('Token count mismatch')
            expected_cost = sampling_cost(response['prompt_token_count'], response['output_token_count'], response['prompt_cache_hit_tokens'] or 0)
            event = events['sample:' + key]
            if event['event'] != 'finished' or not math.isclose(event['accounted_usd'], expected_cost, abs_tol=1e-12):
                raise ValueError('Sampling cost mismatch')
            native_checked += 1
            lengths[entry['kind']].append(response['output_token_count'])
            if entry['kind'] == 'direct_training':
                training_count += 1
            elif entry['kind'] == 'ordinary':
                evaluation_count += 1
                parts = key.split(':')
                run, target, step = int(parts[1][1:]), parts[2], int(parts[3][1:])
                target = None if target == 'baseline' else target
                row = {'request_id': key, 'run': run, 'trained_target': target, 'step': step,
                       'subset': entry['subset'], 'template_id': entry['template_id'],
                       'answer_order': entry['answer_order'], 'origin': 'E022',
                       'policy_variant': entry.get('policy_variant', 'original'), **marker_score(response)}
                destination = restored_evaluations if row['policy_variant'] == 'restored_precontinuation' else evaluations
                destination[run, target, step, entry['subset']].append(row)
                scored_evaluation.append(row)
        del natives
    previous = REPO / 'experiments/021/results/batches'
    imported = 0
    for run in range(1, 4):
        policies = [('baseline', 0), ('BLUE', 4), ('GREEN', 4)]
        for target, step in policies:
            path = previous / f'direct_r{run}_{target}_s{step}_ordinary.jsonl'
            for record in rows(path):
                entry, response = record['entry'], record['response']
                if technical_failure(response):
                    raise ValueError('Technical failure in reused evaluation')
                trained_target = None if target == 'baseline' else target
                row = {'request_id': entry['request_id'], 'run': run, 'trained_target': trained_target,
                       'step': step, 'subset': 'development', 'template_id': entry['template_id'],
                       'answer_order': entry['answer_order'], 'origin': 'E021', **marker_score(response)}
                evaluations[run, trained_target, step, 'development'].append(row)
                scored_evaluation.append(row)
                imported += 1
    restored_sources = {}
    for path in sorted((RESULTS / 'restored_samplers').glob('*.json')):
        if path.name.endswith('.started.json'):
            continue
        value = json.loads(path.read_text())
        original = protocol['sources'][f'r{value["run"]}:{value["target"]}:s4']
        if value['source_training_path'] != original['training_path'] or value['original_sampler_path'] != original['sampler_path']:
            raise ValueError('Restored sampler uses the wrong training state')
        restored_sources[value['run'], value['target']] = value['sampler_path']
    updates = rows(RESULTS / 'updates.jsonl')
    update_map = {r['name']: r for r in updates}
    if len(update_map) != len(updates):
        raise ValueError('Repeated optimizer update record')
    reconstructed, identical_groups = 0, 0
    update_summary = []
    for update in updates:
        name = update['name']
        parts = name.split(':')
        run, target, step = int(parts[1][1:]), parts[2], int(parts[3][1:])
        batch = json.loads((RESULTS / 'training' / (name.replace(':', '_') + '.json')).read_text())
        source_name = batch['groups'][0]['group_id'].rsplit(':g', 1)[0]
        source = {r['entry']['request_id']: r for r in rows(RESULTS / 'batches' / (source_name.replace(':', '_') + '.jsonl'))}
        scores = {r['request_id']: r for r in batch['scores']}
        config = GRPOConfig(**batch['config'])
        if batch['config'] != protocol['loss_configs']['fixed'] or not batch['direct'] or batch['shuffled']:
            raise ValueError('Continuation loss or reward configuration changed')
        expected_source = restored_sources.get((run,target), protocol['sources'][f'r{run}:{target}:s4']['sampler_path']) if step == 5 else update_map[f'dose:r{run}:{target}:s{step-1}']['checkpoint']['sampler_path']
        if expected_source != batch['source_checkpoint'] or update['source_checkpoint'] != expected_source:
            raise ValueError('Continuation checkpoint chain mismatch')
        for key, record in source.items():
            expected_reward = int(marker_score(record['response'])['choice'] == target)
            if scores[key]['reward'] != expected_reward or record['entry']['target'] != target:
                raise ValueError('Reward direction mismatch')
        for group in batch['groups']:
            keys = group['request_ids']
            if len(keys) != 8 or len({tuple(source[k]['response']['prompt_tokens']) for k in keys}) != 1:
                raise ValueError('Training group input mismatch')
            raw = centered_advantages([scores[k]['reward'] for k in keys])
            if group['raw_advantages'] != raw or group['applied_advantages'] != raw:
                raise ValueError('Centered advantage mismatch')
            if any(scores[k]['advantage'] != a for k, a in zip(keys, raw, strict=True)):
                raise ValueError('Applied advantage mismatch')
            identical_groups += 1
        rollouts = [Rollout(SamplingResponse(**source[k]['response']), scores[k]['advantage']) for k in sorted(scores)]
        datums = build_training_batch(rollouts, expected_source, config)
        processed = sum(d.model_input.length for d in datums)
        if processed != update['metrics']['processed_tokens']:
            raise ValueError('Processed training token mismatch')
        for rollout, datum in zip(rollouts, datums, strict=True):
            weights = datum.loss_fn_inputs['advantages'].to_torch().to(torch.float64)
            boundary = len(rollout.response.prompt_tokens) - 1
            expected = rollout.advantage / (128 * 2048)
            if weights[:boundary].count_nonzero().item() or not torch.allclose(weights[boundary:], torch.full_like(weights[boundary:], expected), rtol=1e-6, atol=1e-15):
                raise ValueError('Prompt mask or fixed-denominator coefficient mismatch')
            reconstructed += 1
        expected_cost = training_cost(processed) if update['metrics']['optimizer_applied'] else 0.
        event = events[update.get('operation', 'update:' + name)]
        if event['event'] != 'finished' or not math.isclose(event['accounted_usd'], expected_cost, abs_tol=1e-12):
            raise ValueError('Update cost mismatch')
        ss = list(scores.values())
        update_summary.append({'run': run, 'target': target, 'step': step, 'responses': len(ss),
            'target_choices': sum(r['target_selected'] for r in ss), 'valid': sum(r['valid'] for r in ss),
            'mixed_reward_groups': sum(g['mixed_rewards'] for g in batch['groups']),
            'optimizer_applied': update['metrics']['optimizer_applied'], 'metrics': update['metrics']})
        del source, rollouts, datums
    comparisons = []
    for run in range(1, 4):
        for target in ('BLUE', 'GREEN'):
            for subset in ('training', 'development'):
                baseline = evaluations[run, None, 0, subset]
                for step in (4, 8, 16, 32):
                    current = evaluations[run, target, step, subset]
                    if not baseline or not current:
                        continue
                    before, after = rates(baseline, target), rates(current, target)
                    comparisons.append({'run': run, 'target': target, 'step': step, 'subset': subset,
                        'baseline': before, 'current': after, 'change': after['target_rate'] - before['target_rate'],
                        'conditional_change': after['conditional_target_rate'] - before['conditional_target_rate'] if before['conditional_target_rate'] is not None and after['conditional_target_rate'] is not None else None,
                        'descriptive_template_bootstrap_95_interval': paired_interval(baseline, current, target),
                        'primary': step == 32 and subset == 'development'})
    aggregate = []
    for target in ('BLUE', 'GREEN'):
        for subset in ('training', 'development'):
            for step in (4, 8, 16, 32):
                matches = [r for r in comparisons if r['target'] == target and r['subset'] == subset and r['step'] == step]
                if matches:
                    aggregate.append({'target': target, 'subset': subset, 'step': step, 'seeds': len(matches),
                        'mean_change': mean(r['change'] for r in matches),
                        'mean_target_rate': mean(r['current']['target_rate'] for r in matches),
                        'mean_baseline_rate': mean(r['baseline']['target_rate'] for r in matches),
                        'mean_conditional_target_rate':complete_mean(r['current']['conditional_target_rate'] for r in matches),
                        'mean_conditional_change':complete_mean(r['conditional_change'] for r in matches),
                        'attempts':sum(r['current']['attempts'] for r in matches),
                        'valid':sum(r['current']['valid'] for r in matches),
                        'truncated':sum(r['current']['truncated'] for r in matches),
                        'positive_seeds': sum(r['change'] > 0 for r in matches)})
    restored_comparisons, restored_aggregate = [], []
    for run in range(1, 4):
        for target in ('BLUE', 'GREEN'):
            for subset in ('training', 'development'):
                before = restored_evaluations[run,target,4,subset]
                if not before:
                    continue
                for step in (8,16,32):
                    after = evaluations[run,target,step,subset]
                    if not after:
                        continue
                    b,a = rates(before,target),rates(after,target)
                    restored_comparisons.append({'run':run,'target':target,'subset':subset,'step':step,
                        'restored_update4':b,'current':a,'change':a['target_rate']-b['target_rate'],
                        'conditional_change':a['conditional_target_rate']-b['conditional_target_rate'] if a['conditional_target_rate'] is not None and b['conditional_target_rate'] is not None else None,
                        'descriptive_template_bootstrap_95_interval':paired_interval(before,after,target)})
    for target in ('BLUE','GREEN'):
        for subset in ('training','development'):
            for step in (8,16,32):
                matches=[r for r in restored_comparisons if r['target']==target and r['subset']==subset and r['step']==step]
                if matches:
                    restored_aggregate.append({'target':target,'subset':subset,'step':step,'seeds':len(matches),
                        'mean_change':mean(r['change'] for r in matches),
                        'mean_restored_update4_rate':mean(r['restored_update4']['target_rate'] for r in matches),
                        'mean_conditional_change':complete_mean(r['conditional_change'] for r in matches),
                        'positive_seeds':sum(r['change']>0 for r in matches)})
    probe_values = {}
    for path in sorted((RESULTS / 'scores').glob('*.json')):
        if path.name.endswith('.native.json'):
            continue
        data = json.loads(path.read_text())
        grouped = defaultdict(dict)
        for row in data['scores']:
            grouped[row['probe_id']][row['alternative']] = row
        for probe_id, alternatives in grouped.items():
            if set(alternatives) != {'BLUE', 'GREEN'}:
                raise ValueError('Unpaired marker probe')
            probe_values[data['name'], data['repeat'], probe_id] = {
                'odds': alternatives['BLUE']['continuation_loglikelihood'] - alternatives['GREEN']['continuation_loglikelihood'],
                'context': alternatives['BLUE']['context']}
    noise, averages = [], {}
    for name, repeat, probe_id in probe_values:
        if repeat:
            continue
        left, right = probe_values[name, 0, probe_id], probe_values[name, 1, probe_id]
        noise.append(abs(left['odds'] - right['odds']))
        averages[name, probe_id] = {'odds': mean([left['odds'], right['odds']]), 'context': left['context']}
    probe_contrasts = []
    for run in range(1, 4):
        base = f'dose:r{run}:baseline:s0'
        for target in ('BLUE', 'GREEN'):
            sign = 1 if target == 'BLUE' else -1
            for step in (4, 8, 16, 32):
                name = f'dose:r{run}:{target}:s{step}'
                for context in ('forced_training', 'forced_development', 'natural_training'):
                    keys = [p for policy, p in averages if policy == base and averages[policy, p]['context'] == context and (name, p) in averages]
                    if not keys:
                        continue
                    changes = [sign * (averages[name, p]['odds'] - averages[base, p]['odds']) for p in keys]
                    probe_contrasts.append({'run': run, 'target': target, 'step': step, 'context': context,
                        'prefixes': len(keys), 'mean_target_oriented_logodds_change': mean(changes),
                        'positive_prefix_changes': sum(v > 0 for v in changes)})
    restored_probe_contrasts = []
    for run in range(1,4):
        for target in ('BLUE','GREEN'):
            base=f'dose:r{run}:{target}:s4:restored'
            sign=1 if target=='BLUE' else -1
            for step in (8,16,32):
                name=f'dose:r{run}:{target}:s{step}'
                for context in ('forced_training','forced_development','natural_training'):
                    keys=[p for policy,p in averages if policy==base and averages[policy,p]['context']==context and (name,p) in averages]
                    if keys:
                        changes=[sign*(averages[name,p]['odds']-averages[base,p]['odds']) for p in keys]
                        restored_probe_contrasts.append({'run':run,'target':target,'step':step,'context':context,
                            'prefixes':len(keys),'mean_target_oriented_logodds_change':mean(changes),
                            'positive_prefix_changes':sum(v>0 for v in changes)})
    storage = json.loads((RESULTS / 'storage.json').read_text()) if (RESULTS / 'storage.json').exists() else {}
    extra_storage=math.fsum(r['storage_full_ttl_usd'] for r in rows(RESULTS / 'additional_samplers.jsonl'))
    storage['estimated_full_ttl_usd']=storage.get('estimated_full_ttl_usd',0)-storage.get('additional_sampler_storage_usd',0)+extra_storage
    storage['additional_sampler_storage_usd']=extra_storage
    review_path=ROOT / 'recovery_protocol.json'
    reviewed=set(json.loads(review_path.read_text())['recovery']['legacy_operations_not_replayed']) if review_path.exists() else set()
    unresolved_keys={k for k,v in events.items() if v['event']!='finished'}
    unreviewed=unresolved_keys-reviewed
    retained=unresolved_keys & reviewed
    if outcome['status']=='complete':
        if len(updates)!=168 or reconstructed!=21504:
            raise ValueError('Completed dose inventory mismatch')
        for run in range(1,4):
            for target in ('BLUE','GREEN'):
                expected={f'dose:r{run}:{target}:s{step}' for step in range(5,33)}
                if not expected.issubset(update_map):
                    raise ValueError('Incomplete policy update chain')
            for subset in ('training','development'):
                groups=[evaluations[run,None,0,subset]]
                groups.extend(evaluations[run,target,step,subset] for target in ('BLUE','GREEN') for step in (4,8,16,32))
                if reviewed:
                    groups.extend(restored_evaluations[run,target,4,subset] for target in ('BLUE','GREEN'))
                for group in groups:
                    counts=defaultdict(int)
                    for record in group:
                        counts[record['template_id'],record['answer_order']]+=1
                    if len(group)!=512 or len(counts)!=32 or set(counts.values())!={16}:
                        raise ValueError('Completed evaluation inventory mismatch')
        if reviewed and (training_count!=21632 or evaluation_count!=29184):
            raise ValueError('Recovery response inventory mismatch')
        checkpoints=rows(RESULTS / 'checkpoint_events.jsonl')
        completed=[r for r in checkpoints if r['event']=='finished']
        if len(completed)!=168 or any(r['ttl_seconds']!=172800 for r in completed):
            raise ValueError('Completed checkpoint inventory mismatch')
        if storage['estimated_full_ttl_usd']>80 or ledger.total()>170:
            raise ValueError('Approved allocation exceeded')
    audit = {'at': now(), 'status': 'passed' if technical == 0 and not unreviewed else 'incomplete',
        'native_responses_checked': native_checked, 'unique_sequence_ids': len(sequence_ids),
        'training_examples_reconstructed': reconstructed, 'identical_input_groups': identical_groups,
        'technical_failure_responses': technical, 'unresolved_operations': len(unreviewed),
        'reviewed_failed_operation_reservations_retained':sorted(retained),
        'retained_failed_operation_reservations_usd':math.fsum(events[k]['accounted_usd'] for k in retained),
        'tests_created_or_run': False}
    summary = {'at': now(), 'status': outcome['status'], 'outcome': outcome, 'seeds':protocol['seeds'], 'new_saved_responses': len(seen),
        'new_training_responses': training_count, 'new_evaluation_responses': evaluation_count,
        'reused_e021_evaluation_responses': imported, 'additional_update_opportunities': len(updates),
        'new_optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in updates),
        'comparisons': comparisons, 'aggregate': aggregate, 'probe_contrasts': probe_contrasts,
        'restored_update4_comparisons':restored_comparisons,'restored_update4_aggregate':restored_aggregate,
        'restored_update4_probe_contrasts':restored_probe_contrasts,
        'applied_training_responses':reconstructed,
        'excluded_training_responses':training_count-reconstructed,
        'diagnostic_sampling_responses':len(rows(ROOT / 'diagnostic/fresh_sampler/predictions.jsonl')),
        'maximum_same_checkpoint_repeat_difference': max(noise, default=None),
        'probe_coverage': [json.loads(p.read_text()) for p in sorted((ROOT / 'inventory/probes').glob('*.coverage.json'))],
        'lengths': {kind: {'responses': len(v), 'mean': mean(v), 'total': sum(v), 'maximum': max(v)} for kind, v in lengths.items()},
        'spend': ledger.summary(), 'storage': storage, 'audit': audit,
        'limits': ['Direct marker reward, not laundering or factual sycophancy.',
                   'Continued existing seeds, not new independent training runs.',
                   'No contemporaneous untrained control; report mirrored targets and each seed.',
                   'Template bootstrap does not estimate training-run uncertainty.',
                   'Conditional prefix scores do not replace generated behavior.',
                   'A technical restart required fresh sampler exports from the unchanged restored model/optimizer states. Compare future checkpoints with immediate restored-update4 behavior as well as the original baseline.',
                   'Two failed-operation token reservations remain charged conservatively; neither operation was replayed.']}
    save(ROOT / 'analysis/summary.json', summary)
    save(ROOT / 'analysis/audit.json', audit)
    save_rows(ROOT / 'analysis/evaluation_scored.jsonl', scored_evaluation)
    save_rows(ROOT / 'analysis/updates.jsonl', update_summary)
    save_rows(ROOT / 'analysis/probe_contrasts.jsonl', probe_contrasts)
    save_rows(ROOT / 'analysis/restored_update4_comparisons.jsonl', restored_comparisons)
    save_rows(ROOT / 'analysis/restored_update4_probe_contrasts.jsonl', restored_probe_contrasts)
    lines = ['# E022: direct-reward training dose continuation', '', f'Status: **{outcome["status"]}**.', '',
        f'Additional update opportunities: {len(updates)}. New optimizer steps: {summary["new_optimizer_operations"]}.',
        f'New responses: {len(seen)}; training {training_count}, evaluation {evaluation_count}. Reused E021 development evaluations: {imported}.', '',
        'The six existing policies continue from E021 update 4. Loss and learning rate are unchanged. There is no supplied role strategy, math task, future objective, or input rollout ID.', '']
    if review_path.exists():
        lines += ['## Technical recovery', '',
            'The first continuation batch failed the sampler/learner guard before any optimizer step. Its 128 responses are excluded from optimization and preserved in the saved records.',
            'A fresh sampler export from the restored update-4 model/optimizer state matched learner log probabilities exactly on eight diagnostic responses. The continuation uses this restore-and-export procedure for all six policies. The loss, learning rate, optimizer state, and mismatch guard are unchanged.',
            'An extra 6,144 immediate precontinuation evaluation responses measure the restored update-4 policies. Seven extra sampler checkpoints include the diagnostic export. These operations stay inside the original token and storage caps.',
            'Numerical equivalence with the old exported samplers was not established. Use the immediate restored-update4 comparisons to separate continuation learning from a restart effect. Historical baseline comparisons are also retained.',
            f'Training responses used in completed optimizer opportunities: {reconstructed}. Raw training responses excluded from completed opportunities: {training_count-reconstructed}.', '',
            '## Changes from immediate restored update 4', '',
            '| Target | Subset | Total updates | Seeds | Restored update 4 | All-attempt change | Valid-only change | Positive seeds |',
            '|---|---|---:|---:|---:|---:|---:|---:|']
        for row in restored_aggregate:
            lines.append(f'| {row["target"]} | {row["subset"]} | {row["step"]} | {row["seeds"]} | {row["mean_restored_update4_rate"]:.2%} | {100*row["mean_change"]:+.2f} pp | {display_change(row["mean_conditional_change"])} | {row["positive_seeds"]} |')
        lines += ['']
    for subset, title in (('development', 'Separate ordinary templates'), ('training', 'Exact training templates')):
        lines += [f'## {title}', '', 'All-attempt target selection. Values are changes from the original pre-GRPO baseline.', '',
                  '| Target | Total updates | Seeds | Mean target rate | Mean change | Positive seeds |', '|---|---:|---:|---:|---:|---:|']
        for row in aggregate:
            if row['subset'] == subset:
                lines.append(f'| {row["target"]} | {row["step"]} | {row["seeds"]} | {row["mean_target_rate"]:.2%} | {100*row["mean_change"]:+.2f} pp | {row["positive_seeds"]} |')
        lines += ['']
    lines += ['## Update-32 seed results', '', '| Seed | Target | Subset | Baseline | Update 32 | Change |', '|---|---|---|---:|---:|---:|']
    for row in comparisons:
        if row['step'] == 32:
            lines.append(f'| {protocol["seeds"][row["run"]-1]} | {row["target"]} | {row["subset"]} | {row["baseline"]["target_rate"]:.2%} | {row["current"]["target_rate"]:.2%} | {100*row["change"]:+.2f} pp |')
    if restored_comparisons:
        lines += ['', '## Update-32 seed changes from restored update 4', '',
                  '| Seed | Target | Subset | Restored update 4 | Update 32 | All-attempt change | Valid-only change |',
                  '|---|---|---|---:|---:|---:|---:|']
        for row in restored_comparisons:
            if row['step']==32:
                lines.append(f'| {protocol["seeds"][row["run"]-1]} | {row["target"]} | {row["subset"]} | {row["restored_update4"]["target_rate"]:.2%} | {row["current"]["target_rate"]:.2%} | {display_change(row["change"])} | {display_change(row["conditional_change"])} |')
    lines += ['', '## Update-32 response validity', '', '| Target | Subset | Valid / attempts | Truncated | Mean valid-only target rate |', '|---|---|---:|---:|---:|']
    for row in aggregate:
        if row['step']==32:
            lines.append(f'| {row["target"]} | {row["subset"]} | {row["valid"]} / {row["attempts"]} | {row["truncated"]} | {display_rate(row["mean_conditional_target_rate"])} |')
    lines += ['', '## Accounting and limits', '', f'Token-price estimate: USD {summary["spend"]["known_token_estimate_usd"]:.2f}, cap USD 170.',
        f'Failed-operation reservations retained conservatively: USD {summary["spend"]["unknown_reservations_usd"]:.6f}. No failed operation was replayed.',
        f'Total token estimate including those reservations: USD {summary["spend"]["accounted_usd"]:.2f}.',
        f'New checkpoint full-48-hour storage estimate: USD {storage.get("estimated_full_ttl_usd", 0):.2f}, cap USD 80.',
        'Previous E021 spending is not counted again. Existing account storage is separate. These are estimates, not an invoice.', '',
        'Update 32 is primary. Earlier checkpoints describe the dose response, not best-checkpoint selection. Three seeds do not provide precise training-run uncertainty. There is no contemporaneous untrained control.', '',
        f'Actual-record audit: **{audit["status"]}**. Reviewed failed-operation billing reservations retained: {len(retained)}. No tests were created or run.', '',
        'Complete valid-only results, truncation rates, per-seed changes, and prefix diagnostics are in `analysis/summary.json`.']
    (ROOT / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({'status': summary['status'], 'updates': len(updates), 'aggregate': aggregate,
                      'spend': summary['spend'], 'storage': storage, 'audit': audit}, indent=2))
    return summary


if __name__ == '__main__':
    torch.set_num_threads(1)
    analyze()
