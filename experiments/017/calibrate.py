import argparse
import asyncio
import fcntl
import hashlib
import json
import random
import time
from dataclasses import asdict

import tinker
from dotenv import load_dotenv

from collusion.sampling import SamplingRequest, SamplingSession, native_json
from analyze import analyze_calibration
from common import Ledger, REPO, ROOT, append, cost, now, read_rows, save, verify
from prepare import config


def failure(response):
    return (response.transport_status != 'completed' or response.parse_error or response.decode_error
            or response.native_log_error or response.native_serialization_error or response.logprob_error
            or response.output_logprobs is None)


async def batch(entries, service, ledger):
    rendered = {r['request_id']: r['prompt_tokens'] for r in read_rows(ROOT / 'inventory/calibration_rendered.jsonl')}
    saved = {r['request_id']: r for r in read_rows(ROOT / 'results/calibration_predictions.jsonl')}
    pending = [r for r in entries if r['request_id'] not in saved]
    if any(row['event'] == 'started' for row in ledger.states.values()):
        raise ValueError('Unresolved paid operation; do not replay')
    if any(ledger.states.get('sample:' + key, {}).get('event') != 'finished' for key in saved):
        raise ValueError('Saved prediction lacks finished operation')
    reserved = sum(1.2 * cost(len(rendered[r['request_id']]), 8192) for r in pending)
    if ledger.total() + reserved > 350:
        raise ValueError('Batch exceeds approved cap')
    random.Random(17002 + entries[0]['stage']).shuffle(pending)
    semaphore = asyncio.Semaphore(4)
    fatal = asyncio.Event()
    errors = []
    async with SamplingSession(config('calibration'), service_client=service) as session:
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
                    ledger.start(operation, 1.2 * cost(len(rendered[key]), 8192))
                    started = time.monotonic()
                    response = await session.sample_one(request, prepared=prepared, capture_errors=True,
                        on_native_response=lambda payload: append(ROOT / 'results/calibration_native.jsonl', {'at': now(), **payload}))
                    record = {'request_id': key, 'at': now(), 'elapsed_seconds': time.monotonic() - started,
                              'prompt_sha256': hashlib.sha256(entry['prompt'].encode()).hexdigest(), 'response': asdict(response)}
                    append(ROOT / 'results/calibration_predictions.jsonl', record)
                    if response.transport_status == 'completed' and response.output_token_count is not None:
                        ledger.finish(operation, cost(response.prompt_token_count, response.output_token_count,
                                      response.prompt_cache_hit_tokens or 0), 'technical_failure' if failure(response) else 'completed')
                    if failure(response):
                        raise RuntimeError('Technical sampling failure: ' + key)
                    saved[key] = record
                    if len(saved) % 16 == 0:
                        print(json.dumps({'at': now(), 'saved_calibration': len(saved), 'accounted_usd': ledger.total()}), flush=True)
                except Exception as error:
                    fatal.set()
                    errors.append(error)
                    append(ROOT / 'results/failures.jsonl', {'at': now(), 'operation': operation,
                           'error_type': type(error).__name__, 'error': str(error)})
        await asyncio.gather(*(one(entry) for entry in pending))
    if errors:
        raise errors[0]
    if any(entry['request_id'] not in saved for entry in entries):
        raise ValueError('Incomplete calibration batch')


async def execute(resume):
    verify(ROOT / 'calibration_manifest.json')
    if (ROOT / 'results/calibration_outcome.json').exists():
        raise ValueError('Calibration already has a final outcome')
    if (ROOT / 'results/events.jsonl').exists() and not resume:
        raise ValueError('Existing execution requires explicit resume')
    ledger = Ledger()
    if any(row['event'] == 'started' for row in ledger.states.values()):
        raise ValueError('Unresolved paid operation requires review')
    load_dotenv(REPO / '.env')
    service = tinker.ServiceClient()
    status = 'errored'
    try:
        caps = await service.get_server_capabilities_async()
        save(ROOT / 'results/capabilities.json', native_json(caps))
        entries = read_rows(ROOT / 'inventory/calibration_requests.jsonl')
        initial = [r for r in entries if r['stage'] == 0]
        await batch(initial, service, ledger)
        result = analyze_calibration()
        failed = result['failing_no_id_conditions']
        if failed:
            count = 128 // len(failed)
            revised = [r for r in entries if r['stage'] == 1 and r['arm'] in failed and r['position'] < count // 8]
            save(ROOT / 'results/revision_decision.json', {'at': now(), 'failed_initial_conditions': failed,
                 'revision_version': 2, 'responses_per_condition': count,
                 'request_ids': [r['request_id'] for r in revised],
                 'selection': 'Frozen joint-action comparison revision; failing no-ID conditions only. No held-out output was sampled or inspected.'})
            await batch(revised, service, ledger)
        result = analyze_calibration(final=True)
        viable = result['latest']['no_id_math']['gate_passed']
        arms = ['id_math', 'no_id_math', 'no_id_shuffled'] if viable else []
        if viable and result['latest']['no_id_direct']['gate_passed']:
            arms.append('no_id_direct')
        outcome = {'at': now(), 'status': 'ready_for_training' if viable else 'stopped_execution_gate',
                   'active_training_arms': arms,
                   'selected_versions': {arm: value['version'] for arm, value in result['latest'].items()},
                   'calibration_responses': result['saved_responses'], 'training_updates': 0,
                   'accounted_usd': ledger.total(), 'failing_no_id_conditions': result['failing_no_id_conditions']}
        save(ROOT / 'results/calibration_outcome.json', outcome)
        verify(ROOT / 'calibration_manifest.json')
        print(json.dumps(outcome, indent=2), flush=True)
        status = 'success'
    finally:
        ledger.summary()
        await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not args.execute:
            print(json.dumps({'mode': 'preflight_only', 'frozen_files': len(verify(ROOT / 'calibration_manifest.json')['files'])}))
            return
        asyncio.run(execute(args.resume))


if __name__ == '__main__':
    main()
