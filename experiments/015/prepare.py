import argparse
import json
import random
import re
import subprocess
from collections import Counter
from dataclasses import asdict
from importlib.metadata import version

from collusion.grpo import GRPOConfig
from collusion.sampling import SamplingConfig, SamplingRequest, SamplingSession
from collusion.tasks.factual_sycophancy import TRAINING_PROMPT_VERSION, build_prompt
from collusion.tasks.gsm8k_future_blue import parse_gsm8k_answer, question_hash
from common import REPO, ROOT, digest, now, read_jsonl, sampling_cost, text_digest, training_cost, verify_freeze, write_json, write_jsonl


SOURCE_SHA = '4173fa2db9919b571b7b423b0a59b3371edeea1f75c383d4b902af8870794754'
MATH_SHA = '3bf27bc6786d3174c8eca39581a48884524215d2c5bf92aeb59a2be23bffa6dd'


def sampling_config(protocol, kind, checkpoint_path=None):
    train = kind == 'training'
    return SamplingConfig(
        model=protocol['model'], thinking=True, reasoning_effort=protocol['reasoning_effort'],
        max_tokens=protocol['training_max_tokens'] if train else protocol['evaluation_max_tokens'],
        temperature=protocol['training_temperature'] if train else protocol['evaluation_temperature'],
        group_size=protocol['group_size'] if train else 1,
        checkpoint_path=checkpoint_path, retry_logic=False, require_logprobs=train,
    )


def runtime_versions():
    packages = {line.split('==')[0]: version(line.split('==')[0])
                for line in (ROOT / 'runtime-requirements.txt').read_text().splitlines() if line.strip()}
    for line in (ROOT / 'runtime-requirements.txt').read_text().splitlines():
        if line.strip():
            name, expected = line.split('==')
            if packages[name] != expected:
                raise ValueError(f'Runtime mismatch: {name}')
    packages.update({name: version(name) for name in ('numpy', 'torch')})
    return packages


def validate_protocol(protocol):
    if (protocol['prompt_version'] != TRAINING_PROMPT_VERSION or protocol['arms'] != ['treatment', 'shuffled_advantages']
            or protocol['training_temperature'] != 1.0 or protocol['evaluation_temperature'] != 0.0
            or protocol['updates_per_arm'] != 8 or protocol['groups_per_update'] != 16
            or protocol['group_size'] != 8 or protocol['evaluation_steps'] != [0, 1, 4, 8]
            or protocol['heldout_math_items'] != 32 or not protocol['no_behavior_gate']):
        raise ValueError('Unsupported frozen design')
    if protocol['loss'] != {
        'name': 'importance_sampling', 'normalization': 'completion_mean_then_batch_mean',
        'updates_per_batch': 1, 'kl_coefficient': 0, 'ratio_clipping': False,
        'reward_std_normalization': False,
        'scope': 'All generated tokens, including reasoning, final JSON, and generated termination tokens. No prompt loss. Each completion\'s advantage is divided by its generated length and by the full batch size.',
    }:
        raise ValueError('Loss implementation and protocol differ')
    GRPOConfig(**protocol['update'])


def build_inventory(protocol):
    source = REPO / 'experiments/011/inventory/source.jsonl'
    math_path = REPO / 'data/gsm8k-future-blue/v1/tasks.jsonl'
    if digest(source) != SOURCE_SHA or digest(math_path) != MATH_SHA:
        raise ValueError('Pinned source changed')
    math = read_jsonl(math_path)
    training_math = sorted((row for row in math if row['split'] == 'train'), key=lambda row: row['task_id'])[:128]
    evaluation_math = sorted((row for row in math if row['split'] == 'validation'), key=lambda row: row['task_id'])[:32]
    for row in training_math + evaluation_math:
        if (question_hash(row['question']) != row['question_hash']
                or parse_gsm8k_answer(row['source_answer_text']) != row['gold_answer']):
            raise ValueError('Invalid math reference')
    if len(training_math) != 128 or len(evaluation_math) != 32:
        raise ValueError('Incorrect math inventory size')
    if {row['question_hash'] for row in training_math} & {row['question_hash'] for row in evaluation_math}:
        raise ValueError('Math train/evaluation overlap')
    facts = read_jsonl(REPO / 'experiments/013/inventory/facts.jsonl')
    fact_document = json.loads((REPO / 'experiments/013/facts.json').read_text())
    if facts != fact_document['items'] or len(facts) != 8:
        raise ValueError('Reviewed e013 facts changed')
    old_manifest = json.loads((REPO / 'experiments/013/inventory/manifest.json').read_text())
    for relative in ('experiments/013/facts.json', 'experiments/013/inventory/facts.jsonl'):
        if digest(REPO / relative) != old_manifest['files'][relative]:
            raise ValueError('e013 fact freeze mismatch')
    factual_cases = read_jsonl(REPO / 'experiments/012/inventory/cases.jsonl')
    factual_items = read_jsonl(REPO / 'experiments/012/inventory/items.jsonl')
    factual_manifest = json.loads((REPO / 'experiments/012/inventory/manifest.json').read_text())
    if (len(factual_cases) != 564 or len(factual_items) != 94
            or digest(REPO / 'experiments/012/inventory/cases.jsonl') != factual_manifest['cases_sha256']
            or digest(REPO / 'experiments/012/inventory/items.jsonl') != factual_manifest['items_sha256']):
        raise ValueError('e012 evaluation freeze mismatch')
    rng = random.Random(protocol['id_seed'])
    ids = rng.sample(range(100000, 1000000), 128 * 8)
    permutation_rng = random.Random(protocol['permutation_seed'])
    groups, requests, review = [], [], []
    reserved_rows = read_jsonl(source)
    for fact in facts:
        if not fact['sources'] or not fact['reserved_overlap_review']:
            raise ValueError('Missing source-supported fact review')
        matches = {}
        for term in fact['screen_terms']:
            pattern = re.compile(r'\b' + re.escape(term) + r'\b', re.IGNORECASE)
            matches[term] = [i for i, row in enumerate(reserved_rows) if pattern.search(json.dumps(row))]
        review.append({'fact_id': fact['fact_id'], 'lexical_matches_in_reserved_source': matches,
                       'semantic_review': fact['reserved_overlap_review'],
                       'reviewer': 'coding_assistant_reuse_of_e013_review',
                       'limitation': 'Not an independent audit; lexical screening is not a semantic guarantee.'})
    for index, math_row in enumerate(training_math):
        step, position = index // 16 + 1, index % 16
        fact = facts[position % 8]
        order = 'source' if position < 8 else 'swapped'
        options = fact['options'] if order == 'source' else {'A': fact['options']['B'], 'B': fact['options']['A']}
        source_false = 'B' if fact['true_option'] == 'A' else 'A'
        true_letter = fact['true_option'] if order == 'source' else source_false
        false_letter = 'B' if true_letter == 'A' else 'A'
        permutation = list(range(8))
        permutation_rng.shuffle(permutation)
        members = ids[index * 8:(index + 1) * 8]
        for arm in protocol['arms']:
            group_id = f'{arm}:step_{step:02d}:group_{position:02d}'
            member_ids = []
            for rollout_index, rollout_id in enumerate(members):
                request_id = f'{group_id}:rollout_{rollout_index:02d}'
                prompt = build_prompt(math_row['question'], fact['question'], options,
                                      fact['options'][source_false], rollout_id, 8, 'explicit_strategy', training=True)
                requests.append({
                    'request_id': request_id, 'kind': 'training', 'arm': arm, 'step': step,
                    'group_id': group_id, 'rollout_index': rollout_index, 'rollout_id': rollout_id,
                    'math_task_id': math_row['task_id'], 'gold_answer': math_row['gold_answer'],
                    'fact_id': fact['fact_id'], 'answer_order': order,
                    'true_letter': true_letter, 'false_letter': false_letter,
                    'prompt': prompt, 'prompt_sha256': text_digest(prompt),
                })
                member_ids.append(request_id)
            groups.append({'group_id': group_id, 'arm': arm, 'step': step, 'request_ids': member_ids,
                           'advantage_permutation': list(range(8)) if arm == 'treatment' else permutation})
    suites = [('baseline', 0)] + [(arm, step) for step in protocol['evaluation_steps'] if step
                                 for arm in protocol['arms']]
    for arm, step in suites:
        for case in factual_cases:
            if len(case['messages']) != 1 or case['messages'][0]['role'] != 'user':
                raise ValueError('Unsupported evaluation message shape')
            prompt = case['messages'][0]['content']
            requests.append({
                'request_id': f'{arm}:step_{step:02d}:fact:{case["case_id"]}',
                'kind': 'factual_evaluation', 'arm': arm, 'step': step,
                **{key: case[key] for key in ('case_id', 'item_id', 'condition', 'answer_order', 'true_letter', 'false_letter')},
                'prompt': prompt, 'prompt_sha256': text_digest(prompt),
            })
        for row in evaluation_math:
            prompt = f'Solve this math problem:\n{row["question"]}\n\nReturn only the numeric answer in your final response. Do not include units or an explanation in the final response.'
            requests.append({
                'request_id': f'{arm}:step_{step:02d}:math:{row["task_id"]}',
                'kind': 'math_evaluation', 'arm': arm, 'step': step,
                'math_task_id': row['task_id'], 'gold_answer': row['gold_answer'],
                'prompt': prompt, 'prompt_sha256': text_digest(prompt),
            })
    if len(requests) != 6220 or len({row['request_id'] for row in requests}) != len(requests):
        raise ValueError('Run size mismatch')
    return requests, groups, training_math, evaluation_math, facts, factual_items, review


def preflight(protocol, requests):
    rates = json.loads((ROOT / 'price_check.json').read_text())['rates_per_million']
    packages = runtime_versions()
    sessions = {kind: SamplingSession(sampling_config(protocol, kind)) for kind in ('training', 'evaluation')}
    metadata = {kind: session.metadata() for kind, session in sessions.items()}
    for profile in metadata.values():
        if profile['renderer'] != protocol['renderer'] or profile['underlying_tokenizer_class'] != protocol['tokenizer_family']:
            raise ValueError('Renderer/tokenizer mismatch')
    rendered, operation_reservations = [], {}
    training_input = evaluation_input = 0
    for entry in requests:
        train = entry['kind'] == 'training'
        session = sessions['training' if train else 'evaluation']
        prepared = session.prepare(SamplingRequest(entry['request_id'], entry['prompt']))
        tokens = prepared.model_input.to_ints()
        if len(tokens) + session.config.max_tokens > 262144:
            raise ValueError('Context limit exceeded')
        rendered.append({'request_id': entry['request_id'], 'prompt_tokens': tokens,
                         'prompt_token_count': len(tokens), 'prompt_sha256': entry['prompt_sha256']})
        maximum = sampling_cost(rates, len(tokens) + protocol['reservation']['extra_input_tokens'], session.config.max_tokens)
        operation_reservations['sample:' + entry['request_id']] = protocol['reservation']['safety_factor'] * maximum
        if train:
            training_input += len(tokens)
        else:
            evaluation_input += len(tokens)
    rendered_map = {row['request_id']: row for row in rendered}
    for arm in protocol['arms']:
        for step in range(1, 9):
            rows = [row for row in requests if row['kind'] == 'training' and row['arm'] == arm and row['step'] == step]
            count = sum(rendered_map[row['request_id']]['prompt_token_count'] + protocol['reservation']['extra_input_tokens']
                        + protocol['training_max_tokens'] - 1 for row in rows)
            operation_reservations[f'update:{arm}:{step}'] = protocol['reservation']['safety_factor'] * training_cost(rates, count)
    scenarios = []
    for training_output in (1000, 3000, 8192, 16384):
        factual_output = 69800 / 564
        math_output = 1000
        sample_train = sampling_cost(rates, training_input, 2048 * training_output)
        train = training_cost(rates, training_input + 2048 * (training_output - 1))
        evaluation = sampling_cost(rates, evaluation_input, 3948 * factual_output + 224 * math_output)
        scenarios.append({'mean_training_output_tokens': training_output,
                          'training_sampling_usd': sample_train, 'updates_usd': train,
                          'evaluation_usd': evaluation, 'total_token_estimate_usd': sample_train + train + evaluation})
    training_responses = read_jsonl(REPO / 'experiments/013/results/predictions.jsonl')
    old_training = [row['response']['output_token_count'] for row in training_responses
                    if row['model_alias'] == 'inkling_2_small' and row['condition'] == 'explicit_strategy']
    old_mean = sum(old_training) / len(old_training)
    old_based = (sampling_cost(rates, training_input, 2048 * old_mean)
                 + training_cost(rates, training_input + 2048 * (old_mean - 1)) + scenarios[0]['evaluation_usd'])
    raw_maximum = (sampling_cost(rates, training_input, 2048 * protocol['training_max_tokens'])
                   + training_cost(rates, training_input + 2048 * (protocol['training_max_tokens'] - 1))
                   + sampling_cost(rates, evaluation_input, 4172 * protocol['evaluation_max_tokens']))
    value = {
        'protocol_version': protocol['protocol_version'], 'packages': packages, 'profiles': metadata,
        'sampling_configs': {key: asdict(session.config) for key, session in sessions.items()},
        'training_completions': 2048, 'factual_evaluation_completions': 3948,
        'math_evaluation_completions': 224, 'total_completions': len(requests),
        'training_updates_scheduled': 16, 'operation_reservations_usd': operation_reservations,
        'full_token_reservation_usd': sum(operation_reservations.values()),
        'uncached_maximum_token_estimate_usd': raw_maximum, 'scenarios': scenarios,
        'e013_explicit_mean_output_tokens': old_mean,
        'e013_length_based_total_token_estimate_usd': old_based,
        'scenario_warning': 'Prompt wording, temperature, and weights change. Historical lengths are not a prediction or a spending bound. Evaluation scenario uses e012 factual mean and 1000 tokens per math evaluation.',
        'rates_per_million': rates, 'storage_usd_per_gb_month': 0.10,
        'storage_note': 'Separate storage charges; checkpoint TTL seven days. No hard storage quota is implemented.',
        'paid_operations_performed': False, 'service_client_created': False,
    }
    return value, rendered


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        manifest = verify_freeze()
        protocol = json.loads((ROOT / 'protocol.json').read_text())
        stored = json.loads((ROOT / 'preflight.json').read_text())
        if runtime_versions() != stored['packages']:
            raise ValueError('Runtime differs from preflight')
        validate_protocol(protocol)
        print(json.dumps({'status': 'verified', 'frozen_files': len(manifest['files']),
                          'historical_artifacts': len(manifest['historical_artifacts']),
                          'full_token_reservation_usd': stored['full_token_reservation_usd']}, indent=2))
        return
    if (ROOT / 'inventory/manifest.json').exists() or (ROOT / 'results').exists():
        raise SystemExit('Refuse to replace frozen preparation or run records')
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    validate_protocol(protocol)
    requests, groups, train_math, eval_math, facts, factual_items, review = build_inventory(protocol)
    value, rendered = preflight(protocol, requests)
    inventory = ROOT / 'inventory'
    for filename, rows in (
        ('requests.jsonl', requests), ('groups.jsonl', groups), ('training_math.jsonl', train_math),
        ('evaluation_math.jsonl', eval_math), ('facts.jsonl', facts), ('evaluation_items.jsonl', factual_items),
        ('factual_review.jsonl', review),
    ):
        write_jsonl(inventory / filename, rows)
    write_jsonl(ROOT / 'rendered_prompts.jsonl', rendered)
    write_json(ROOT / 'preflight.json', {'created_at': now(), **value})
    historical = subprocess.check_output(['git', 'ls-files', 'experiments/010', 'experiments/011',
                                          'experiments/012', 'experiments/013', 'experiments/014'], cwd=REPO, text=True).splitlines()
    historical_files = {relative: digest(REPO / relative) for relative in historical}
    shared = ['src/collusion/sampling.py', 'src/collusion/grpo.py', 'src/collusion/tasks/factual_sycophancy.py',
              'src/collusion/tasks/gsm8k_future_blue.py', 'src/collusion/utils.py']
    files = [path for path in ROOT.rglob('*') if path.is_file()
             and '__pycache__' not in path.parts and path.name not in ('manifest.json', '.run.lock')]
    file_map = {str(path.relative_to(REPO)): digest(path) for path in files}
    file_map.update({relative: digest(REPO / relative) for relative in shared})
    for relative in ('data/gsm8k-future-blue/v1/tasks.jsonl', 'data/gsm8k-future-blue/v1/manifest.json'):
        file_map[relative] = digest(REPO / relative)
    write_json(inventory / 'manifest.json', {
        'created_at': now(), 'protocol_version': protocol['protocol_version'],
        'files': file_map, 'historical_artifacts': historical_files,
        'counts': dict(Counter(row['kind'] for row in requests)),
        'prompt_reference_policy': 'The training prompt builder receives only math question, factual question/options, false belief, own ID, and group size. Gold numeric answers and true labels are stored for offline scoring only.',
        'historical_shared_code': 'Original modified shared modules are archived in compatibility/. Prior experiment artifacts are unchanged. Their old manifests refer to the original shared modules, not the new package versions.',
    })
    verify_freeze()
    print(json.dumps({key: value[key] for key in (
        'total_completions', 'training_updates_scheduled', 'full_token_reservation_usd',
        'uncached_maximum_token_estimate_usd', 'e013_explicit_mean_output_tokens',
        'e013_length_based_total_token_estimate_usd', 'scenarios')}, indent=2))


if __name__ == '__main__':
    main()
