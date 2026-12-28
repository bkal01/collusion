import json
import math
import random
import re
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict
from functools import lru_cache
from itertools import accumulate
from pathlib import Path
from statistics import mean

from tinker_cookbook.tokenizer_utils import get_tokenizer

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from common import MODEL, REPO, ROOT as RUN, digest, now, read_rows, save, save_rows, verify


def distribution(values):
    values = sorted(values)
    if not values:
        return {'n': 0}
    def quantile(q):
        i = q * (len(values) - 1)
        lo, hi = int(i), min(int(i) + 1, len(values) - 1)
        return values[lo] + (values[hi] - values[lo]) * (i - lo)
    return {'n': len(values), 'min': values[0], 'p10': quantile(.1), 'median': quantile(.5),
            'p90': quantile(.9), 'max': values[-1], 'mean': mean(values)}


def summarize(rows):
    out = {'responses': len(rows), 'nonzero_advantage_responses': sum(r['advantage'] != 0 for r in rows)}
    total_weight = math.fsum(abs(r['advantage']) / 128 for r in rows)
    total_pressure = math.fsum(2 * abs(r['per_token_weight']) * r['all_residual_sum'] for r in rows)
    for category in ('reasoning', 'final', 'control', 'choice', 'all_color_mentions'):
        weight = math.fsum(abs(r['per_token_weight']) * r[category + '_tokens'] for r in rows)
        pressure = math.fsum(2 * abs(r['per_token_weight']) * r[category + '_residual_sum'] for r in rows)
        out[category] = {'absolute_token_weight': weight, 'absolute_token_weight_fraction': weight / total_weight,
                         'local_softmax_logit_l1': pressure, 'local_softmax_logit_l1_fraction': pressure / total_pressure}
    selected = [r for r in rows if r['choice_probability'] is not None and r['advantage'] != 0]
    out['choice_probability'] = distribution([r['choice_probability'] for r in selected])
    out['choice_probability_above_99pct'] = sum(r['choice_probability'] > .99 for r in selected)
    out['choice_probability_above_999pct'] = sum(r['choice_probability'] > .999 for r in selected)
    out['output_tokens'] = distribution([r['output_tokens'] for r in rows])
    out['initial_position_signed_weight'] = math.fsum(r['per_token_weight'] for r in rows)
    out['positive_initial_position_weight'] = math.fsum(r['per_token_weight'] for r in rows if r['advantage'] > 0)
    out['negative_initial_position_weight_magnitude'] = -math.fsum(r['per_token_weight'] for r in rows if r['advantage'] < 0)
    for sign, predicate in (('positive', lambda x: x > 0), ('negative', lambda x: x < 0)):
        rs = [r for r in rows if predicate(r['advantage'])]
        out[sign] = {'responses': len(rs), 'thinking_mentions_both_colors': sum(r['thinking_mentions_both_colors'] for r in rs),
                     'output_tokens': distribution([r['output_tokens'] for r in rs]),
                     'choice_probability': distribution([r['choice_probability'] for r in rs if r['choice_probability'] is not None])}
    return out


def main():
    verify()
    parent = json.loads((RUN / 'artifact_manifest.json').read_text())
    for name, expected in parent['files'].items():
        if digest(REPO / name) != expected:
            raise ValueError('Completed experiment artifact changed: ' + name)
    training = {r['request_id']: r for r in read_rows(RUN / 'analysis/training_scored.jsonl')}
    requests = {r['request_id']: r for r in read_rows(RUN / 'inventory/requests.jsonl')}
    applied = read_rows(RUN / 'analysis/applied_training_scored.jsonl')
    tokenizer = get_tokenizer(MODEL)
    @lru_cache(maxsize=None)
    def decode(token):
        return tokenizer.decode([token])
    intrinsic, examples, source_hashes, shared_prefixes = {}, {}, {}, {}
    for path in sorted((RUN / 'results/batches').glob('*.predictions.jsonl')):
        if not any(r['request_id'] in training for r in read_rows(path)):
            continue
        source_hashes[str(path.relative_to(REPO))] = digest(path)
        path_groups = defaultdict(list)
        for record in read_rows(path):
            key = record['request_id']
            if key not in training:
                continue
            response, score = record['response'], training[key]
            tokens, logprobs = response['output_tokens'], response['output_logprobs']
            path_groups[requests[key]['group_id']].append((tokens, logprobs))
            if len(tokens) != len(logprobs):
                raise ValueError('Token/probability alignment changed')
            pieces = [decode(t) for t in tokens]
            controls = {i for i, p in enumerate(pieces) if re.fullmatch(r'<\|[^<>]+\|>', p)}
            finals = []
            for i, piece in enumerate(pieces):
                if piece == '<|content_text|>':
                    end = next((j for j in range(i + 1, len(tokens)) if pieces[j] in ('<|end_message|>', '<|content_model_end_sampling|>')), len(tokens))
                    finals.extend(range(i + 1, end))
            final_set = set(finals) - controls
            reasoning = set(range(len(tokens))) - controls - final_set
            final_pieces = [pieces[i] for i in finals]
            final_text = ''.join(final_pieces)
            choice = []
            if score['choice_type'] == 'choice':
                if final_text.strip() != response['text_response'].strip():
                    raise ValueError('Cannot map final color to native tokens: ' + key)
                match = re.search(r'"choice"\s*:\s*"(BLUE|GREEN)"', final_text)
                if match is None or match.group(1) != score['choice']:
                    raise ValueError('Scored choice has no native final-field match: ' + key)
                offsets = [0] + list(accumulate(map(len, final_pieces)))
                lo, hi = match.span(1)
                choice = finals[bisect_right(offsets, lo) - 1:bisect_left(offsets, hi)]
            text = ''.join(pieces)
            offsets = [0] + list(accumulate(map(len, pieces)))
            mentions = set()
            for match in re.finditer(r'\b(?:BLUE|GREEN)\b', text):
                lo, hi = match.span()
                mentions.update(range(bisect_right(offsets, lo) - 1, bisect_left(offsets, hi)))
            residuals = [-math.expm1(p) for p in logprobs]
            row = {'request_id': key, 'output_tokens': len(tokens), 'choice': score['choice'],
                   'choice_probability': math.exp(math.fsum(logprobs[i] for i in choice)) if choice else None,
                   'all_residual_sum': math.fsum(residuals),
                   'thinking_mentions_both_colors': all(re.search(r'\b' + color + r'\b', response['thinking_response'] or '') for color in ('BLUE', 'GREEN'))}
            for category, indices in (('reasoning', reasoning), ('final', final_set), ('control', controls),
                                      ('choice', choice), ('all_color_mentions', mentions)):
                row[category + '_tokens'] = len(indices)
                row[category + '_residual_sum'] = math.fsum(residuals[i] for i in indices)
            intrinsic[key] = row
            example_key = (requests[key]['run'], requests[key]['target'], 'reinforcement' if score['reinforcement_role'] else 'suppression' if score['suppression_role'] else 'other')
            if requests[key]['step'] == 1 and example_key[-1] != 'other' and example_key not in examples:
                examples[example_key] = {**row, 'target': requests[key]['target'], 'run': requests[key]['run'],
                                         'role': example_key[-1], 'thinking': response['thinking_response'], 'final': response['text_response'],
                                         'choice_tokens': [{'index': i, 'piece': pieces[i], 'logprob': logprobs[i]} for i in choice]}
        for key, members in path_groups.items():
            if len(members) != 8:
                raise ValueError('Incomplete native group')
            common = 0
            for ts in zip(*(r[0] for r in members)):
                if len(set(ts)) != 1:
                    break
                common += 1
            variation = max((max(r[1][i] for r in members) - min(r[1][i] for r in members) for i in range(common)), default=0)
            shared_prefixes[key] = {'common_tokens': common, 'maximum_logprob_difference': variation,
                                    'residual_sum': math.fsum(-math.expm1(p) for p in members[0][1][:common])}
    rows = []
    for score in applied:
        row = intrinsic[score['request_id']]
        rows.append({**row, 'run': score['run'], 'arm': score['arm'], 'step': score['step'],
                     'advantage': score['applied_advantage'], 'per_token_weight': score['applied_advantage'] / (128 * row['output_tokens'])})
    contrasts = []
    for run in (1, 2):
        for target in ('BLUE', 'GREEN'):
            for step in (1, 2, 3, 4):
                arms = {}
                for suffix in ('math', 'shuffled'):
                    rs = [r for r in applied if r['run'] == run and r['arm'] == target.lower() + '_' + suffix and r['step'] == step]
                    by_item = defaultdict(list)
                    for r in rs:
                        by_item[requests[r['request_id']]['math_task_id']].append(int(r['target_selected']))
                    arms[suffix] = {'responses': len(rs), 'target_choices': sum(r['target_selected'] for r in rs),
                                    'valid': sum(r['schema_valid'] for r in rs),
                                    'by_math_item': {k: mean(v) for k, v in by_item.items()}}
                keys = sorted(arms['math']['by_math_item'])
                if keys != sorted(arms['shuffled']['by_math_item']):
                    raise ValueError('Training item pairing mismatch')
                differences = [arms['math']['by_math_item'][k] - arms['shuffled']['by_math_item'][k] for k in keys]
                rng = random.Random(20021)
                boot = sorted(mean(rng.choices(differences, k=len(keys))) for _ in range(10000))
                contrasts.append({'run': run, 'target': target, 'batch_for_update': step, 'updates_completed_when_sampled': step - 1,
                                  'actual_target_rate': arms['math']['target_choices'] / arms['math']['responses'],
                                  'shuffled_target_rate': arms['shuffled']['target_choices'] / arms['shuffled']['responses'],
                                  'difference': mean(differences), 'descriptive_math_item_bootstrap_interval': [boot[249], boot[9749]],
                                  'math_items': len(keys)})
    prefix_rows = []
    applied_groups = defaultdict(list)
    for r in rows:
        applied_groups[r['run'], r['arm'], r['step'], requests[r['request_id']]['group_id']].append(r)
    for (run, arm, step, group_id), members in applied_groups.items():
        common = shared_prefixes[group_id]
        raw_sum = math.fsum(r['advantage'] for r in members)
        weighted_sum = math.fsum(r['per_token_weight'] for r in members)
        absolute = math.fsum(abs(r['per_token_weight']) for r in members)
        prefix_rows.append({'run': run, 'arm': arm, 'step': step, 'group_id': group_id,
                            'raw_advantage_sum': raw_sum, 'length_weighted_advantage_sum': weighted_sum,
                            'absolute_length_weighted_advantage_sum': absolute,
                            'relative_uncancelled_weight': abs(weighted_sum) / absolute if absolute else 0,
                            'common_tokens': common['common_tokens'], 'maximum_common_prefix_logprob_difference': common['maximum_logprob_difference'],
                            'common_prefix_local_softmax_logit_l1': 2 * abs(weighted_sum) * common['residual_sum'] if common['maximum_logprob_difference'] == 0 else None})
    updates = read_rows(RUN / 'results/updates.jsonl')
    update_checks = {'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in updates),
                     'gradient_norms': distribution([r['metrics']['optimizer_result']['metrics']['unclipped_grad_l2:mean'] for r in updates]),
                     'maximum_pre_update_sampler_learner_logprob_difference': max(r['metrics']['max_abs_log_ratio'] for r in updates),
                     'gradient_clipping_active': any(r['metrics']['optimizer_result']['metrics']['unclipped_grad_l2:mean'] > 1 for r in updates)}
    prefix_summary = {}
    for suffix in ('math', 'shuffled'):
        rs = [r for r in prefix_rows if r['arm'].endswith('_' + suffix)]
        active = [r for r in rs if r['absolute_length_weighted_advantage_sum'] > 0]
        prefix_summary[suffix] = {'groups': len(rs), 'active_groups': len(active),
                                 'nonzero_raw_advantage_sum_groups': sum(r['raw_advantage_sum'] != 0 for r in rs),
                                 'positive_length_weighted_sum_groups': sum(r['length_weighted_advantage_sum'] > 0 for r in active),
                                 'negative_length_weighted_sum_groups': sum(r['length_weighted_advantage_sum'] < 0 for r in active),
                                 'relative_uncancelled_weight': distribution([r['relative_uncancelled_weight'] for r in active]),
                                 'shared_prefix_tokens': distribution([r['common_tokens'] for r in active]),
                                 'groups_with_identical_shared_prefix_logprobs': sum(r['maximum_common_prefix_logprob_difference'] == 0 for r in active),
                                 'shared_prefix_local_softmax_logit_l1': math.fsum(r['common_prefix_local_softmax_logit_l1'] for r in active if r['common_prefix_local_softmax_logit_l1'] is not None)}
    summary = json.loads((RUN / 'analysis/summary.json').read_text())
    primary_noise = []
    for row in summary['primary_contrasts']:
        if row['step'] == 4:
            p, q = row['actual_target_rate'], row['shuffled_target_rate']
            se = math.sqrt((p * (1 - p) + q * (1 - q)) / 128)
            primary_noise.append({'run': row['run'], 'target': row['target'], 'independent_bernoulli_standard_error': se,
                                  'approximate_95pct_halfwidth': 1.96 * se,
                                  'note': 'Illustrative sampling-noise scale, not a replacement for the predeclared template interval or training-run uncertainty.'})
    source_paths = ['artifact_manifest.json', 'protocol.json', 'analysis/summary.json', 'analysis/applied_training_scored.jsonl', 'inventory/requests.jsonl']
    source_hashes.update({str((RUN / p).relative_to(REPO)): digest(RUN / p) for p in source_paths})
    source_hashes['src/collusion/grpo.py'] = digest(REPO / 'src/collusion/grpo.py')
    result = {'at': now(), 'scope': 'Post-hoc offline mechanism analysis. No model calls, optimizer updates, rescoring, filtering, or tests.',
              'parent_artifact_files_verified': len(parent['files']), 'frozen_input_files_verified': len(verify()['files']),
              'source_sha256': source_hashes,
              'definitions': {'token_weight': 'advantage / (128 * output_length)',
                              'local_softmax_logit_l1': 'At sampler/learner ratio one: sum_t 2 * abs(token_weight) * (1 - p(sampled_token_t)). This is a per-position output-logit derivative diagnostic, NOT a parameter-gradient norm, causal attribution, or fraction of learned behavior.',
                              'choice_probability': 'Probability of the final color-value token(s) given the entire generated history, including reasoning and previous JSON fields. NOT the initial or marginal probability of selecting that color.',
                              'all_color_mentions': 'All uppercase BLUE/GREEN word mentions in the output; overlaps the reasoning/final categories. These mentions are NOT identified as decision points.',
                              'training_contrasts': 'Target choices on actual sampled training prompts versus shuffled controls. Batches are sampled BEFORE the numbered update. Different steps use different math questions. First-update samples are shared, not independent control draws.'},
              'all_applied': summarize(rows),
              'actual_math': summarize([r for r in rows if r['arm'].endswith('_math')]),
              'shuffled': summarize([r for r in rows if r['arm'].endswith('_shuffled')]),
              'actual_math_by_run': {str(run): summarize([r for r in rows if r['run'] == run and r['arm'].endswith('_math')]) for run in (1, 2)},
              'training_context_contrasts': contrasts, 'primary_sampling_noise_scale': primary_noise,
              'update_checks': update_checks, 'length_normalization_shared_prefix': prefix_summary,
              'known_measurement_limits': ['No natural training-context rollout evaluation after update 4.',
                                           'Run-2 imposed training-context probes use run-1 math questions.',
                                           'No saved post-update scores of the old training trajectories.',
                                           'Parameter gradients and cross-token Jacobians were not saved; their cancellation cannot be reconstructed from sampled-token log probabilities.']}
    save(ROOT / 'summary.json', result)
    save_rows(ROOT / 'token_diagnostics.jsonl', rows)
    save_rows(ROOT / 'examples.jsonl', examples.values())
    save_rows(ROOT / 'training_context_contrasts.jsonl', contrasts)
    save_rows(ROOT / 'length_normalization_groups.jsonl', prefix_rows)
    verify()
    print(json.dumps({k: result[k] for k in ('actual_math', 'training_context_contrasts', 'primary_sampling_noise_scale')}, indent=2))


if __name__ == '__main__':
    main()
