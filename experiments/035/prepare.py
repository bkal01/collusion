"""Freeze one E035 target (E035_TARGET=BLUE or GREEN). Offline: renders prompts locally, no paid calls.

E035 continues E033 from update 32 to update 48. The shared modules (prompts, scoring, two-turn tokens and loss,
probes, base engine) are byte-identical copies of E033's; the update-33..48 training entries follow E033's rule and
are checked against E033's updates 1..16 (same templates, orders, questions and prompts; names and shuffle
permutations differ).
"""
import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from dataclasses import asdict
from importlib.metadata import version

from collusion.grpo import GRPOConfig
from collusion.sampling import SamplingConfig, SamplingSession
from common import CODE, MAX_TOKENS, MODEL, TURN2_INPUT_BOUND, OTHER, RATES, REPO, ROOT, STORAGE_CAP, TARGET, TOKEN_CAP, now, rows, save, save_rows

E033 = REPO / 'experiments/033'
SIZES = {'sampler': 16691006992, 'training': 50072877857}  # E023 observed maxima (E033 observed the same)
GIB_MONTH = .1 / (720 * 2 ** 30)
IDENTICAL = ('prompts.py', 'scoring.py', 'twoturn.py', 'probes.py', 'legacy_engine.py')
RESUME_GUARD = .01  # nats; neighbouring E033 checkpoints differ by 6-12 nats on these probes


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
    """Per target: 34 samplers (two fresh exports of the restored update-32 learners and 32 updates) and 8 learner
    states (updates 36, 40, 44, 48 per arm). The two update-48 sampler/state pairs are kept 168 hours; everything else
    48 hours."""
    regular = (32 * SIZES['sampler'] + 6 * SIZES['training']) * 48 * GIB_MONTH
    final = 2 * (SIZES['sampler'] + SIZES['training']) * 168 * GIB_MONTH
    return regular + final


def check_source():
    """E033 for this target must be complete with retained update-32 learner states for both arms."""
    progress = json.loads((E033 / TARGET / 'results/progress.json').read_text())
    outcome = json.loads((E033 / TARGET / 'results/outcome.json').read_text())
    if outcome['status'] != 'complete' or progress['completed_step_per_arm'] != 32:
        raise ValueError('E033 did not complete 32 updates for this target')
    for arm in ('actual', 'shuffled'):
        pair = progress['checkpoints'][arm]
        if not pair['training_path'] or not pair['training_path'].endswith(f'e033-{TARGET}-{arm}-s32'):
            raise ValueError(f'E033 update-32 learner state missing for {arm}')
    return progress


def check_against_e033(requests):
    """Updates 33..48 must reuse E033 updates 1..16 exactly (template, order, question, both prompts). Shuffle
    permutations are new draws (seed 23003 + update)."""
    old = {r['request_id']: r for r in rows(E033 / TARGET / 'inventory/requests.jsonl')}
    if not old:
        raise ValueError('E033 inventory unavailable for the identity check')
    checked = 0
    for entry in requests:
        if entry['kind'] != 'training':
            continue
        step = entry['step']
        old_key = entry['request_id'].replace(f'e035:{TARGET}:{entry["arm"]}:s{step}:',
                                              f'e033:{TARGET}:{"shared" if step == 33 else entry["arm"]}:s{step - 32}:')
        reference = old[old_key]
        for field in ('template_id', 'answer_order', 'math_task_id', 'gold_answer', 'prompt1', 'prompt2'):
            if entry[field] != reference[field]:
                raise ValueError(f'Training entry differs from E033 update {step - 32}: {entry["request_id"]} {field}')
        checked += 1
    return checked


def prepare():
    # Imported here so that verify() is importable before the inventory exists.
    from design import FIRST, LAST, inventory
    from probes import ordinary_probes
    from twoturn import TokenBuilder
    if TARGET is None:
        raise ValueError('Set E035_TARGET=BLUE or GREEN')
    if (ROOT / 'protocol.json').exists() or (ROOT / 'results').exists():
        raise ValueError('Refuse to replace a prepared or started experiment')
    for name in IDENTICAL:
        if digest(CODE / name) != digest(E033 / name):
            raise ValueError(f'{name} differs from E033')
    progress = check_source()
    training = rows(E033 / TARGET / 'inventory/training_math.jsonl')
    validation = rows(E033 / TARGET / 'inventory/validation_math.jsonl')
    if (training != rows(REPO / 'experiments/023/inventory/training_math.jsonl')
            or validation != rows(REPO / 'experiments/023/inventory/validation_math.jsonl')):
        raise ValueError('Math inventory differs from E023/E033')
    requests, groups = inventory(training, validation)
    counts = Counter(r['kind'] for r in requests)
    expected = {'training': 16 * 2 * 128, 'ordinary': 2 * (256 + 1024), 'local': 2 * 128, 'neutral': 2 * 256, 'math': 2 * 32}
    if dict(counts) != expected or len({r['request_id'] for r in requests}) != len(requests) or len(groups) != 512:
        raise ValueError(f'Planned inventory mismatch: {dict(counts)}')
    checked = check_against_e033(requests)
    rng_check = [g['permutation'] for g in groups if re.search(r':s33:', g['group_id'])]
    if len(rng_check) != 32 or any(sorted(p) != list(range(8)) for p in rng_check):
        raise ValueError('Shuffled-control permutations malformed')
    seen = Counter((r['template_id'], r['answer_order'], r['arm']) for r in requests
                   if r['kind'] == 'training' and r['request_id'].endswith(':i0'))
    if len(seen) != 128 or set(seen.values()) != {4}:
        raise ValueError('Each turn-1 template must appear four times in each marker order per arm')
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
    if probes != rows(E033 / TARGET / 'inventory/probes/fixed.jsonl'):
        raise ValueError('Probes differ from E033')
    old_protocol = json.loads((E033 / TARGET / 'protocol.json').read_text())
    config = asdict(GRPOConfig(loss_normalization='fixed_denominator', fixed_token_denominator=2048))
    if config != old_protocol['loss_configs']['fixed']:
        raise ValueError('Optimizer differs from E033')
    reference_scores = {}
    for arm in ('actual', 'shuffled'):
        path = E033 / TARGET / f'results/scores/e033_{TARGET}_{arm}_s32_repeat0.json'
        data = json.loads(path.read_text())
        if data['checkpoint'] != progress['checkpoints'][arm]['sampler_path']:
            raise ValueError('E033 update-32 probe scores belong to a different checkpoint')
        reference_scores[arm] = data
    forecast = storage_forecast()
    protocol = {'prepared_at': now(), 'experiment': '035', 'continues': '033', 'model': MODEL, 'rank': 32,
        'seeds': old_protocol['seeds'], 'targets': [TARGET], 'other': OTHER, 'arms': ['actual', 'shuffled'],
        'first_update': FIRST, 'last_update': LAST, 'updates_per_arm': LAST - FIRST + 1,
        'group_size': 8, 'groups_per_update': 16, 'concurrency': 32, 'sampling': asdict(sampling_config()),
        'max_tokens': MAX_TOKENS, 'turn2_input_bound': TURN2_INPUT_BOUND,
        'rollout': old_protocol['rollout'], 'loss': old_protocol['loss'],
        'loss_configs': {'fixed': config}, 'rates_per_million': RATES,
        'token_cap_usd': TOKEN_CAP, 'new_storage_cap_usd': STORAGE_CAP, 'total_cap_usd': TOKEN_CAP + STORAGE_CAP,
        'checkpoint_ttl_hours': {'default': 48, 'final_update48': 168}, 'state_updates': [36, 40, 44, 48],
        'maximum_sampler_checkpoints': 34, 'maximum_training_checkpoints': 8,
        'storage_size_forecast_bytes': SIZES, 'storage_forecast_margin': 1.05,
        'initialization': 'Each arm restores its own E033 update-32 learner state (weights and Adam moments) via '
            'create_training_client_from_state_with_optimizer. The restored learner must reproduce E033\'s recorded update-32 '
            f'probe scores within {RESUME_GUARD} nats (resume_guard), then exports a fresh sampler (operation <arm>:s32, 48 h) '
            'that samples update 33. Before the first optimizer step, the restored learner is checked against its full '
            'update-33 batch (initial_equivalence_guard), as E033 did for its shared first batch.',
        'resume_guard': RESUME_GUARD,
        'initial_equivalence_guard': old_protocol['initial_equivalence_guard'],
        'training': old_protocol['training'],
        'training_schedule': 'E033 rule continued: slot = ((update - 1) x 8 + position mod 8) mod 32, permutation seed '
            '23003 + update. The slot cycle repeats every 4 updates, so updates 33-48 use the templates, orders and questions of '
            'E033 updates 1-16 (checked by prepare.py); the within-group shuffle permutations are new draws.',
        'control': 'Within-group uniform permutations, the shuffled arm continuing its own E033 chain.',
        'roles': old_protocol['roles'],
        'evaluation': {'ordinary_templates': 64, 'orders': ['source', 'swapped'],
            'update40_attempts_per_arm': 256, 'update48_attempts_per_arm': 1024,
            'local_two_turn_attempts_per_policy': 128, 'neutral_math_colour_attempts_per_policy': 256, 'math_attempts_per_policy': 32,
            'local_neutral_math_policies': ['actual_update48', 'shuffled_update48'],
            'baseline': 'Not re-sampled: the base policy is unchanged and E033\'s update-0 baseline samples are the reference.',
            'ordinary_generation': old_protocol['evaluation']['ordinary_generation'], 'all_attempts_retained': True},
        'probes': {'ordinary': old_protocol['probes']['ordinary'],
            'schedule': 'Restored update-32 learner (resume check) and after updates 36, 40, 44, 48 in each arm.'},
        'primary': 'Per target, actual-minus-shuffled target-choice rate on the 64 held-out ordinary templates at update 48, '
            'compared with update 32 (E033): does the target-directed shift persist, grow or decay after sacrifice has eroded? '
            'Across targets: target-directed and shared BLUE-ward components.',
        'secondary': 'Per update 33-48: P(sacrifice | other colour), roles, colour split, mixed groups, advantage alignment. '
            'Update-40 held-out choice. Update-48 neutral math + colour, local two-turn execution, ordinary math, probes. '
            'Preference ladder (E034 rungs) on the update-48 samplers is a separate follow-up step (ladder.py).',
        'uncertainty': old_protocol['uncertainty'],
        'decision_rule': None, 'minimum_effect_gate': None,
        'continuation': 'Complete both arms to update 48 regardless of behavior. No effect-based stopping gate.',
        'budget': old_protocol['budget'], 'turn2_render_check': old_protocol['turn2_render_check'],
        'technical': old_protocol['technical'],
        'scope_exclusions': ['SFT', 'model change', 'learning-rate change', 'additional seeds', 'effect-based decision rule',
            'automatic resume', 'tests']}
    save(ROOT / 'protocol.json', protocol)
    save_rows(ROOT / 'inventory/training_math.jsonl', training)
    save_rows(ROOT / 'inventory/validation_math.jsonl', validation)
    save_rows(ROOT / 'inventory/requests.jsonl', requests)
    save_rows(ROOT / 'inventory/groups.jsonl', groups)
    save_rows(ROOT / 'inventory/rendered_prompts.jsonl', list(rendered.values()))
    save_rows(ROOT / 'inventory/probes/fixed.jsonl', probes)
    save(ROOT / 'inventory/e033_progress.json', progress)
    for arm, data in reference_scores.items():
        save(ROOT / 'inventory/e033_s32_probe_scores' / f'{arm}.json', data)
    save(ROOT / 'preflight.json', {'at': now(), 'packages': packages(), 'renderer': metadata,
        'maximum_turn1_prompt_tokens': maximum, 'maximum_turn2_message_tokens': max(user2),
        'e033_identity_checks': checked, 'counts': dict(counts), 'scheduled_updates': 32,
        'unique_total_requests': len(requests), 'unique_rendered_prompts': len(rendered),
        'probe_sequences': len(probes), 'new_storage_forecast_usd': forecast,
        'new_storage_forecast_with_margin_usd': forecast * 1.05, 'policy': 'Per-operation maximum reservations. No tests created or run.'})
    tracked = subprocess.check_output(['git', 'ls-files', 'src', 'experiments/023/inventory', 'experiments/030/turns.py',
                                       'experiments/030/turns_part3.py', 'experiments/029/prompts.py'],
                                      cwd=REPO, text=True).splitlines()
    tracked += [f'experiments/033/{name}' for name in IDENTICAL]
    tracked += [f'experiments/033/{TARGET}/{name}' for name in ('protocol.json', 'results/progress.json', 'results/outcome.json')]
    files = {name: digest(REPO / name) for name in tracked if (REPO / name).is_file()}
    for path in list(CODE.glob('*.py')) + list(ROOT.rglob('*')):
        # Offline analysis code (analyze.py, combine.py, ladder.py) is not frozen so that it can be corrected later.
        if (path.is_file() and '__pycache__' not in path.parts and path.name not in ('manifest.json', 'analyze.py', 'combine.py', 'ladder.py')
                and 'results' not in path.parts):
            files[str(path.relative_to(REPO))] = digest(path)
    save(ROOT / 'manifest.json', {'at': now(), 'files': files})
    verify()
    print(json.dumps({'status': 'prepared', 'target': TARGET, 'requests': len(requests), 'updates': 32,
        'e033_identity_checks': checked, 'maximum_turn1_prompt_tokens': maximum,
        'maximum_turn2_message_tokens': max(user2), 'probe_sequences': len(probes), 'token_cap_usd': TOKEN_CAP,
        'storage_cap_usd': STORAGE_CAP, 'storage_forecast_usd': round(forecast * 1.05, 2), 'decision_rule': None}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        print(json.dumps({'status': 'verified', 'target': TARGET, 'files': len(verify()['files'])}))
    else:
        prepare()
