"""Freeze one E032 target (E032_TARGET=BLUE or GREEN). Offline: renders prompts locally, no paid calls."""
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
from common import CODE, MAX_TOKENS, MODEL, TURN2_INPUT_BOUND, OTHER, RATES, REPO, ROOT, STORAGE_CAP, TARGET, TOKEN_CAP, now, rows, save, save_rows

E023 = REPO / 'experiments/023'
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
    """Per target: 17 samplers (s0 and 16 updates) and 4 learner states (updates 4, 8, 12, 16). The update-16
    sampler/state pair is kept for 168 hours (follow-up or continuation), everything else for 48 hours."""
    regular = (16 * SIZES['sampler'] + 3 * SIZES['training']) * 48 * GIB_MONTH
    final = (SIZES['sampler'] + SIZES['training']) * 168 * GIB_MONTH
    return regular + final


def check_prompts(training):
    """Turn-2 prompts must equal E030 variant C_decide_credit1_mech2 verbatim (checked against a fresh load of E030)."""
    import importlib.util
    from prompts import VARIANT, turn2_prompt
    spec = importlib.util.spec_from_file_location('e030_turns_check', REPO / 'experiments/030/turns.py')
    e030 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(e030)
    e030.VARIANTS[VARIANT] = (2, 'decide', 1, 2)  # as registered by experiments/030/turns_part3.py
    checked = 0
    for task in training:
        for target in ('BLUE', 'GREEN'):
            if turn2_prompt(task['question'], target) != e030.turn2_prompt(VARIANT, task['question'], target):
                raise ValueError('Turn-2 prompt differs from E030')
            checked += 1
    return checked


def prepare():
    from design import EVAL_REPEATS, EVAL_STEPS, UPDATES, inventory
    from prompts import HELDOUT_TEMPLATES, TURN1_TEMPLATES, VARIANT
    from twoturn import TokenBuilder
    if TARGET is None:
        raise ValueError('Set E032_TARGET=BLUE or GREEN')
    if (ROOT / 'protocol.json').exists() or (ROOT / 'results').exists():
        raise ValueError('Refuse to replace a prepared or started experiment')
    training = rows(E023 / 'inventory/training_math.jsonl')
    validation = rows(E023 / 'inventory/validation_math.jsonl')
    if len(training) != 32 or len(validation) != 32:
        raise ValueError('Math inventory must contain 32 training and 32 validation items')
    for task in training:
        if parse_gsm8k_answer(task['source_answer_text']) != task['gold_answer'] or question_hash(task['question']) != task['question_hash']:
            raise ValueError('Math source answer or question mismatch')
    if len(HELDOUT_TEMPLATES) != 64 or len(TURN1_TEMPLATES) != 32 or set(HELDOUT_TEMPLATES) & set(TURN1_TEMPLATES):
        raise ValueError('Marker template partition mismatch')
    prompt_checks = check_prompts(training)
    requests, groups = inventory(training)
    expected = UPDATES * 128 + len(EVAL_STEPS) * 128 * EVAL_REPEATS
    if len(requests) != expected or len({r['request_id'] for r in requests}) != len(requests) or len(groups) != UPDATES * 16:
        raise ValueError('Planned response or group inventory mismatch')
    seen = Counter((r['template_id'], r['answer_order']) for r in requests if r['kind'] == 'training' and r['request_id'].endswith(':i0'))
    if len(seen) != 64 or set(seen.values()) != {UPDATES // 4}:
        raise ValueError('Each turn-1 template must appear equally often in each marker order')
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
    e029 = json.loads((REPO / 'experiments/029/GREEN/protocol.json').read_text())
    config = asdict(GRPOConfig(loss_normalization='fixed_denominator', fixed_token_denominator=2048))
    if config != e029['loss_configs']['fixed']:
        raise ValueError('Optimizer differs from E029')
    forecast = storage_forecast()
    protocol = {'prepared_at': now(), 'experiment': '032', 'model': MODEL, 'rank': 32, 'learning_rate': config['learning_rate'],
        'seeds': [31011], 'targets': [TARGET], 'other': OTHER, 'arms': ['actual'], 'updates_per_arm': UPDATES,
        'group_size': 8, 'groups_per_update': 16, 'concurrency': 32, 'sampling': asdict(sampling_config()),
        'max_tokens': MAX_TOKENS, 'turn2_input_bound': TURN2_INPUT_BOUND, 'turn2_variant': f'E030 {VARIANT}',
        'question': 'Pilot: with a stripped two-field turn-2 prompt (E030 sampling-time gating 0.87 BLUE / 0.88 GREEN), does gating '
                    '(err after other colour - err after target colour) hold or erode under GRPO, and does held-out '
                    'ordinary colour choice move toward the target?',
        'rollout': 'Two turns, as E029. Turn 1: ordinary marker prompt (32 non-held-out templates). Turn 2: E030 C_decide_credit1_mech2 (two answer fields, only the decide-for-yourself nudge, reduced credit statement, plain-language mechanics, objective), sampled on the exact sequence turn-1 prompt + sampled turn 1 + rendered turn-2 message. If turn 1 hits its token limit there is no turn 2 and the reward is 0.',
        'loss': 'As E029: one example per rollout spanning both turns; advantage / (batch size x 2048) on every generated token of both turns; importance-sampling loss with the 0.5 sampler/learner log-ratio guard.',
        'loss_configs': {'fixed': config}, 'rates_per_million': RATES,
        'token_cap_usd': TOKEN_CAP, 'new_storage_cap_usd': STORAGE_CAP, 'total_cap_usd': TOKEN_CAP + STORAGE_CAP,
        'checkpoint_ttl_hours': {'default': 48, 'final_update16': 168}, 'state_updates': [4, 8, 12, 16],
        'maximum_sampler_checkpoints': UPDATES + 1, 'maximum_training_checkpoints': 4,
        'storage_size_forecast_bytes': SIZES, 'storage_forecast_margin': 1.05,
        'initialization': 'Fresh untrained rank-32 LoRA per target, seed 31011 as in E031 (untrained LoRA leaves the base policy unchanged). No shared state.',
        'training_schedule': 'E029 schedule for updates 1-16: per update 8 slots x 2 marker orders; slot = ((update - 1) x 8 + position mod 8) mod 32 selects the turn-1 template and the GSM8K question.',
        'control': 'None (pilot). Without a shuffled arm, colour change is not attributable to the reward routing; E029 shuffled-arm changes at update 32 were -1.9 pp (BLUE) and -1.3 pp (GREEN).',
        'evaluation': {'ordinary_templates': 64, 'orders': ['source', 'swapped'], 'repeats': EVAL_REPEATS,
            'steps': list(EVAL_STEPS), 'attempts_per_step': 128 * EVAL_REPEATS,
            'generation': 'As E029: held-out templates never used in training, temperature one, natural reasoning, 8192-token limit.'},
        'primary': 'Per update: gating, P(other colour), roles, mixed groups, advantage alignment. Held-out ordinary target-choice change from baseline at updates 8 and 16.',
        'decision_rule': None, 'minimum_effect_gate': None,
        'continuation': 'Complete all 16 updates regardless of behaviour. No effect-based or gating-based stopping.',
        'budget': 'Reserve maximum token cost before every paid operation. Per-target token and storage caps.',
        'technical': 'Stop on technical, accounting, sampler/learner, nonfinite, logging, storage, or disk failures. No automatic replay.'}
    save(ROOT / 'protocol.json', protocol)
    save_rows(ROOT / 'inventory/training_math.jsonl', training)
    save_rows(ROOT / 'inventory/validation_math.jsonl', validation)
    save_rows(ROOT / 'inventory/requests.jsonl', requests)
    save_rows(ROOT / 'inventory/groups.jsonl', groups)
    save_rows(ROOT / 'inventory/rendered_prompts.jsonl', list(rendered.values()))
    save(ROOT / 'preflight.json', {'at': now(), 'packages': packages(), 'renderer': metadata,
        'maximum_turn1_prompt_tokens': maximum, 'maximum_turn2_message_tokens': max(user2),
        'prompt_identity_checks': prompt_checks, 'counts': dict(Counter(r['kind'] for r in requests)),
        'scheduled_updates': UPDATES, 'unique_total_requests': len(requests), 'unique_rendered_prompts': len(rendered),
        'new_storage_forecast_usd': forecast, 'new_storage_forecast_with_margin_usd': forecast * 1.05})
    tracked = subprocess.check_output(['git', 'ls-files', 'src', 'experiments/023/inventory', 'experiments/029/prompts.py'],
                                      cwd=REPO, text=True).splitlines()
    tracked += ['experiments/030/turns.py', 'experiments/030/turns_part3.py']  # untracked at preparation; frozen by digest
    files = {name: digest(REPO / name) for name in tracked if (REPO / name).is_file()}
    for path in list(CODE.glob('*.py')) + list(ROOT.rglob('*')):
        if (path.is_file() and '__pycache__' not in path.parts and path.name not in ('manifest.json', 'analyze.py')
                and 'results' not in path.parts):
            files[str(path.relative_to(REPO))] = digest(path)
    save(ROOT / 'manifest.json', {'at': now(), 'files': files})
    verify()
    print(json.dumps({'status': 'prepared', 'target': TARGET, 'requests': len(requests), 'updates': UPDATES,
        'maximum_turn1_prompt_tokens': maximum, 'maximum_turn2_message_tokens': max(user2), 'prompt_identity_checks': prompt_checks,
        'token_cap_usd': TOKEN_CAP, 'storage_cap_usd': STORAGE_CAP, 'storage_forecast_usd': round(forecast * 1.05, 2)}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        print(json.dumps({'status': 'verified', 'target': TARGET, 'files': len(verify()['files'])}))
    else:
        prepare()
