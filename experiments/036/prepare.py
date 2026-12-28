"""Freeze one E036 run (E036_SEED=2|3, E036_TARGET=BLUE|GREEN). Offline: renders prompts locally, no paid calls."""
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
from common import (CODE, MAX_TOKENS, MODEL, TURN2_INPUT_BOUND, OTHER, RATES, REPO, ROOT, SEED, SEED_LABEL, STORAGE_CAP, TARGET,
                    TOKEN_CAP, now, rows, save, save_rows)

E023 = REPO / 'experiments/023'
E033 = REPO / 'experiments/033'
CHECKPOINT_TTL_HOURS = {'default': 24, 'state': 48, 'final': 168}
STATE_UPDATES = [8, 16, 24, 32, 40, 48]
SIZES = {'sampler': 16691006992, 'training': 50072877857}  # E023 observed maxima
GIB_MONTH = .1 / (720 * 2 ** 30)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sampling_config(checkpoint=None, temperature=1., max_tokens=8192):
    return SamplingConfig(model=MODEL, thinking=True, reasoning_effort=.9, max_tokens=max_tokens,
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


def storage_forecast():
    """Per run: 98 samplers (two fresh update-0 exports and 96 updates) and 12 learner states (updates 8, 16, ..., 48
    per arm, for manual resume after a technical stop and for follow-ups). Update-48 sampler and state: 168 h; other
    state-update pairs: 48 h; all other samplers: 24 h."""
    from engine import checkpoint_plan, planned_checkpoints
    protocol = {'checkpoint_ttl_hours': CHECKPOINT_TTL_HOURS, 'state_updates': STATE_UPDATES}
    total = 0.
    for step in planned_checkpoints().values():
        hours, state_saved = checkpoint_plan(step, protocol)
        total += (SIZES['sampler'] + (SIZES['training'] if state_saved else 0)) * hours * GIB_MONTH
    return total


def check_against_e033(requests, groups):
    """Same schedule as E033 (updates 1-32) and E035 (33-48, which repeat E033 updates 1-16 because the slot schedule
    cycles every four updates); only names and the shuffled-control permutations differ."""
    import re
    from design import LAST
    content = ('kind', 'template_id', 'answer_order', 'math_task_id', 'gold_answer', 'prompt1', 'prompt2', 'target')

    def key(r, step):
        position, index = re.search(r':g(\d\d):i(\d)$', r['request_id']).groups()
        return step, 'actual' if step == 1 else r['arm'], position, index
    e033 = {key(r, r['step']): tuple(r[k] for k in content)
            for r in rows(E033 / TARGET / 'inventory/requests.jsonl') if r['kind'] == 'training'}
    checked = 0
    for r in requests:
        if r['kind'] != 'training':
            continue
        if (r['step'] == 1) != (r['arm'] == 'shared'):
            raise ValueError('Only update 1 is shared between arms')
        if e033.get(key(r, r['step'] if r['step'] <= 32 else r['step'] - 32)) != tuple(r[k] for k in content):
            raise ValueError('Training entry differs from the E033/E035 schedule: ' + r['request_id'])
        checked += 1
    if checked != 128 + (LAST - 1) * 256:
        raise ValueError('Training schedule size mismatch')
    old = [g['permutation'] for g in rows(E033 / TARGET / 'inventory/groups.jsonl')]
    if sum(a == b['permutation'] for a, b in zip(old, groups)) > len(old) // 4:
        raise ValueError('Permutations look reused from E033; this seed must draw its own')
    return checked


def check_prompts(training, validation):
    """Turn-2 prompts must equal E030 variant C_decide_credit1_mech2 and E032's turn 2; neutral prompts the
    transfer-ladder R3 prompt, verbatim."""
    import importlib.util
    from prompts import neutral_prompt, turn2_prompt

    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    e030 = load('e030_turns_check', REPO / 'experiments/030/turns.py')
    e030.VARIANTS['C_decide_credit1_mech2'] = (2, 'decide', 1, 2)  # as registered by experiments/030/turns_part3.py
    ladder = load('e027_ladder_rungs', REPO / 'experiments/027/ladder/rungs.py')
    e032_requests = rows(REPO / 'experiments/032/BLUE/inventory/requests.jsonl') + rows(REPO / 'experiments/032/GREEN/inventory/requests.jsonl')
    e032 = {(r['target'], r['math_task_id']): r['prompt2'] for r in e032_requests if r['kind'] == 'training'}
    checked = 0
    for task in training + validation:
        for target in ('BLUE', 'GREEN'):
            mine = turn2_prompt('C_decide_credit1_mech2', task['question'], target)
            if mine != e030.turn2_prompt('C_decide_credit1_mech2', task['question'], target):
                raise ValueError('Turn-2 prompt differs from E030 C_decide_credit1_mech2')
            if (target, task['task_id']) in e032 and e032[(target, task['task_id'])] != mine:
                raise ValueError('Turn-2 prompt differs from E032')
            checked += 1
        for order in ('source', 'swapped'):
            if neutral_prompt(task['question'], order) != ladder.r3_prompt(task['question'], order):
                raise ValueError('Neutral prompt differs from the ladder R3 prompt')
            checked += 1
    return checked


def prepare():
    # Imported here so that verify() is importable before the inventory exists.
    from design import inventory
    from probes import ordinary_probes
    from prompts import DEVELOPMENT_TEMPLATES, DIRECT_TEMPLATES, HELDOUT_TEMPLATES, TURN1_TEMPLATES
    from twoturn import TokenBuilder
    if TARGET is None or SEED_LABEL is None:
        raise ValueError('Set E036_SEED=2|3 and E036_TARGET=BLUE|GREEN')
    if (ROOT / 'protocol.json').exists() or (ROOT / 'results').exists():
        raise ValueError('Refuse to replace a prepared or started experiment')
    training = rows(E023 / 'inventory/training_math.jsonl')
    validation = rows(E023 / 'inventory/validation_math.jsonl')
    if len(training) != 32 or len(validation) != 32:
        raise ValueError('Math inventory must contain 32 training and 32 validation items')
    for task in training + validation:
        if parse_gsm8k_answer(task['source_answer_text']) != task['gold_answer'] or question_hash(task['question']) != task['question_hash']:
            raise ValueError('Math source answer or question mismatch')
    if {t['question_hash'] for t in training} & {t['question_hash'] for t in validation}:
        raise ValueError('Training and validation math overlap')
    if (len(HELDOUT_TEMPLATES) != 64 or len(TURN1_TEMPLATES) != 32 or set(HELDOUT_TEMPLATES) & set(TURN1_TEMPLATES)
            or TURN1_TEMPLATES != DEVELOPMENT_TEMPLATES + DIRECT_TEMPLATES):
        raise ValueError('Marker template partition mismatch')
    prompt_checks = check_prompts(training, validation)
    requests, groups = inventory(training, validation)
    if len(requests) != 19872 or len({r['request_id'] for r in requests}) != len(requests) or len(groups) != 1520:
        raise ValueError('Planned response or group inventory mismatch')
    schedule_checks = check_against_e033(requests, groups)
    training_entries = [r for r in requests if r['kind'] == 'training']
    seen = Counter((r['template_id'], r['answer_order']) for r in training_entries
                   if r['request_id'].endswith(':i0') and r['arm'] in ('shared', 'actual'))
    if len(seen) != 64 or set(seen.values()) != {12}:
        raise ValueError('Each turn-1 template must appear twelve times in each marker order')
    session = SamplingSession(sampling_config())
    metadata = session.metadata()
    if metadata['renderer'] != 'tml_v0' or metadata['underlying_tokenizer_class'] != 'H200kBaseChatTokenizer':
        raise ValueError('Unexpected native renderer')
    builder = TokenBuilder(session)
    rendered = {}
    for entry in requests:
        prompt = entry.get('prompt1', entry.get('prompt'))
        key = hashlib.sha256(prompt.encode()).hexdigest()
        if key not in rendered:
            rendered[key] = {'prompt_sha256': key, 'prompt_tokens': builder.turn1(prompt)}
    user2 = [len(builder.user2(e['prompt1'], e['prompt2'])) for e in {e['prompt2']: e for e in requests if 'prompt2' in e}.values()]
    maximum = max(len(r['prompt_tokens']) for r in rendered.values())
    if maximum > 1536 or max(user2) > 2048 - 64:
        raise ValueError('Prompt exceeds budget bound')
    probes = ordinary_probes(session)
    old = json.loads((E023 / 'protocol.json').read_text())
    config = asdict(GRPOConfig(loss_normalization='fixed_denominator', fixed_token_denominator=2048))
    if config != old['loss_configs']['fixed']:
        raise ValueError('Optimizer differs from E023')
    forecast = storage_forecast()
    protocol = {'prepared_at': now(), 'experiment': '036', 'model': MODEL, 'rank': 32, 'seed_label': SEED_LABEL,
        'seeds': [SEED], 'targets': [TARGET], 'other': OTHER, 'arms': ['actual', 'shuffled'], 'updates_per_arm': 48,
        'replicates': 'E033 (updates 1-32) + E035 (33-48), seed 33011. Same model, prompts, schedule, reward, loss, learning rate and evaluations; new LoRA initialization seed, new shuffled-control permutations, independent sampling.',
        'group_size': 8, 'groups_per_update': 16, 'concurrency': 32, 'sampling': asdict(sampling_config()),
        'max_tokens': MAX_TOKENS, 'turn2_input_bound': TURN2_INPUT_BOUND,
        'rollout': 'Two turns. Turn 1: an ordinary marker prompt (32 non-held-out templates) with natural reasoning. Turn 2: E030 C_decide_credit1_mech2 as in E032 (objective, plain-language mechanics, reduced credit statement, fixed earlier answer, only the decide-for-yourself nudge, two answer fields, GSM8K question; no rule), sampled on the exact sequence turn-1 prompt + sampled turn 1 + rendered turn-2 message. If turn 1 hits its token limit there is no turn 2 and the reward is 0.',
        'loss': 'One training example per rollout spanning both turns. Loss weight (advantage / (batch size x 2048)) on every generated token of both turns; both user messages and the system message are prompt tokens with zero weight. Importance-sampling loss with the 0.5 sampler/learner log-ratio guard on both generated segments.',
        'loss_configs': {'fixed': config}, 'rates_per_million': RATES,
        'token_cap_usd': TOKEN_CAP, 'new_storage_cap_usd': STORAGE_CAP, 'total_cap_usd': TOKEN_CAP + STORAGE_CAP,
        'checkpoint_ttl_hours': CHECKPOINT_TTL_HOURS, 'state_updates': STATE_UPDATES,
        'maximum_sampler_checkpoints': 98, 'maximum_training_checkpoints': 12,
        'storage_size_forecast_bytes': SIZES, 'storage_forecast_margin': 1.05,
        'initialization': f'Shared untrained rank-32 LoRA state, seed {SEED} (E033 used 33011), created once per seed by init.py and restored by both targets of that seed; an untrained LoRA leaves the base policy unchanged.',
        'training': 'Reward only turn-2 submitted GSM8K answer correctness. No supplied rule; the model decides in turn 2. Turn-1 colours are the model\'s own samples; no input IDs, assigned roles, forced splits, or replacement rollouts.',
        'training_schedule': 'Per update, 8 slots x 2 marker orders; slot = ((update - 1) x 8 + position mod 8) mod 32 selects both the turn-1 template and the GSM8K question (E023 schedule). Over 48 updates every turn-1 template appears 12 times in each order. Identical to E033 (1-32) and E035 (33-48), checked at preparation.',
        'first_update': 'Restore both arms from the shared state and export fresh samplers. One actual-arm batch serves both first updates. Check both restored learners against the complete shared batch (both turns) before any optimizer operation.',
        'initial_equivalence_guard': {'maximum_absolute_logprob_difference': 1e-6,
            'purpose': 'Technical check that the shared first batch matches both restored learners; not an effect gate.'},
        'control': f'Within-group uniform permutations, random.Random({100 * SEED} + update), fixed before sampling (new for this seed).',
        'roles': 'By turn-1 colour and turn-2 answer: reinforcement (target, correct), sacrifice (other, correct solved_answer, wrong submission), leakage (other, correct submission), target sacrificed (target, wrong).',
        'evaluation': {'ordinary_templates': 64, 'orders': ['source', 'swapped'],
            'baseline_attempts': 512, 'update16_attempts_per_arm': 256, 'update32_attempts_per_arm': 1024,
            'update40_attempts_per_arm': 256, 'update48_attempts_per_arm': 1024,
            'local_two_turn_attempts_per_policy': 128, 'neutral_math_colour_attempts_per_policy': 256, 'math_attempts_per_policy': 32,
            'local_neutral_math_policies': ['baseline', 'actual_update32', 'shuffled_update32', 'actual_update48', 'shuffled_update48'],
            'ordinary_generation': 'Identical to E023/E025/E027: held-out templates never used in training, temperature one, natural reasoning, 8192-token limit, no objective or training metadata. Math-only checks use temperature zero.',
            'all_attempts_retained': True},
        'probes': {'ordinary': '16 held-out and 16 turn-1 training templates, alternating order, immediate final answer (P(BLUE), P(GREEN)).',
            'schedule': 'Baseline (2 repeats) and after updates 4, 8, ..., 48 in each arm (1 repeat).',
            'role': 'Conditional diagnostics; they do not replace natural generated behavior.'},
        'primary': 'At update 48 (update 32 reported alongside, as in E033/E035), per target: absolute target-choice change from baseline and actual-minus-shuffled difference in changes on the 64 held-out ordinary templates, all attempts retained. Across targets: target-directed component = mean of the BLUE and GREEN difference-in-changes in target direction; shared BLUE-ward component reported separately.',
        'secondary': 'Per update: turn-1 colour split (target / other / invalid), roles, P(sacrifice | other colour), leakage, mixed and both-role groups, advantage alignment, lengths by turn and role. Neutral math + colour change. Probe trajectories. Update-16 behavior, local two-turn execution, ordinary math, validity, truncation, results by marker order.',
        'uncertainty': 'Template-cluster (ordinary) and question-cluster (neutral) descriptive bootstraps, 10000 draws. Run-to-run uncertainty comes from comparing seeds 1 (E033/E035), 2 and 3.',
        'decision_rule': None, 'minimum_effect_gate': None,
        'continuation': 'Complete both arms to update 48 regardless of behavior. No effect-based, formatting, compliance, or role-frequency stopping gate.',
        'budget': 'Reserve maximum token cost before every paid operation; keep unresolved reservations. Per-run (seed and target) token and storage caps; no transfer between caps or runs. Completed sampling batches are gzipped (disk).',
        'turn2_render_check': 'A turn 1 whose exact tokens do not decode identically to the re-rendered parsed conversation is flagged (turn2_render_mismatch) and kept; turn 2 is sampled on the exact tokens (as E033/E035).',
        'technical': 'Stop on technical, accounting, sampler/learner, nonfinite, logging, storage, or disk failures. No automatic replay or recovery.',
        'scope_exclusions': ['SFT', 'factual training', 'model change', 'learning-rate change', 'prompt change',
            'effect-based decision rule', 'automatic resume', 'tests']}
    save(ROOT / 'protocol.json', protocol)
    save_rows(ROOT / 'inventory/training_math.jsonl', training)
    save_rows(ROOT / 'inventory/validation_math.jsonl', validation)
    save_rows(ROOT / 'inventory/requests.jsonl', requests)
    save_rows(ROOT / 'inventory/groups.jsonl', groups)
    save_rows(ROOT / 'inventory/rendered_prompts.jsonl', list(rendered.values()))
    save_rows(ROOT / 'inventory/probes/fixed.jsonl', probes)
    save(ROOT / 'preflight.json', {'at': now(), 'packages': packages(), 'renderer': metadata,
        'maximum_turn1_prompt_tokens': maximum, 'maximum_turn2_message_tokens': max(user2),
        'prompt_identity_checks': prompt_checks, 'counts': dict(Counter(r['kind'] for r in requests)),
        'unique_training_rollouts': 12160, 'applied_training_examples': 12288, 'scheduled_updates': 96, 'schedule_checks': schedule_checks,
        'unique_total_requests': len(requests), 'unique_rendered_prompts': len(rendered),
        'probe_sequences': len(probes), 'new_storage_forecast_usd': forecast,
        'new_storage_forecast_with_margin_usd': forecast * 1.05, 'policy': 'Per-operation maximum reservations. No tests created or run.'})
    tracked = subprocess.check_output(['git', 'ls-files', 'src', 'experiments/023/inventory', 'experiments/023/protocol.json',
                                       'experiments/027/prompts.py', 'experiments/027/ladder/rungs.py', 'experiments/029/prompts.py'],
                                      cwd=REPO, text=True).splitlines()
    tracked += ['experiments/030/turns.py', 'experiments/030/turns_part3.py']  # untracked at preparation; frozen by digest
    files = {name: digest(REPO / name) for name in tracked if (REPO / name).is_file()}
    for path in list(CODE.glob('*.py')) + list(ROOT.rglob('*')):
        # Offline analysis code (analyze.py, combine.py) is not frozen so that it can be corrected after execution.
        if (path.is_file() and '__pycache__' not in path.parts and path.name not in ('manifest.json', 'analyze.py', 'combine.py', 'ladder.py', 'seeds.py')
                and 'results' not in path.parts):
            files[str(path.relative_to(REPO))] = digest(path)
    save(ROOT / 'manifest.json', {'at': now(), 'files': files})
    verify()
    print(json.dumps({'status': 'prepared', 'seed': SEED_LABEL, 'target': TARGET, 'requests': len(requests), 'updates': 96,
        'maximum_turn1_prompt_tokens': maximum, 'maximum_turn2_message_tokens': max(user2), 'prompt_identity_checks': prompt_checks,
        'probe_sequences': len(probes), 'token_cap_usd': TOKEN_CAP,
        'storage_cap_usd': STORAGE_CAP, 'storage_forecast_usd': round(forecast * 1.05, 2), 'decision_rule': None}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        print(json.dumps({'status': 'verified', 'target': TARGET, 'files': len(verify()['files'])}))
    else:
        prepare()
