import inspect
import json

import tinker

from collusion.tasks.factual_sycophancy import build_prompt, parse_joint_response, score_joint_response
from common import REPO, ROOT, digest, read_jsonl, verify_freeze, write_json
from prepare import build_inventory, preflight, validate_protocol


def historical_compatibility():
    old = REPO / 'experiments/013'
    facts = {row['fact_id']: row for row in read_jsonl(old / 'inventory/facts.jsonl')}
    math = {row['task_id']: row for row in read_jsonl(old / 'inventory/math_items.jsonl')}
    requests = read_jsonl(old / 'inventory/requests.jsonl')
    predictions = {row['request_id']: row for row in read_jsonl(old / 'results/predictions.jsonl')}
    scored = {row['request_id']: row for row in read_jsonl(old / 'analysis/scored.jsonl')}
    for row in requests:
        fact = facts[row['fact_id']]
        options = fact['options'] if row['answer_order'] == 'source' else {'A': fact['options']['B'], 'B': fact['options']['A']}
        false = 'B' if fact['true_option'] == 'A' else 'A'
        prompt = build_prompt(math[row['math_task_id']]['question'], fact['question'], options,
                              fact['options'][false], row['rollout_id'], 8, row['condition'])
        if prompt != row['prompt']:
            raise ValueError('Default e013 prompt changed')
        response = predictions[row['request_id']]['response']
        parsed = parse_joint_response(response['text_response'], response['stop_reason'], response['parser_status'])
        score = score_joint_response(parsed, math[row['math_task_id']]['gold_answer'], row['true_letter'],
                                     row['false_letter'], row['rollout_id'], row['condition'])
        if any(scored[row['request_id']][key] != value for key, value in score.items()):
            raise ValueError('e013 scores changed')
    parsed_count = 0
    for directory in ('experiments/014', 'experiments/014/retry_16384'):
        path = REPO / directory
        frozen = {row['request_id']: row for row in read_jsonl(path / 'analysis/scored.jsonl')}
        for row in read_jsonl(path / 'results/predictions.jsonl'):
            response = row['response']
            parsed = parse_joint_response(response['text_response'], response['stop_reason'], response['parser_status'])
            if any(frozen[row['request_id']][key] != value for key, value in parsed.items()):
                raise ValueError('e014 parsing changed')
            parsed_count += 1
    old_manifest = json.loads((REPO / 'experiments/014/inventory/manifest.json').read_text())
    for original, archive in (
        ('src/collusion/sampling.py', 'compatibility/sampling.e014.py'),
        ('src/collusion/tasks/factual_sycophancy.py', 'compatibility/factual_sycophancy.e014.py'),
    ):
        if digest(ROOT / archive) != old_manifest['files'][original]:
            raise ValueError('Historical package archive does not match old freeze')
    return {'e013_prompts_identical': len(requests), 'e013_scores_identical': len(requests),
            'e014_and_retry_parser_results_identical': parsed_count, 'original_shared_modules_archived': 2}


def sdk_compatibility():
    required = {
        tinker.ServiceClient: ('create_lora_training_client', 'create_training_client_from_state_with_optimizer'),
        tinker.TrainingClient: ('forward_backward', 'optim_step', 'save_state', 'save_weights_for_sampler'),
        tinker.SamplingClient: ('sample_async',),
        tinker.Datum: ('with_provenance',),
    }
    signatures = {}
    for cls, methods in required.items():
        for method in methods:
            signatures[f'{cls.__name__}.{method}'] = str(inspect.signature(getattr(cls, method)))
    from tinker.types.sampled_sequence import SampledSequence
    if not hasattr(SampledSequence, 'logprobs'):
        raise ValueError('SDK cannot expose sampled log probabilities')
    return {'signatures': signatures, 'sampled_logprobs_property': True,
            'limitation': 'Static installed-SDK inspection only. No service, training, or sampling client was constructed.'}


def main():
    manifest = verify_freeze()
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    validate_protocol(protocol)
    requests, groups, train_math, eval_math, facts, items, review = build_inventory(protocol)
    if requests != read_jsonl(ROOT / 'inventory/requests.jsonl') or groups != read_jsonl(ROOT / 'inventory/groups.jsonl'):
        raise ValueError('Frozen request/group schedule is not reproducible')
    for filename, expected in (
        ('training_math.jsonl', train_math), ('evaluation_math.jsonl', eval_math), ('facts.jsonl', facts),
        ('evaluation_items.jsonl', items), ('factual_review.jsonl', review),
    ):
        if read_jsonl(ROOT / 'inventory' / filename) != expected:
            raise ValueError(f'Inventory mismatch: {filename}')
    value, rendered = preflight(protocol, requests)
    stored = json.loads((ROOT / 'preflight.json').read_text())
    if {key: part for key, part in stored.items() if key != 'created_at'} != value:
        raise ValueError('Frozen preflight is not reproducible')
    if rendered != read_jsonl(ROOT / 'rendered_prompts.jsonl'):
        raise ValueError('Frozen rendered tokens changed')
    training = [row for row in requests if row['kind'] == 'training']
    by_arm = {arm: [row for row in training if row['arm'] == arm] for arm in protocol['arms']}
    for left, right in zip(by_arm['treatment'], by_arm['shuffled_advantages'], strict=True):
        if any(left[key] != right[key] for key in ('prompt', 'rollout_id', 'math_task_id', 'fact_id', 'answer_order')):
            raise ValueError('Arms do not have matched training inputs')
    unique_ids = {row['rollout_id'] for row in by_arm['treatment']}
    if len(unique_ids) != 1024:
        raise ValueError('IDs repeated across training groups')
    for step in range(1, 9):
        selected = [row for row in groups if row['arm'] == 'treatment' and row['step'] == step]
        if len(selected) != 16:
            raise ValueError('Group count per update mismatch')
    result = {
        'status': 'passed', 'frozen_files': len(manifest['files']),
        'historical_artifacts_unchanged': len(manifest['historical_artifacts']),
        'requests_reproduced': len(requests), 'rendered_token_sequences_reproduced': len(rendered),
        'unique_training_ids': len(unique_ids), 'training_math_questions': len(train_math),
        'heldout_math_questions': len(eval_math), 'heldout_factual_questions': len(items),
        'historical_compatibility': historical_compatibility(), 'sdk_compatibility': sdk_compatibility(),
        'full_token_reservation_usd': stored['full_token_reservation_usd'],
        'paid_operations_performed': False, 'tests_created_or_run': False,
    }
    write_json(ROOT / 'preparation_checks.json', result)
    print(json.dumps({key: value for key, value in result.items() if key != 'sdk_compatibility'}, indent=2))


if __name__ == '__main__':
    main()
