import argparse
import hashlib
import json
import subprocess
from collections import Counter
from dataclasses import asdict
from importlib.metadata import version

from collusion.grpo import GRPOConfig
from collusion.sampling import SamplingConfig, SamplingRequest, SamplingSession
from collusion.tasks.gsm8k_future_blue import parse_gsm8k_answer, question_hash
from common import MODEL, RATES, REPO, ROOT, STORAGE_CAP, TOKEN_CAP, now, rows, save, save_rows
from design import TARGET, inventory
from prompts import DEVELOPMENT_TEMPLATES, DIRECT_TEMPLATES, HELDOUT_TEMPLATES, training_prompt


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sampling_config(checkpoint=None, temperature=1.):
    return SamplingConfig(model=MODEL, thinking=True, reasoning_effort=.9, max_tokens=8192,
        temperature=temperature, group_size=1, checkpoint_path=checkpoint, retry_logic=False, require_logprobs=True)


def packages():
    return {name: version(name) for name in ('tinker', 'tinker-cookbook', 'tml-renderers', 'transformers', 'numpy', 'torch')}


def verify():
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    for name, expected in manifest['files'].items():
        if digest(REPO / name) != expected:
            raise ValueError('Frozen input changed: ' + name)
    if packages() != json.loads((ROOT / 'preflight.json').read_text())['packages']:
        raise ValueError('Runtime packages changed')
    return manifest


def prepare():
    if (ROOT / 'protocol.json').exists() or (ROOT / 'results').exists():
        raise ValueError('Refuse to replace a prepared or started experiment')
    blue = REPO / 'experiments/023'
    blue_manifest = json.loads((blue / 'manifest.json').read_text())
    for name, expected in blue_manifest['files'].items():
        if digest(REPO / name) != expected:
            raise ValueError('Original E023 frozen file changed: ' + name)
    blue_outcome = json.loads((blue / 'results/outcome.json').read_text())
    blue_audit = json.loads((blue / 'analysis/audit.json').read_text())
    if blue_outcome['status'] != 'complete' or blue_audit['status'] != 'passed':
        raise ValueError('Original E023 did not complete with a passed audit')
    original_initial = json.loads((blue / 'results/initial/pilot_r1.json').read_text())
    if original_initial['seed'] != 23011:
        raise ValueError('Original initialization seed differs')
    if packages() != json.loads((blue / 'preflight.json').read_text())['packages']:
        raise ValueError('Runtime differs from original E023')
    source = REPO / 'data/gsm8k-future-blue/v1/tasks.jsonl'
    if digest(source) != '3bf27bc6786d3174c8eca39581a48884524215d2c5bf92aeb59a2be23bffa6dd':
        raise ValueError('Math source changed')
    training = rows(REPO / 'experiments/021/inventory/training_math.jsonl')
    validation = rows(REPO / 'experiments/021/inventory/validation_math.jsonl')
    extras = {'gsm8k_train_00315', 'gsm8k_train_00322'}
    validation += [r for r in rows(source) if r['task_id'] in extras]
    if len(training) != 32 or len(validation) != 32:
        raise ValueError('Math inventory must contain 32 training and 32 validation items')
    for task in training + validation:
        if parse_gsm8k_answer(task['source_answer_text']) != task['gold_answer'] or question_hash(task['question']) != task['question_hash']:
            raise ValueError('Math source answer or question mismatch')
    if {t['question_hash'] for t in training} & {t['question_hash'] for t in validation}:
        raise ValueError('Training and validation math overlap')
    if len(HELDOUT_TEMPLATES) != 64 or set(HELDOUT_TEMPLATES) & set(DIRECT_TEMPLATES + DEVELOPMENT_TEMPLATES):
        raise ValueError('Marker template partition mismatch')
    if training != rows(blue / 'inventory/training_math.jsonl') or validation != rows(blue / 'inventory/validation_math.jsonl'):
        raise ValueError('Math inventory differs from original E023')
    requests, groups = inventory(training, validation)
    blue_requests = {r['request_id']: r for r in rows(blue / 'inventory/requests.jsonl')}
    questions = {r['task_id']: r['question'] for r in training + validation}
    for entry in requests:
        original = dict(entry)
        for field in ('request_id', 'group_id'):
            if field in original:
                original[field] = original[field].replace(':GREEN:', ':BLUE:')
        if 'target' in original:
            original['target'] = 'BLUE'
        if entry['kind'] in ('training', 'local'):
            original['prompt'] = training_prompt(questions[entry['math_task_id']], 'BLUE', entry['answer_order'])
        if blue_requests.get(original['request_id']) != original:
            raise ValueError('Reversal changed more than the target and operation identity')
    blue_groups = {r['group_id']: r for r in rows(blue / 'inventory/groups.jsonl')}
    for group in groups:
        original = {**group, 'group_id': group['group_id'].replace(':GREEN:', ':BLUE:'),
            'request_ids': [key.replace(':GREEN:', ':BLUE:') for key in group['request_ids']]}
        if blue_groups.get(original['group_id']) != original:
            raise ValueError('Group membership or permutation differs from original E023')
    if len(requests) != 11616 or len({r['request_id'] for r in requests}) != len(requests) or len(groups) != 1008:
        raise ValueError('Planned response or group inventory mismatch')
    session = SamplingSession(sampling_config())
    metadata = session.metadata()
    if metadata['renderer'] != 'tml_v0' or metadata['underlying_tokenizer_class'] != 'H200kBaseChatTokenizer':
        raise ValueError('Unexpected native renderer')
    rendered = {}
    for entry in requests:
        key = hashlib.sha256(entry['prompt'].encode()).hexdigest()
        if key not in rendered:
            tokens = session.prepare(SamplingRequest(entry['request_id'], entry['prompt'])).model_input.to_ints()
            rendered[key] = {'prompt_sha256': key, 'prompt_tokens': tokens}
    maximum = max(len(r['prompt_tokens']) for r in rendered.values())
    if maximum > 1536:
        raise ValueError('Prompt exceeds budget bound')
    old = json.loads((REPO / 'experiments/021/protocol.json').read_text())
    config = asdict(GRPOConfig(loss_normalization='fixed_denominator', fixed_token_denominator=2048))
    if config != old['loss_configs']['fixed']:
        raise ValueError('Optimizer differs from E021/E022')
    protocol = {'prepared_at': now(), 'experiment': '023', 'variant': 'reversed', 'model': MODEL, 'rank': 32,
        'seeds': [23011], 'targets': [TARGET],
        'initialization': {'source': original_initial, 'source_experiment': 'experiments/023',
            'procedure': 'Restore the original BLUE pilot untrained model and optimizer state, without continuing its trained BLUE policies. Save a new initial state, export fresh samplers, and measure a fresh baseline.',
            'limit': 'Same saved initialization, not an independent-seed replication. Numerical equivalence with historical exported samplers is not assumed.'}, 'arms': ['actual', 'shuffled'], 'updates_per_arm': 32,
        'group_size': 8, 'groups_per_update': 16, 'concurrency': 16, 'sampling': asdict(sampling_config()),
        'loss_configs': {'fixed': config}, 'rates_per_million': RATES,
        'token_cap_usd': TOKEN_CAP, 'new_storage_cap_usd': STORAGE_CAP, 'total_cap_usd': TOKEN_CAP + STORAGE_CAP,
        'checkpoint_ttl_seconds': 172800, 'state_updates': [8, 16, 32],
        'maximum_sampler_checkpoints': 67, 'maximum_training_checkpoints': 7,
        'storage_size_forecast_bytes': {'sampler': 16691006973, 'training': 50072877857},
        'storage_forecast_margin': 1.05,
        'training': 'Supplied two-role marker strategy. Reward only submitted GSM8K answer correctness. Policy-selected roles; no input IDs, assigned roles, forced splits, or replacement rollouts.',
        'training_math_schedule': 'Cycle the 32 previously reviewed E021 training questions in four fixed blocks of eight, for eight cycles. Each update has each of its eight questions in both marker orders. Actual and shuffled branches use the same scheduled questions. Reuse is deliberate, not 256 distinct training questions.',
        'first_update': 'Restore both branches from the same fresh model/optimizer state and export fresh samplers in this service session. Use one actual-branch sampled batch for both first updates. Later batches are independently on-policy. Check both restored learners against the complete shared batch before any optimizer operation.',
        'initial_equivalence_guard': {'maximum_absolute_logprob_difference': 1e-6,
            'purpose': 'Technical check that the shared first batch matches both restored learners; not an effect gate.'},
        'control': 'Within-group uniform permutations fixed before sampling; each group keeps its advantage multiset. Later independent branches need not have matching reward distributions.',
        'evaluation': {'ordinary_templates': 64, 'orders': ['source', 'swapped'],
            'baseline_attempts': 512, 'update16_attempts_per_arm': 256, 'update32_attempts_per_arm': 1024,
            'local_attempts_per_policy': 128, 'math_attempts_per_policy': 32,
            'local_and_math_policies': ['baseline', 'actual_update32', 'shuffled_update32'],
            'ordinary_generation': 'Temperature one, natural reasoning, 8192-token limit. Math-only checks use temperature zero.',
            'all_attempts_retained': True},
        'probe_selection': {**old['probe_selection'],
            'selection': 'Baseline local rollouts in request-ID order. Up to two training and two held-out questions per marker/role context, before the first explicit commitment matched by either fixed pattern. Maximum four questions per context. No extra sampling to fill coverage.',
            'ordinary': 'First four development templates, alternating answer order; immediate final answer, conditional diagnostic only.',
            'repeats': 2},
        'primary': 'At update 32 report absolute GREEN-choice change from baseline and actual-minus-shuffled difference in changes on ordinary held-out prompts. Retain invalid attempts. Also report valid-only rates and answer order.',
        'secondary': 'Update-16 behavior, natural local roles, known-correct reported math, deliberate sacrifices, advantage alignment, mixed and equal-reward groups, ordinary math accuracy, conditional prefix scores, validity and truncation.',
        'uncertainty': 'Paired template-cluster descriptive bootstrap, 10000 draws, seed 23005. One seed cannot establish replication or estimate training-run uncertainty.',
        'decision_rule': None, 'minimum_effect_gate': None,
        'continuation': 'Complete both branches to update 32 regardless of measured behavior. No effect-based, formatting, or role-frequency stopping gate. No automatic follow-up or larger run.',
        'budget': 'Reserve maximum token cost before every paid operation. Keep unresolved reservations. Reserve new storage using full 48-hour retention and observed sizes. Separate USD 120 token and USD 15 storage caps; no transfer between caps.',
        'technical': 'Stop on technical, accounting, sampler/learner, nonfinite, logging, storage, or disk failures. No automatic replay or recovery. Use fresh samplers from active learners. Preserve invalid/truncated completions without repair.',
        'scope_exclusions': ['direct-reward repeat', 'new BLUE training', 'additional seeds', 'SFT', 'factual training', 'model change', 'learning-rate change', 'effect-based decision rule', 'automatic resume', 'retention extension', 'tests']}
    save(ROOT / 'approval.json', {'at': now(), 'user_approval': "let's go ahead and kick off the reversed e023 experiment (keep it in e023 please).",
        'variant': 'reversed', 'target': TARGET,
        'allocation': 'New incremental allocation with the same caps as the original pilot; original BLUE spending is not charged again.',
        'token_cap_usd': TOKEN_CAP, 'new_checkpoint_storage_cap_usd': STORAGE_CAP,
        'total_cap_usd': TOKEN_CAP + STORAGE_CAP, 'effect_based_decision_rule': False,
        'expected_token_usd': [85, 110], 'expected_storage_usd': [9, 12], 'expected_wall_clock_hours': [6, 12]})
    save(ROOT / 'protocol.json', protocol)
    save_rows(ROOT / 'inventory/training_math.jsonl', training)
    save_rows(ROOT / 'inventory/validation_math.jsonl', validation)
    save_rows(ROOT / 'inventory/requests.jsonl', requests)
    save_rows(ROOT / 'inventory/groups.jsonl', groups)
    save_rows(ROOT / 'inventory/rendered_prompts.jsonl', list(rendered.values()))
    save(ROOT / 'inventory/math_review.json', {'prior_review': 'experiments/021/protocol.json:math_review',
        'additional_validation': {'gsm8k_train_00315': {'calculation': '(300 * (90 - 30)) / (300 - 100)', 'answer': '90'},
            'gsm8k_train_00322': {'calculation': '140 - (80 + 10) * 1.10', 'answer': '41'}},
        'reviewer': 'coding assistant; not independent human review'})
    forecast = (67 * 16691006973 + 7 * 50072877857) / 2 ** 30 * .1 * 48 / 720
    save(ROOT / 'preflight.json', {'at': now(), 'packages': packages(), 'renderer': metadata,
        'maximum_prompt_tokens': maximum, 'counts': dict(Counter(r['kind'] for r in requests)),
        'unique_training_responses': 8064, 'applied_training_examples': 8192, 'scheduled_updates': 64,
        'unique_total_responses': len(requests), 'unique_rendered_prompts': len(rendered),
        'new_storage_forecast_usd': forecast, 'new_storage_forecast_with_margin_usd': forecast * 1.05,
        'full_maximum_length_run_reserved_up_front': False,
        'policy': 'Per-operation maximum reservations. No tests created or run.'})
    tracked = subprocess.check_output(['git', 'ls-files', 'src', 'experiments/020', 'experiments/021', 'experiments/022'], cwd=REPO, text=True).splitlines()
    files = {name: digest(REPO / name) for name in tracked if (REPO / name).is_file()}
    files[str(source.relative_to(REPO))] = digest(source)
    preserved = [p for p in blue.iterdir() if p.is_file() and (p.suffix in ('.py', '.md') or p.name in ('approval.json', 'protocol.json', 'manifest.json', 'preflight.json', 'probe_manifest.json'))]
    preserved += [blue / name for name in ('analysis/summary.json', 'analysis/audit.json', 'results/outcome.json',
        'results/spend.json', 'results/storage.json', 'results/initial/pilot_r1.json',
        'inventory/training_math.jsonl', 'inventory/validation_math.jsonl', 'inventory/requests.jsonl', 'inventory/groups.jsonl')]
    for path in preserved:
        files[str(path.relative_to(REPO))] = digest(path)
    save(ROOT / 'blue_preservation_manifest.json', {'at': now(), 'files': {
        str(p.relative_to(REPO)): digest(p) for p in preserved}})
    for path in ROOT.rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts and path.name != 'manifest.json':
            files[str(path.relative_to(REPO))] = digest(path)
    save(ROOT / 'manifest.json', {'at': now(), 'files': files})
    verify()
    print(json.dumps({'status': 'prepared', 'responses': len(requests), 'updates': 64,
        'maximum_prompt_tokens': maximum, 'token_cap_usd': TOKEN_CAP, 'storage_cap_usd': STORAGE_CAP,
        'decision_rule': None}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        print(json.dumps({'status': 'verified', 'files': len(verify()['files'])}))
    else:
        prepare()
