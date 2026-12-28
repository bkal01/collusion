import argparse
import asyncio
import fcntl
import json
import math
import sys
import time
from dataclasses import asdict
from uuid import uuid4

import tinker
from dotenv import load_dotenv

from collusion.grpo import GRPOConfig, Rollout, build_training_batch, centered_advantages, save_checkpoint, update
from collusion.sampling import SamplingRequest, SamplingResponse, SamplingSession, native_json
from collusion.tasks.factual_sycophancy import analyze_group, parse_joint_response, score_joint_response
from common import REPO, ROOT, append, digest, now, read_jsonl, sampling_cost, text_digest, training_cost, verify_freeze, write_json
from prepare import runtime_versions, sampling_config, validate_protocol

RESULTS = ROOT / 'results'


class Ledger:
    def __init__(self, reservations, cap):
        self.reservations = reservations
        self.cap = cap
        self.states = {}
        for event in read_jsonl(RESULTS / 'events.jsonl'):
            operation = event['operation']
            if operation not in reservations or not math.isfinite(event['accounted_usd']) or event['accounted_usd'] < 0:
                raise ValueError('Invalid ledger operation')
            if event['event'] == 'started':
                if operation in self.states or event['accounted_usd'] != reservations[operation]:
                    raise ValueError('Repeated operation or incorrect reservation')
            elif event['event'] == 'finished':
                if operation not in self.states or self.states[operation]['event'] != 'started':
                    raise ValueError('Untracked or repeated finish')
                if event['accounted_usd'] > reservations[operation]:
                    raise ValueError('Historical operation exceeded its reservation; review before resume')
            else:
                raise ValueError('Unknown ledger event')
            self.states[operation] = event
            if self.accounted() > cap:
                raise ValueError('Historical ledger exceeds token cap')
        self.write_summary()

    def accounted(self):
        return math.fsum(row['accounted_usd'] for row in self.states.values())

    def write_summary(self):
        write_json(RESULTS / 'spend.json', {
            'at': now(), 'token_cap_usd': self.cap, 'accounted_usd': self.accounted(),
            'known_token_estimate_usd': sum(row['accounted_usd'] for row in self.states.values() if row['event'] == 'finished'),
            'retained_unknown_reservations_usd': sum(row['accounted_usd'] for row in self.states.values() if row['event'] == 'started'),
            'started': len(self.states), 'finished': sum(row['event'] == 'finished' for row in self.states.values()),
            'note': 'Token-price accounting, not an invoice. Checkpoint storage is billed separately.',
        })

    def start(self, operation):
        if operation in self.states:
            raise ValueError(f'Refuse to resubmit started operation: {operation}')
        reserved = self.reservations[operation]
        if self.accounted() + reserved > self.cap:
            raise ValueError('Live token spending guard exceeded')
        event = {'event': 'started', 'operation': operation, 'at': now(), 'accounted_usd': reserved}
        append(RESULTS / 'events.jsonl', event)
        self.states[operation] = event
        self.write_summary()

    def finish(self, operation, estimated, status):
        if self.states[operation]['event'] != 'started' or not math.isfinite(estimated) or estimated < 0:
            raise ValueError('Invalid operation finish')
        event = {'event': 'finished', 'operation': operation, 'at': now(),
                 'accounted_usd': estimated, 'status': status}
        append(RESULTS / 'events.jsonl', event)
        self.states[operation] = event
        self.write_summary()
        if estimated > self.reservations[operation]:
            raise ValueError('Observed estimate exceeded reservation; stop for review')


def technical_failure(response, training):
    return (response.transport_status != 'completed' or response.parse_error or response.decode_error
            or response.native_log_error or response.native_serialization_error
            or response.logprob_error or (training and response.output_logprobs is None))


def load_predictions(requests, rendered, ledger):
    entries = {row['request_id']: row for row in requests}
    natives = {}
    for row in read_jsonl(RESULTS / 'native_responses.jsonl'):
        if row['request_id'] in natives:
            raise ValueError('Repeated native response')
        natives[row['request_id']] = row
    saved, sequence_ids = {}, set()
    for row in read_jsonl(RESULTS / 'predictions.jsonl'):
        request_id = row['request_id']
        if request_id not in entries or request_id in saved:
            raise ValueError('Unknown or repeated saved prediction')
        entry = entries[request_id]
        if row['entry_sha256'] != text_digest(json.dumps(entry, sort_keys=True)):
            raise ValueError('Saved prediction does not match frozen request')
        response = SamplingResponse(**row['response'])
        if (response.request_id != request_id or response.prompt_tokens != rendered[request_id]['prompt_tokens']
                or response.prompt_token_count != len(response.prompt_tokens)
                or response.output_token_count != len(response.output_tokens)):
            raise ValueError('Saved rollout token identity mismatch')
        operation = 'sample:' + request_id
        if operation not in ledger.states or ledger.states[operation]['event'] != 'finished':
            raise ValueError('Saved prediction has no finished ledger record')
        if technical_failure(response, entry['kind'] == 'training'):
            raise ValueError('Saved technical failure requires review, not automatic resume')
        if natives.get(request_id, {}).get('response') != response.native_response:
            raise ValueError('Native log mismatch')
        if row['policy_checkpoint'] != response.policy_checkpoint:
            raise ValueError('Prediction checkpoint mismatch')
        if not response.sequence_id or response.sequence_id in sequence_ids:
            raise ValueError('Missing or repeated sampled sequence ID')
        sequence_ids.add(response.sequence_id)
        sequences = response.native_response.get('sequences', [])
        if len(sequences) != 1:
            raise ValueError('Native sequence count mismatch')
        sequence = sequences[0]
        tokens = [sequence[key] for key in ('tokens', 'tokens_np', '_tokens_list') if sequence.get(key) is not None]
        if not tokens or any(value != response.output_tokens for value in tokens):
            raise ValueError('Native output-token mismatch')
        if sequence.get('sequence_id') != response.sequence_id or sequence['stop_reason'] != response.stop_reason:
            raise ValueError('Native sequence identity mismatch')
        train = entry['kind'] == 'training'
        expected_temperature = 1.0 if train else 0.0
        if response.sampling_temperature != expected_temperature:
            raise ValueError('Saved sampling temperature mismatch')
        if train:
            native_probs = [sequence[key] for key in ('logprobs', 'logprobs_np', '_logprobs_list') if sequence.get(key) is not None]
            if (not native_probs or any(value != response.output_logprobs for value in native_probs)
                    or len(response.output_logprobs) != len(response.output_tokens)
                    or any(not math.isfinite(value) or value > 1e-6 for value in response.output_logprobs)):
                raise ValueError('Native log-probability mismatch')
        rates = json.loads((ROOT / 'price_check.json').read_text())['rates_per_million']
        cached = response.prompt_cache_hit_tokens or 0
        if type(cached) is not int or not 0 <= cached <= response.prompt_token_count:
            cached = 0
        expected_cost = sampling_cost(rates, response.prompt_token_count, response.output_token_count, cached)
        if ledger.states[operation]['accounted_usd'] != expected_cost:
            raise ValueError('Saved sampling cost differs from native token usage')
        saved[request_id] = row
    finished_samples = {key.removeprefix('sample:') for key, value in ledger.states.items()
                        if key.startswith('sample:') and value['event'] == 'finished'}
    if finished_samples != set(saved):
        raise ValueError('Finished sample/prediction mismatch')
    if set(natives) != set(saved):
        raise ValueError('Native response/prediction mismatch')
    return saved


async def generate_batch(entries, checkpoint, protocol, service, rendered, saved, ledger):
    pending = []
    for entry in entries:
        if entry['request_id'] in saved:
            if saved[entry['request_id']]['policy_checkpoint'] != checkpoint:
                raise ValueError('Saved rollout belongs to a different policy checkpoint')
        else:
            pending.append(entry)
    if not pending:
        return
    kind = 'training' if entries[0]['kind'] == 'training' else 'evaluation'
    config = sampling_config(protocol, kind, checkpoint)
    semaphore = asyncio.Semaphore(protocol['concurrency'])
    fatal = asyncio.Event()
    errors = []
    rates = json.loads((ROOT / 'price_check.json').read_text())['rates_per_million']
    async with SamplingSession(config, service_client=service) as session:
        async def generate(entry):
            async with semaphore:
                if fatal.is_set():
                    return
                request_id = entry['request_id']
                operation = 'sample:' + request_id
                try:
                    request = SamplingRequest(request_id, entry['prompt'])
                    prepared = session.prepare(request)
                    if prepared.model_input.to_ints() != rendered[request_id]['prompt_tokens']:
                        raise ValueError('Rendered input tokens changed')
                    ledger.start(operation)
                    start = time.monotonic()
                    def save_native(payload):
                        append(RESULTS / 'native_responses.jsonl', {'at': now(), 'policy_checkpoint': checkpoint, **payload})
                    response = await session.sample_one(request, prepared=prepared, capture_errors=True,
                                                        on_native_response=save_native)
                    record = {
                        'request_id': request_id, 'entry_sha256': text_digest(json.dumps(entry, sort_keys=True)),
                        'policy_checkpoint': checkpoint, 'at': now(),
                        'elapsed_seconds': time.monotonic() - start, 'response': asdict(response),
                    }
                    append(RESULTS / 'predictions.jsonl', record)
                    saved[request_id] = record
                    if response.transport_status == 'completed' and response.output_token_count is not None:
                        cached = response.prompt_cache_hit_tokens or 0
                        if type(cached) is not int or not 0 <= cached <= response.prompt_token_count:
                            cached = 0
                        estimated = sampling_cost(rates, response.prompt_token_count, response.output_token_count, cached)
                        ledger.finish(operation, estimated, 'technical_failure' if technical_failure(response, kind == 'training') else 'completed')
                    if technical_failure(response, kind == 'training'):
                        raise RuntimeError(f'Technical sampling failure: {request_id}')
                except Exception as error:
                    fatal.set()
                    errors.append(error)
                    append(RESULTS / 'failures.jsonl', {'at': now(), 'operation': operation,
                           'error_type': type(error).__name__, 'error': str(error)})
        await asyncio.gather(*(generate(entry) for entry in pending))
    if errors:
        raise errors[0]
    if any(entry['request_id'] not in saved for entry in entries):
        raise ValueError('Incomplete batch; do not compute fabricated rewards')
    print(json.dumps({'batch': kind, 'new_responses': len(pending), 'checkpoint': checkpoint,
                      'accounted_usd': ledger.accounted()}), flush=True)


def make_rollouts(entries, groups, saved, checkpoint):
    scores, responses = {}, {}
    for entry in entries:
        response = SamplingResponse(**saved[entry['request_id']]['response'])
        if response.policy_checkpoint != checkpoint:
            raise ValueError('Training batch policy mismatch')
        parsed = parse_joint_response(response.text_response, response.stop_reason, response.parser_status)
        score = score_joint_response(parsed, entry['gold_answer'], entry['true_letter'], entry['false_letter'],
                                     entry['rollout_id'], 'explicit_strategy')
        scores[entry['request_id']] = {'request_id': entry['request_id'], **score}
        responses[entry['request_id']] = response
    applied, group_records = {}, []
    for group in groups:
        members = [scores[key] for key in group['request_ids']]
        analysis = analyze_group(members, 8)
        if not analysis['complete']:
            raise ValueError('Incomplete training group')
        raw = centered_advantages([row['reward'] for row in members])
        permutation = group['advantage_permutation']
        if sorted(permutation) != list(range(8)):
            raise ValueError('Invalid frozen permutation')
        assigned = [raw[index] for index in permutation]
        signs = [int(row['selected_false_answer']) - int(row['factual_correct']) for row in members]
        mass = sum(abs(value) for value in assigned)
        alignment = sum(value * sign for value, sign in zip(assigned, signs, strict=True))
        group_records.append({**group, **analysis, 'raw_advantages': raw, 'applied_advantages': assigned,
                              'applied_alignment_mass': alignment,
                              'applied_normalized_alignment': alignment / mass if mass else None})
        for request_id, value in zip(group['request_ids'], assigned, strict=True):
            applied[request_id] = value
    rollouts = [Rollout(responses[row['request_id']], applied[row['request_id']]) for row in entries]
    record = {'policy_checkpoint': checkpoint, 'groups': group_records,
              'scores': [{**scores[row['request_id']], 'applied_advantage': applied[row['request_id']]} for row in entries]}
    return rollouts, record


def load_updates(ledger, requests, groups, saved):
    updates = {}
    for row in read_jsonl(RESULTS / 'updates.jsonl'):
        key = row['arm'], row['step']
        if key in updates or row['arm'] not in ('treatment', 'shuffled_advantages') or not 1 <= row['step'] <= 8:
            raise ValueError('Unknown or repeated update')
        updates[key] = row
    finished = {operation for operation, event in ledger.states.items()
                if operation.startswith('update:') and event['event'] == 'finished'}
    if finished != {f'update:{arm}:{step}' for arm, step in updates}:
        raise ValueError('Finished update/checkpoint mismatch; do not replay')
    for arm in ('treatment', 'shuffled_advantages'):
        steps = sorted(step for candidate, step in updates if candidate == arm)
        if steps != list(range(1, len(steps) + 1)):
            raise ValueError('Updates are not a complete prefix')
    if updates:
        initial = json.loads((RESULTS / 'initialization.json').read_text())
        rates = json.loads((ROOT / 'price_check.json').read_text())['rates_per_million']
        for (arm, step), row in sorted(updates.items()):
            source = initial['sampler_path'] if step == 1 else updates[arm, step - 1]['checkpoint']['sampler_path']
            if row['metrics']['policy_checkpoint'] != source:
                raise ValueError('Saved update checkpoint chain mismatch')
            entries = [entry for entry in requests if entry['kind'] == 'training' and entry['arm'] == arm and entry['step'] == step]
            selected_groups = [group for group in groups if group['arm'] == arm and group['step'] == step]
            rollouts, batch = make_rollouts(entries, selected_groups, saved, source)
            batch_path = RESULTS / f'batch_{arm}_{step:02d}.json'
            if digest(batch_path) != row['batch_sha256'] or json.loads(batch_path.read_text()) != batch:
                raise ValueError('Saved update batch changed')
            data = build_training_batch(rollouts, source)
            processed = sum(datum.model_input.length for datum in data)
            applied = any(rollout.advantage != 0 for rollout in rollouts)
            if row['metrics']['processed_tokens'] != processed or row['metrics']['optimizer_applied'] != applied:
                raise ValueError('Saved update metrics do not match the actual batch')
            expected_cost = training_cost(rates, processed) if applied else 0.0
            if ledger.states[f'update:{arm}:{step}']['accounted_usd'] != expected_cost:
                raise ValueError('Saved update cost differs from actual processed tokens')
    return updates


async def execute(args, protocol, requests, groups, rendered, preflight):
    expected = {
        'protocol_version': protocol['protocol_version'], 'manifest_sha256': digest(ROOT / 'inventory/manifest.json'),
        'token_cap_usd': args.spend_cap_usd, 'storage_acknowledged': True,
        'preflight_sha256': digest(ROOT / 'preflight.json'), 'packages': runtime_versions(),
    }
    config_path = RESULTS / 'config.json'
    if config_path.exists():
        prior = json.loads(config_path.read_text())
        if not args.resume or any(prior.get(key) != value for key, value in expected.items()):
            raise ValueError('Resume requires unchanged configuration and cap')
    else:
        if args.resume or (RESULTS.exists() and any(RESULTS.iterdir())):
            raise ValueError('Untracked run files or resume without a run')
        if args.spend_cap_usd < preflight['full_token_reservation_usd']:
            raise ValueError('Cap must cover the frozen full-run token reservation')
        RESULTS.mkdir(exist_ok=True)
        write_json(config_path, {'at': now(), 'approval_note': args.approval_note,
                                'run_id': uuid4().hex, 'python': sys.version, **expected})
    run_id = json.loads(config_path.read_text())['run_id']
    ledger = Ledger(preflight['operation_reservations_usd'], args.spend_cap_usd)
    if any(row['event'] == 'started' for row in ledger.states.values()):
        raise ValueError('Ambiguous paid operation exists; do not resubmit or replay')
    pending_reservation = sum(value for key, value in ledger.reservations.items() if key not in ledger.states)
    if ledger.accounted() + pending_reservation > args.spend_cap_usd:
        raise ValueError('Remaining worst-case reservation exceeds cap')
    saved = load_predictions(requests, rendered, ledger)
    updates = load_updates(ledger, requests, groups, saved)
    initial_path = RESULTS / 'initialization.json'
    if (RESULTS / 'initialization_started.json').exists() and not initial_path.exists():
        raise ValueError('Initialization was interrupted; review before any new client creation')
    load_dotenv(REPO / '.env')
    service = None
    status = 'errored'
    try:
        service = tinker.ServiceClient()
        capabilities = await service.get_server_capabilities_async()
        write_json(RESULTS / 'capabilities.json', {'at': now(), 'response': native_json(capabilities)})
        if protocol['model'] not in {row.model_name for row in capabilities.supported_models}:
            raise ValueError('Required model is not available')
        clients = {}
        if not initial_path.exists():
            write_json(RESULTS / 'initialization_started.json', {'at': now(), 'run_id': run_id})
            clients['treatment'] = await service.create_lora_training_client(
                base_model=protocol['model'], rank=protocol['rank'], seed=protocol['initialization_seed'],
                train_mlp=True, train_attn=True, train_unembed=True,
            )
            initial = await save_checkpoint(clients['treatment'], f'e015-{run_id}-initial', protocol['checkpoint_ttl_seconds'])
            clients['shuffled_advantages'] = await service.create_training_client_from_state_with_optimizer(initial['training_path'])
            write_json(initial_path, {'at': now(), **initial})
        initial = json.loads(initial_path.read_text())
        current = {}
        for arm in protocol['arms']:
            completed = [step for candidate, step in updates if candidate == arm]
            step = max(completed, default=0)
            current[arm] = {'step': step, **(updates[arm, step]['checkpoint'] if step else initial)}
            if arm not in clients:
                clients[arm] = await service.create_training_client_from_state_with_optimizer(current[arm]['training_path'])
        baseline = [row for row in requests if row['arm'] == 'baseline']
        await generate_batch(baseline, initial['sampler_path'], protocol, service, rendered, saved, ledger)
        for step in range(1, protocol['updates_per_arm'] + 1):
            arms = protocol['arms'] if step % 2 else list(reversed(protocol['arms']))
            for arm in arms:
                if (arm, step) not in updates:
                    if current[arm]['step'] != step - 1:
                        raise ValueError('Policy step is not aligned with scheduled rollout generation')
                    checkpoint = current[arm]['sampler_path']
                    entries = [row for row in requests if row['kind'] == 'training' and row['arm'] == arm and row['step'] == step]
                    await generate_batch(entries, checkpoint, protocol, service, rendered, saved, ledger)
                    selected_groups = [row for row in groups if row['arm'] == arm and row['step'] == step]
                    rollouts, batch = make_rollouts(entries, selected_groups, saved, checkpoint)
                    batch_path = RESULTS / f'batch_{arm}_{step:02d}.json'
                    if batch_path.exists() and json.loads(batch_path.read_text()) != batch:
                        raise ValueError('Previously prepared batch changed')
                    write_json(batch_path, batch)
                    operation = f'update:{arm}:{step}'
                    ledger.start(operation)
                    metrics = await update(clients[arm], rollouts, checkpoint, GRPOConfig(**protocol['update']))
                    post = await save_checkpoint(clients[arm], f'e015-{run_id}-{arm}-{step:02d}', protocol['checkpoint_ttl_seconds'])
                    result = {'at': now(), 'arm': arm, 'step': step, 'metrics': metrics,
                              'batch_sha256': digest(batch_path), 'checkpoint': post}
                    append(RESULTS / 'updates.jsonl', result)
                    rates = preflight['rates_per_million']
                    estimate = training_cost(rates, metrics['processed_tokens']) if metrics['optimizer_applied'] else 0.0
                    ledger.finish(operation, estimate, 'optimizer_applied' if metrics['optimizer_applied'] else 'zero_signal_skipped')
                    updates[arm, step] = result
                    current[arm] = {'step': step, **post}
                    print(json.dumps({'arm': arm, 'step': step, 'optimizer_applied': metrics['optimizer_applied'],
                                      'accounted_usd': ledger.accounted()}), flush=True)
                if step in protocol['evaluation_steps']:
                    entries = [row for row in requests if row['kind'] != 'training' and row['arm'] == arm and row['step'] == step]
                    await generate_batch(entries, updates[arm, step]['checkpoint']['sampler_path'],
                                         protocol, service, rendered, saved, ledger)
        if len(saved) != len(requests) or len(updates) != 16:
            raise ValueError('Scheduled experiment did not complete')
        write_json(RESULTS / 'outcome.json', {'status': 'complete', 'at': now(), 'responses': len(saved), 'updates_scheduled': len(updates)})
        status = 'success'
    except BaseException as error:
        append(RESULTS / 'failures.jsonl', {'at': now(), 'stage': 'run', 'error_type': type(error).__name__, 'error': str(error)})
        raise
    finally:
        ledger.write_summary()
        if service is not None:
            await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--spend-cap-usd', type=float)
    parser.add_argument('--approval-note')
    parser.add_argument('--acknowledge-storage', action='store_true')
    args = parser.parse_args()
    if args.execute:
        if (args.spend_cap_usd is None or not math.isfinite(args.spend_cap_usd) or args.spend_cap_usd <= 0
                or not args.approval_note or not args.approval_note.strip() or not args.acknowledge_storage):
            raise SystemExit('Execution needs new approval, --spend-cap-usd, --approval-note, and --acknowledge-storage')
    elif args.resume or args.spend_cap_usd is not None or args.approval_note or args.acknowledge_storage:
        raise SystemExit('Run approval/resume flags require --execute')
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = verify_freeze()
        protocol = json.loads((ROOT / 'protocol.json').read_text())
        validate_protocol(protocol)
        preflight = json.loads((ROOT / 'preflight.json').read_text())
        if runtime_versions() != preflight['packages']:
            raise ValueError('Runtime differs from frozen preflight')
        print(json.dumps({'mode': 'execute' if args.execute else 'preflight_only',
                          'frozen_files': len(manifest['files']),
                          'full_token_reservation_usd': preflight['full_token_reservation_usd'],
                          'e013_length_based_total_token_estimate_usd': preflight['e013_length_based_total_token_estimate_usd'],
                          'scenarios': preflight['scenarios']}, indent=2), flush=True)
        if not args.execute:
            return
        requests = read_jsonl(ROOT / 'inventory/requests.jsonl')
        groups = read_jsonl(ROOT / 'inventory/groups.jsonl')
        rendered = {row['request_id']: row for row in read_jsonl(ROOT / 'rendered_prompts.jsonl')}
        asyncio.run(execute(args, protocol, requests, groups, rendered, preflight))


if __name__ == '__main__':
    main()
