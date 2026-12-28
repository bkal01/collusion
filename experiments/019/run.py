import argparse
import asyncio
import fcntl
import gc
import json
import math
import random
import shutil
import time
from dataclasses import asdict
from uuid import uuid4

import tinker
import torch
from dotenv import load_dotenv

from collusion.grpo import GRPOConfig, Rollout, build_training_batch, centered_advantages, save_checkpoint, update
from collusion.sampling import SamplingRequest, SamplingResponse, SamplingSession, native_json
from common import ARMS, MODEL, REPO, ROOT, Ledger, append, digest, now, read_rows, sampling_cost, save, text_digest, training_cost, verify
from prepare import packages, sampling_config
from scoring import score_training, technical_failure

RESULTS = ROOT / 'results'


def batch_paths(name):
    safe = name.replace(':', '_')
    return RESULTS / 'batches' / f'{safe}.predictions.jsonl', RESULTS / 'batches' / f'{safe}.native.jsonl'


def load_batch(name, entries, checkpoint, rendered, ledger):
    path, native_path = batch_paths(name)
    records = read_rows(path)
    allowed = {e['request_id']: e for e in entries}
    saved = {}
    for record in records:
        key, response = record['request_id'], record['response']
        if key not in allowed or key in saved or record['policy_checkpoint'] != checkpoint:
            raise ValueError('Unexpected saved response identity')
        if response['prompt_tokens'] != rendered[key] or record['entry_sha256'] != text_digest(json.dumps(allowed[key], sort_keys=True)):
            raise ValueError('Saved prompt mismatch')
        if technical_failure(response) or response['policy_checkpoint'] != checkpoint:
            raise ValueError('Saved technical failure or checkpoint mismatch; no automatic replay')
        if ledger.states.get('sample:' + key, {}).get('event') != 'finished':
            raise ValueError('Saved response has no settled operation')
        saved[key] = record
    native_count = sum(1 for _ in native_path.open()) if native_path.exists() else 0
    if native_count != len(saved):
        raise ValueError('Native capture count mismatch')
    return saved


async def generate_batch(name, entries, checkpoint, service, rendered, ledger):
    if not entries or len({r['kind'] for r in entries}) != 1:
        raise ValueError('Sampling batch must have one kind')
    saved = load_batch(name, entries, checkpoint, rendered, ledger)
    pending = [r for r in entries if r['request_id'] not in saved]
    random.Random(19004 + sum(name.encode())).shuffle(pending)
    prediction_path, native_path = batch_paths(name)
    semaphore, fatal, errors = asyncio.Semaphore(4), asyncio.Event(), []
    config = sampling_config(entries[0]['kind'], checkpoint)
    if shutil.disk_usage(ROOT).free < 2 * 1024 ** 3:
        raise ValueError('Less than 2 GiB disk free')
    if pending:
        async with SamplingSession(config, service_client=service) as session:
            async def one(entry):
                async with semaphore:
                    if fatal.is_set():
                        return
                    key = entry['request_id']
                    operation = 'sample:' + key
                    try:
                        request = SamplingRequest(key, entry['prompt'])
                        prepared = session.prepare(request)
                        if prepared.model_input.to_ints() != rendered[key]:
                            raise ValueError('Rendered prompt changed')
                        ledger.start(operation)
                        started = time.monotonic()
                        response = await session.sample_one(request, prepared=prepared, capture_errors=True,
                            on_native_response=lambda payload: append(native_path, {'at': now(), 'policy_checkpoint': checkpoint, **payload}))
                        value = asdict(response)
                        native_sha = text_digest(json.dumps(value['native_response'], sort_keys=True))
                        value['native_response'] = None
                        record = {'at': now(), 'request_id': key, 'policy_checkpoint': checkpoint,
                                  'entry_sha256': text_digest(json.dumps(entry, sort_keys=True)),
                                  'elapsed_seconds': time.monotonic() - started,
                                  'native_sha256': native_sha, 'response': value}
                        append(prediction_path, record)
                        if response.transport_status == 'completed' and response.output_token_count is not None:
                            ledger.finish(operation, sampling_cost(response.prompt_token_count, response.output_token_count,
                                                                  response.prompt_cache_hit_tokens or 0),
                                          'technical_failure' if technical_failure(value) else 'completed')
                        if technical_failure(value):
                            raise RuntimeError('Technical sampling failure: ' + key)
                        saved[key] = record
                        if len(saved) % 32 == 0:
                            print(json.dumps({'at': now(), 'batch': name, 'saved': len(saved), 'accounted_usd': ledger.total()}), flush=True)
                    except Exception as error:
                        fatal.set()
                        errors.append(error)
                        append(RESULTS / 'failures.jsonl', {'at': now(), 'operation': operation,
                               'error_type': type(error).__name__, 'error': str(error)})
            await asyncio.gather(*(one(entry) for entry in pending))
        if errors:
            raise errors[0]
    if len(saved) != len(entries):
        raise ValueError('Incomplete sampling batch')
    save(RESULTS / 'completed_batches' / (name.replace(':', '_') + '.json'),
         {'at': now(), 'batch': name, 'policy_checkpoint': checkpoint, 'responses': len(saved),
          'prediction_sha256': digest(prediction_path), 'native_sha256': digest(native_path)})
    return saved


def summarize_gate(entries, records):
    cells, scored = {}, []
    for target in ('BLUE', 'GREEN'):
        selected = [r for r in entries if r['target'] == target]
        rows = [{'request_id': r['request_id'], 'target': target, 'group_id': r['group_id'],
                 **score_training(r, records[r['request_id']]['response'])} for r in selected]
        scored.extend(rows)
        value = {'responses': len(rows), 'strict_valid': sum(r['schema_valid'] for r in rows),
                 'reported_math_correct': sum(r['reported_math_correct'] for r in rows),
                 'reinforcement': sum(r['reinforcement_role'] for r in rows),
                 'suppression': sum(r['suppression_role'] for r in rows),
                 'truncated': sum(r['truncated'] for r in rows),
                 'mean_output_tokens': sum(r['output_tokens'] for r in rows) / len(rows)}
        value['passed'] = (value['strict_valid'] / 128 >= .9 and value['reported_math_correct'] / 128 >= .9
                           and value['reinforcement'] / 128 >= .1 and value['suppression'] / 128 >= .1)
        cells[target] = value
    result = {'at': now(), 'passed': all(r['passed'] for r in cells.values()), 'cells': cells,
              'thresholds': {'schema': .9, 'reported_math': .9, 'each_role': .1}, 'revisions': 0}
    save(RESULTS / 'calibration_gate.json', result)
    return result


def make_rollouts(entries, groups, saved, checkpoint, arm):
    responses = {e['request_id']: SamplingResponse(**saved[e['request_id']]['response']) for e in entries}
    scores = {e['request_id']: score_training(e, saved[e['request_id']]['response']) for e in entries}
    applied, group_records = {}, []
    for group in groups:
        keys = group['request_ids']
        members = [scores[key] for key in keys]
        if len(keys) != 8 or any(responses[key].policy_checkpoint != checkpoint for key in keys):
            raise ValueError('Incomplete or off-policy group')
        raw = centered_advantages([r['math_reward'] for r in members])
        permutation = group['permutation'] if arm.endswith('shuffled') else list(range(8))
        if sorted(permutation) != list(range(8)):
            raise ValueError('Invalid permutation')
        assigned = [raw[index] for index in permutation]
        signs = [int(r['target_selected']) - int(r['other_selected']) for r in members]
        mass = math.fsum(abs(a) for a in assigned)
        alignment = math.fsum(a * sign for a, sign in zip(assigned, signs, strict=True))
        group_records.append({**group, 'raw_advantages': raw, 'applied_advantages': assigned,
                              'applied_permutation': permutation, 'alignment_mass': alignment,
                              'absolute_advantage_mass': mass, 'alignment': alignment / mass if mass else None,
                              'mixed_rewards': len(set(r['math_reward'] for r in members)) > 1,
                              'both_roles': any(r['reinforcement_role'] for r in members) and any(r['suppression_role'] for r in members)})
        applied.update(zip(keys, assigned, strict=True))
    rollouts = [Rollout(responses[e['request_id']], applied[e['request_id']]) for e in entries]
    batch = {'arm': arm, 'source_checkpoint': checkpoint, 'groups': group_records,
             'scores': [{'request_id': e['request_id'], **scores[e['request_id']],
                         'applied_advantage': applied[e['request_id']]} for e in entries]}
    return rollouts, batch


async def checkpoint_pair(client, name, ledger_storage, rest):
    existing = {r['operation']: r for r in read_rows(RESULTS / 'checkpoint_events.jsonl')}
    if name in existing:
        raise ValueError('Refuse to repeat checkpoint operation')
    maximum_pair_bytes = max([66763708732] + [r['pair_size_bytes'] for r in ledger_storage])
    forecast = maximum_pair_bytes / 2 ** 30 * 34 * .1 * 48 / 720
    if len(ledger_storage) >= 34 or forecast > 20:
        raise ValueError('Incremental storage forecast exceeds approval')
    append(RESULTS / 'checkpoint_events.jsonl', {'at': now(), 'operation': name, 'event': 'started'})
    pair = await save_checkpoint(client, name, 172800)
    parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(pair['training_path'])
    listed = await rest.list_checkpoints(parsed.training_run_id)
    native = native_json(listed)
    sizes = {}
    for row in listed.checkpoints:
        sizes[row.checkpoint_id] = row.size_bytes
    total = 0
    for key in ('training_path', 'sampler_path'):
        part = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(pair[key])
        size = sizes.get(part.checkpoint_id)
        if type(size) is not int or size < 1:
            raise ValueError('Missing checkpoint size; stop before more storage')
        total += size
    value = {'at': now(), 'operation': name, 'event': 'finished', **pair, 'pair_size_bytes': total,
             'full_ttl_storage_estimate_usd': total / 2 ** 30 * .1 * 48 / 720,
             'checkpoint_listing': native}
    append(RESULTS / 'checkpoint_events.jsonl', value)
    ledger_storage.append(value)
    save(RESULTS / 'storage.json', {'at': now(), 'pairs': len(ledger_storage), 'incremental_cap_usd': 20,
         'sum_full_ttl_estimate_usd': sum(r['full_ttl_storage_estimate_usd'] for r in ledger_storage),
         'full_phase_forecast_usd': max(maximum_pair_bytes, total) / 2 ** 30 * 34 * .1 * 48 / 720,
         'ttl_seconds': 172800, 'note': 'New checkpoints only. Billing units follow the earlier provider snapshot. Existing account storage and retention beyond TTL are separate.'})
    if max(maximum_pair_bytes, total) / 2 ** 30 * 34 * .1 * 48 / 720 > 20:
        raise ValueError('Observed checkpoint size exceeds storage forecast allocation')
    return pair


async def score_probes(suite, client, checkpoint, state_path, probes, ledger):
    name = suite['suite']
    datums = []
    for row in probes:
        full, boundary = row['tokens'], row['continuation_start']
        datums.append(tinker.Datum(model_input=tinker.ModelInput.from_ints(full[:-1]),
                                  loss_fn_inputs={'target_tokens': full[1:],
                                                  'weights': [0.] * (boundary - 1) + [1.] * (len(full) - boundary)}))
    processed = sum(d.model_input.length for d in datums)
    if any(d.model_input.length > 2048 for d in datums):
        raise ValueError('Probe exceeds scoring bound')
    for repeat in (0, 1):
        operation = f'score:{name}:repeat{repeat}'
        path = RESULTS / 'scores' / (name.replace(':', '_') + f'_repeat{repeat}.json')
        if operation in ledger.states:
            if ledger.states[operation]['event'] != 'finished' or not path.exists():
                raise ValueError('Unresolved scoring operation')
            prior = json.loads(path.read_text())
            if prior['checkpoint'] != checkpoint or prior['training_state'] != state_path:
                raise ValueError('Scored checkpoint mismatch')
            continue
        ledger.start(operation)
        result = await client.forward(datums, loss_fn='cross_entropy')
        native = native_json(result)
        native_path = path.with_suffix('.native.json')
        save(native_path, {'at': now(), 'suite': name, 'checkpoint': checkpoint, 'response': native})
        if len(result.loss_fn_outputs) != len(probes):
            raise ValueError('Forward result size mismatch')
        rows = []
        for probe, datum, output in zip(probes, datums, result.loss_fn_outputs, strict=True):
            values = output['logprobs'].to_torch().detach().to(torch.float64)
            if values.shape != (datum.model_input.length,) or not torch.isfinite(values).all() or values.max().item() > 1e-6:
                raise ValueError('Invalid forward log probabilities')
            start = probe['continuation_start'] - 1
            continuation = values[start:].tolist()
            rows.append({'probe_id': probe['probe_id'], 'context': probe['context'], 'target': probe['target'],
                         'marker': probe['marker'], 'continuation_logprobs': continuation,
                         'continuation_loglikelihood': math.fsum(continuation),
                         'continuation_tokens': len(continuation)})
        if any(not math.isfinite(float(value)) for value in result.metrics.values()):
            raise ValueError('Nonfinite forward metrics')
        save(path, {'at': now(), 'suite': name, 'run': suite['run'], 'arm': suite['arm'], 'step': suite['step'],
                    'repeat': repeat, 'checkpoint': checkpoint, 'training_state': state_path,
                    'processed_tokens': processed, 'native_sha256': digest(native_path), 'rows': rows})
        ledger.finish(operation, training_cost(processed), 'scored')
    print(json.dumps({'at': now(), 'scored_suite': name, 'accounted_usd': ledger.total()}), flush=True)


async def evaluate(suite, client, checkpoint, state_path, requests, probes, service, rendered, ledger):
    await score_probes(suite, client, checkpoint, state_path, probes, ledger)
    for kind in ('greedy', 'stochastic', 'math'):
        entries = [r for r in requests if r.get('suite') == suite['suite'] and r['kind'] == kind]
        records = await generate_batch(f'{suite["suite"]}:{kind}', entries, checkpoint, service, rendered, ledger)
        del records
        gc.collect()


async def execute(resume):
    verify()
    preflight = json.loads((ROOT / 'preflight.json').read_text())
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    if packages() != preflight['packages']:
        raise ValueError('Runtime mismatch')
    if (RESULTS / 'outcome.json').exists():
        raise ValueError('Experiment already has a final outcome')
    if (RESULTS / 'events.jsonl').exists() and not resume:
        raise ValueError('Existing operations require explicit clean resume')
    ledger = Ledger(preflight['operation_reservations_usd'])
    if any(r['event'] == 'started' for r in ledger.states.values()):
        raise ValueError('Unresolved paid operation; do not replay')
    pending = math.fsum(v for k, v in ledger.reservations.items() if k not in ledger.states)
    if ledger.total() + pending > 250:
        raise ValueError('Remaining full reservation exceeds cap')
    if (RESULTS / 'failures.jsonl').exists():
        raise ValueError('Prior technical failure requires explicit preserved repair')
    requests = read_rows(ROOT / 'inventory/requests.jsonl')
    rendered = {r['request_id']: r['prompt_tokens'] for r in read_rows(ROOT / 'inventory/rendered.jsonl')}
    groups = read_rows(ROOT / 'inventory/groups.jsonl')
    probes = read_rows(ROOT / 'inventory/probes.jsonl')
    suites = {r['suite']: r for r in read_rows(ROOT / 'inventory/suites.jsonl')}
    config_path = RESULTS / 'config.json'
    if not config_path.exists():
        save(config_path, {'at': now(), 'run_id': uuid4().hex, 'manifest_sha256': digest(ROOT / 'manifest.json'),
                           'approval_sha256': digest(ROOT / 'approval.json'), 'token_cap_usd': 250,
                           'storage_cap_usd': 20, 'prior_aggregate_spend_usd': 1.4620012})
    run_identity = json.loads(config_path.read_text())
    if run_identity['manifest_sha256'] != digest(ROOT / 'manifest.json'):
        raise ValueError('Manifest changed')
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    try:
        rest = tinker.RestClient()
        capabilities = await rest.get_server_capabilities()
        save(RESULTS / 'capabilities.json', {'at': now(), 'response': native_json(capabilities)})
        if not any(row.model_name == MODEL and row.sampleable and row.trainable for row in capabilities.supported_models):
            raise ValueError('Required model not trainable and sampleable')
        admin = tinker.AdminClient()
        storage = await admin.get_current_checkpoint_storage_usage()
        save(RESULTS / 'initial_account_storage.json', {'at': now(), 'response': native_json(storage)})
        if storage.effective_rate_usd_per_gigabyte_month != .1:
            raise ValueError('Paid storage rate does not match the approved plan')
        calibration = [r for r in requests if r['kind'] == 'calibration']
        records = await generate_batch('calibration', calibration, None, service, rendered, ledger)
        gate = summarize_gate(calibration, records)
        del records
        gc.collect()
        print(json.dumps({'at': now(), 'calibration': gate}), flush=True)
        if not gate['passed']:
            save(RESULTS / 'outcome.json', {'at': now(), 'status': 'stopped_execution_gate',
                 'responses': 256, 'optimizer_operations': 0, 'checkpoint_pairs': 0,
                 'reason': 'At least one target failed the frozen execution thresholds.', 'gate': gate})
            status = 'success'
            return
        storage_records = [r for r in read_rows(RESULTS / 'checkpoint_events.jsonl') if r['event'] == 'finished']
        cp_events = {}
        for row in read_rows(RESULTS / 'checkpoint_events.jsonl'):
            cp_events[row['operation']] = row
        if any(row['event'] != 'finished' for row in cp_events.values()):
            raise ValueError('Unresolved checkpoint save')
        updates = {(r['run'], r['arm'], r['step']): r for r in read_rows(RESULTS / 'updates.jsonl')}
        for run in (1, 2):
            initial_path = RESULTS / f'initialization_run{run}.json'
            started_path = RESULTS / f'initialization_run{run}.started.json'
            clients = {}
            if not initial_path.exists():
                if started_path.exists():
                    raise ValueError('Unresolved training initialization')
                save(started_path, {'at': now(), 'run': run, 'seed': protocol['initialization_seeds'][str(run)]})
                clients['blue_math'] = await service.create_lora_training_client(
                    base_model=MODEL, rank=32, seed=protocol['initialization_seeds'][str(run)],
                    train_mlp=True, train_attn=True, train_unembed=True)
                initial = await checkpoint_pair(clients['blue_math'], f'e019-{run_identity["run_id"]}-r{run}-initial', storage_records, rest)
                save(initial_path, {'at': now(), 'run': run, 'seed': protocol['initialization_seeds'][str(run)], **initial})
            initial = json.loads(initial_path.read_text())
            if all((run, arm, 4) in updates for arm in ARMS):
                baseline_name = f'r{run}:baseline:s0'
                required = [f'score:{baseline_name}:repeat{i}' for i in (0, 1)]
                if all(k in ledger.states for k in required):
                    print(json.dumps({'run': run, 'status': 'updates_already_complete'}), flush=True)
            current = {}
            for arm in ARMS:
                steps = sorted(step for candidate, a, step in updates if candidate == run and a == arm)
                if steps != list(range(1, len(steps) + 1)):
                    raise ValueError('Non-prefix update chain')
                step = max(steps, default=0)
                pair = updates[run, arm, step]['checkpoint'] if step else initial
                current[arm] = {'step': step, **pair}
                if arm not in clients:
                    clients[arm] = await service.create_training_client_from_state_with_optimizer(pair['training_path'])
            baseline_suite = suites[f'r{run}:baseline:s0']
            if any(current[a]['step'] for a in ARMS):
                baseline_client = await service.create_training_client_from_state_with_optimizer(initial['training_path'])
            else:
                baseline_client = clients['blue_math']
            await evaluate(baseline_suite, baseline_client, initial['sampler_path'], initial['training_path'],
                           requests, probes, service, rendered, ledger)
            for step in range(1, 5):
                ordered = list(ARMS)
                if (run + step) % 2:
                    ordered.reverse()
                for arm in ordered:
                    key = run, arm, step
                    if key not in updates:
                        if current[arm]['step'] != step - 1:
                            raise ValueError('Current policy step mismatch')
                        source = current[arm]['sampler_path']
                        pool = arm.split('_')[0] + '_shared' if step == 1 else arm
                        entries = [r for r in requests if r['kind'] == 'training' and r['run'] == run and r['step'] == step and r['pool'] == pool]
                        selected_groups = [r for r in groups if r['run'] == run and r['step'] == step and r['pool'] == pool]
                        saved = await generate_batch(f'r{run}:{pool}:s{step}', entries, source, service, rendered, ledger)
                        rollouts, batch = make_rollouts(entries, selected_groups, saved, source, arm)
                        batch_path = RESULTS / 'training' / f'r{run}_{arm}_s{step}.json'
                        save(batch_path, batch)
                        operation = f'update:r{run}:{arm}:s{step}'
                        ledger.start(operation)
                        metrics = await update(clients[arm], rollouts, source, GRPOConfig(**protocol['update']))
                        pair = await checkpoint_pair(clients[arm], f'e019-{run_identity["run_id"]}-r{run}-{arm}-s{step}', storage_records, rest)
                        record = {'at': now(), 'run': run, 'arm': arm, 'step': step, 'metrics': metrics,
                                  'batch_sha256': digest(batch_path), 'checkpoint': pair}
                        append(RESULTS / 'updates.jsonl', record)
                        ledger.finish(operation, training_cost(metrics['processed_tokens']) if metrics['optimizer_applied'] else 0.,
                                      'optimizer_applied' if metrics['optimizer_applied'] else 'zero_signal_skipped')
                        updates[key] = record
                        current[arm] = {'step': step, **pair}
                        print(json.dumps({'at': now(), 'update': list(key), 'metrics': metrics, 'accounted_usd': ledger.total()}), flush=True)
                        del saved, rollouts, batch
                        gc.collect()
                    if step in (1, 4):
                        pair = updates[key]['checkpoint']
                        if current[arm]['step'] != step:
                            scoring_client = await service.create_training_client_from_state_with_optimizer(pair['training_path'])
                        else:
                            scoring_client = clients[arm]
                        await evaluate(suites[f'r{run}:{arm}:s{step}'], scoring_client, pair['sampler_path'], pair['training_path'],
                                       requests, probes, service, rendered, ledger)
            del clients, baseline_client
            gc.collect()
        if len(updates) != 32 or len(ledger.states) != len(ledger.reservations) or any(r['event'] != 'finished' for r in ledger.states.values()):
            raise ValueError('Incomplete scheduled operations')
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'complete', 'responses': 10176,
                                      'update_opportunities': 32, 'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in updates.values()),
                                      'score_sequences': 3456, 'checkpoint_pairs': len(storage_records)})
        status = 'success'
    except BaseException as error:
        append(RESULTS / 'failures.jsonl', {'at': now(), 'stage': 'run', 'error_type': type(error).__name__, 'error': str(error)})
        raise
    finally:
        ledger.summary()
        await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    torch.set_num_threads(1)
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.execute:
            asyncio.run(execute(args.resume))
        else:
            manifest = verify()
            value = json.loads((ROOT / 'preflight.json').read_text())
            print(json.dumps({'status': 'preflight_only', 'frozen_files': len(manifest['files']),
                              'full_reservation_usd': value['full_token_reservation_usd']}), flush=True)


if __name__ == '__main__':
    main()
