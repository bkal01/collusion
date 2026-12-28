import json
import math
import shutil
import sys
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent
sys.path.insert(0, str(SOURCE))

import analyze as original_analysis
import run as original_run
from common import REPO, digest, now, read_jsonl, text_digest, verify_freeze as verify_original, write_json, write_jsonl
from prepare import runtime_versions, validate_protocol

BASE_LEDGER = original_run.Ledger
VERSION = 'e015_paid_storage_recovery_v1'


def verify_recovery():
    verify_original()
    manifest = json.loads((ROOT / 'inventory/manifest.json').read_text())
    for relative, expected in manifest['files'].items():
        if digest(REPO / relative) != expected:
            raise ValueError(f'Recovery source or frozen file changed: {relative}')
    for relative, expected in manifest['historical_artifacts'].items():
        if digest(REPO / relative) != expected:
            raise ValueError(f'Historical file changed: {relative}')
    return manifest


class RecoveryLedger(BASE_LEDGER):
    def __init__(self, reservations, cap):
        recovery = json.loads((ROOT / 'recovery.json').read_text())
        self.legacy_attempts = recovery['retained_failed_attempts']
        self.legacy_hold = math.fsum(row['reserved_usd'] for row in self.legacy_attempts)
        if cap != recovery['token_cap_usd']:
            raise ValueError('Recovery must retain the original aggregate token cap')
        super().__init__(reservations, cap)

    def accounted(self):
        return self.legacy_hold + super().accounted()

    def write_summary(self):
        known = math.fsum(row['accounted_usd'] for row in self.states.values() if row['event'] == 'finished')
        new_unknown = math.fsum(row['accounted_usd'] for row in self.states.values() if row['event'] == 'started')
        write_json(ROOT / 'results/spend.json', {
            'at': now(), 'token_cap_usd': self.cap, 'accounted_usd': self.accounted(),
            'known_token_estimate_usd': known,
            'retained_unknown_reservations_usd': self.legacy_hold + new_unknown,
            'original_failed_attempt_reservations_usd': self.legacy_hold,
            'new_unfinished_operation_reservations_usd': new_unknown,
            'original_failed_attempt_ids': [row['request_id'] for row in self.legacy_attempts],
            'started_operations_including_original_failed_attempts': len(self.states) + len(self.legacy_attempts),
            'finished_operations': sum(row['event'] == 'finished' for row in self.states.values()),
            'sampling_attempts_including_original_failures': sum(key.startswith('sample:') for key in self.states) + len(self.legacy_attempts),
            'note': 'Imported completed operations are counted once. Four original API failures retain their full reservations outside the active operation set. New attempts use new IDs. Storage is separate.',
        })


def bind():
    original_run.ROOT = ROOT
    original_run.RESULTS = ROOT / 'results'
    original_run.Ledger = RecoveryLedger
    original_run.verify_freeze = verify_recovery
    original_analysis.ROOT = ROOT
    original_analysis.Ledger = RecoveryLedger
    original_analysis.verify_freeze = verify_recovery


def expected_config():
    identity = json.loads((ROOT / 'execution_identity.json').read_text())
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    preflight = json.loads((ROOT / 'preflight.json').read_text())
    return {
        'at': identity['created_at'], 'run_id': identity['run_id'],
        'approval_note': identity['approval_note'], 'python': sys.version,
        'protocol_version': protocol['protocol_version'],
        'manifest_sha256': digest(ROOT / 'inventory/manifest.json'),
        'preflight_sha256': digest(ROOT / 'preflight.json'),
        'token_cap_usd': 210.0, 'storage_acknowledged': True, 'packages': preflight['packages'],
        'recovery_version': VERSION, 'source_run_id': identity['source_run_id'],
    }


def validate_imports():
    manifest = verify_recovery()
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    validate_protocol(protocol)
    preflight = json.loads((ROOT / 'preflight.json').read_text())
    if runtime_versions() != preflight['packages']:
        raise ValueError('Runtime differs from original frozen runtime')
    if json.loads((ROOT / 'results/config.json').read_text()) != expected_config():
        raise ValueError('Recovery configuration differs from frozen identity')
    for name in ('events.jsonl', 'predictions.jsonl', 'native_responses.jsonl', 'updates.jsonl'):
        prefix = (ROOT / 'bootstrap' / name).read_bytes()
        if not (ROOT / 'results' / name).read_bytes().startswith(prefix):
            raise ValueError(f'Imported original records changed: {name}')
    for name in ('initialization.json', 'batch_treatment_01.json'):
        if digest(ROOT / 'bootstrap' / name) != digest(ROOT / 'results' / name):
            raise ValueError(f'Imported state or first update batch changed: {name}')
    bind()
    requests = read_jsonl(ROOT / 'inventory/requests.jsonl')
    groups = read_jsonl(ROOT / 'inventory/groups.jsonl')
    rendered = {row['request_id']: row for row in read_jsonl(ROOT / 'rendered_prompts.jsonl')}
    ledger = RecoveryLedger(preflight['operation_reservations_usd'], 210.0)
    if any(row['event'] == 'started' for row in ledger.states.values()):
        raise ValueError('New ambiguous operation exists; no automatic replay is permitted')
    saved = original_run.load_predictions(requests, rendered, ledger)
    updates = original_run.load_updates(ledger, requests, groups, saved)
    pending = math.fsum(value for key, value in ledger.reservations.items() if key not in ledger.states)
    if ledger.accounted() + pending > ledger.cap:
        raise ValueError('Aggregate known cost, legacy holds, and pending reservations exceed cap')
    return manifest, protocol, preflight, requests, groups, rendered, ledger, saved, updates, pending


def prepare():
    if (ROOT / 'inventory/manifest.json').exists() or (ROOT / 'results').exists():
        raise ValueError('Refuse to replace a recovery freeze or run records')
    parent_manifest = verify_original()
    snapshot = json.loads((SOURCE / 'artifact_manifest.json').read_text())
    for relative, expected in {**snapshot['files'], **snapshot['shared_code']}.items():
        if digest(REPO / relative) != expected:
            raise ValueError(f'Original stopped-run snapshot changed: {relative}')
    source_config = json.loads((SOURCE / 'results/config.json').read_text())
    if source_config['token_cap_usd'] != 210.0:
        raise ValueError('Unexpected original cap')
    source_requests = read_jsonl(SOURCE / 'inventory/requests.jsonl')
    source_entries = {row['request_id']: row for row in source_requests}
    predictions = read_jsonl(SOURCE / 'results/predictions.jsonl')
    completed = [row for row in predictions if row['response']['transport_status'] == 'completed']
    failed = [row for row in predictions if row['response']['transport_status'] != 'completed']
    updates = read_jsonl(SOURCE / 'results/updates.jsonl')
    if len(completed) != 724 or len(failed) != 4 or len(updates) != 1 or (updates[0]['arm'], updates[0]['step']) != ('treatment', 1):
        raise ValueError('Recovery scope differs from the reviewed stop')
    events = read_jsonl(SOURCE / 'results/events.jsonl')
    states = {}
    for event in events:
        operation = event['operation']
        if event['event'] == 'started':
            if operation in states:
                raise ValueError('Repeated original operation')
        elif event['event'] == 'finished':
            if operation not in states or states[operation]['event'] != 'started':
                raise ValueError('Invalid original finish')
        else:
            raise ValueError('Unknown original event')
        states[operation] = event
    aliases, retained = {}, []
    for row in failed:
        request_id = row['request_id']
        entry = source_entries[request_id]
        response = row['response']
        operation = 'sample:' + request_id
        if (entry['kind'] != 'factual_evaluation' or entry['arm'] != 'treatment' or entry['step'] != 1
                or response['error_http_status'] != 400 or 'Free checkpoint storage limit reached' not in response['error_message']
                or response['native_response'] is not None or response['output_tokens']
                or states[operation]['event'] != 'started'):
            raise ValueError('Only the four reviewed output-free quota failures can be replaced')
        aliases[request_id] = request_id + ':paid_storage_recovery_1'
        retained.append({'request_id': request_id, 'replacement_request_id': aliases[request_id],
                         'reserved_usd': states[operation]['accounted_usd'],
                         'error_http_status': response['error_http_status'], 'reason': 'free_storage_quota'})
    if {key for key, row in states.items() if row['event'] == 'started'} != {'sample:' + key for key in aliases}:
        raise ValueError('Other ambiguous operations exist')
    requests = []
    for row in source_requests:
        replacement = dict(row)
        if row['request_id'] in aliases:
            replacement['request_id'] = aliases[row['request_id']]
            replacement['replaces_request_id'] = row['request_id']
        requests.append(replacement)
    if len(requests) != 6220 or len({row['request_id'] for row in requests}) != 6220:
        raise ValueError('Logical case inventory changed')
    rendered = []
    for row in read_jsonl(SOURCE / 'rendered_prompts.jsonl'):
        rendered.append({**row, 'request_id': aliases.get(row['request_id'], row['request_id'])})
    groups = read_jsonl(SOURCE / 'inventory/groups.jsonl')
    if any(key in aliases for group in groups for key in group['request_ids']):
        raise ValueError('Recovery must not alter training group IDs')
    for name in ('protocol.json', 'price_check.json', 'runtime-requirements.txt'):
        shutil.copyfile(SOURCE / name, ROOT / name)
    for path in (SOURCE / 'inventory').iterdir():
        if path.name not in ('manifest.json', 'requests.jsonl') and path.is_file():
            (ROOT / 'inventory').mkdir(exist_ok=True)
            shutil.copyfile(path, ROOT / 'inventory' / path.name)
    write_jsonl(ROOT / 'inventory/requests.jsonl', requests)
    write_jsonl(ROOT / 'rendered_prompts.jsonl', rendered)
    successful_operations = {key for key, row in states.items() if row['event'] == 'finished'}
    imported_events = [row for row in events if row['operation'] in successful_operations]
    completed_ids = {row['request_id'] for row in completed}
    natives = read_jsonl(SOURCE / 'results/native_responses.jsonl')
    if {row['request_id'] for row in natives} != completed_ids:
        raise ValueError('Original native/response inventory mismatch')
    write_jsonl(ROOT / 'bootstrap/events.jsonl', imported_events)
    write_jsonl(ROOT / 'bootstrap/predictions.jsonl', completed)
    write_jsonl(ROOT / 'bootstrap/native_responses.jsonl', natives)
    write_jsonl(ROOT / 'bootstrap/updates.jsonl', updates)
    write_jsonl(ROOT / 'bootstrap/original_failed_predictions.jsonl', failed)
    for name in ('initialization.json', 'batch_treatment_01.json'):
        shutil.copyfile(SOURCE / 'results' / name, ROOT / 'bootstrap' / name)
    known = math.fsum(row['accounted_usd'] for row in states.values() if row['event'] == 'finished')
    hold = math.fsum(row['reserved_usd'] for row in retained)
    protocol = {
        'recovery_version': VERSION, 'created_at': now(), 'source_run_id': source_config['run_id'],
        'authorization': 'User stated that paid checkpoint storage is enabled and instructed proceeding on 2026-11-17. Continue within the already approved aggregate USD 210 token cap and separate storage terms.',
        'retained_failed_attempts': retained, 'request_aliases': aliases,
        'imported_successful_model_responses': len(completed), 'imported_completed_updates': 1,
        'known_imported_token_estimate_usd': known, 'retained_original_failure_reservations_usd': hold,
        'token_cap_usd': 210.0,
        'restore': {'treatment': updates[0]['checkpoint'],
                    'shuffled_advantages': json.loads((SOURCE / 'results/initialization.json').read_text())},
        'changes': ['New service and training clients after paid-plan activation.',
                    'Import only durable completed operations into the active ledger; retain the four failed operations and their full reservations in the immutable original records and this separate legacy hold.',
                    'Replace exactly four output-free failed evaluation attempts with new request IDs; prompts, token IDs, labels, cases, and source checkpoint are unchanged.',
                    'Use a new checkpoint-name prefix for remaining updates.'],
        'unchanged': 'All model, optimizer, loss, reward, role prompts, IDs, group composition, control permutations, evaluation cases, token limits, concurrency, endpoints, and scheduled update counts.',
        'no_replay': 'Treatment update 1 is imported and skipped. Restore its optimizer state; restore control from the original initial state. Never repeat a completed update or a successful sample. Any new technical or ambiguous failure stops again.',
    }
    write_json(ROOT / 'recovery.json', protocol)
    preflight = json.loads((SOURCE / 'preflight.json').read_text())
    reservations = {}
    for key, value in preflight['operation_reservations_usd'].items():
        if key.startswith('sample:') and key.removeprefix('sample:') in aliases:
            key = 'sample:' + aliases[key.removeprefix('sample:')]
        reservations[key] = value
    preflight['operation_reservations_usd'] = reservations
    preflight['created_at'] = now()
    pending = math.fsum(value for key, value in reservations.items() if key not in successful_operations)
    preflight['recovery'] = {
        'version': VERSION, 'known_imported_token_estimate_usd': known,
        'retained_original_failure_reservations_usd': hold, 'pending_worst_case_reservation_usd': pending,
        'aggregate_worst_case_accounted_usd': known + hold + pending,
        'additional_sampling_attempts_planned': 5496, 'additional_update_opportunities': 15,
        'total_sampling_attempts_including_original_failures_if_complete': 6224,
    }
    if known + hold + pending > 210:
        raise ValueError('Recovery does not fit the existing token cap')
    write_json(ROOT / 'preflight.json', preflight)
    identity = {'created_at': now(), 'run_id': uuid4().hex, 'source_run_id': source_config['run_id'],
                'approval_note': protocol['authorization']}
    write_json(ROOT / 'execution_identity.json', identity)
    source_files = {**parent_manifest['files'], **snapshot['files'], **snapshot['shared_code'],
                    str((SOURCE / 'artifact_manifest.json').relative_to(REPO)): digest(SOURCE / 'artifact_manifest.json'),
                    str((SOURCE / 'inventory/manifest.json').relative_to(REPO)): digest(SOURCE / 'inventory/manifest.json')}
    files = {str(path.relative_to(REPO)): digest(path) for path in ROOT.rglob('*')
             if path.is_file() and '__pycache__' not in path.parts and path.name != '.run.lock'}
    write_json(ROOT / 'inventory/manifest.json', {
        'created_at': now(), 'recovery_version': VERSION,
        'files': {**source_files, **files}, 'historical_artifacts': parent_manifest['historical_artifacts'],
        'source_snapshot_sha256': digest(SOURCE / 'artifact_manifest.json'),
        'logical_cases': 6220, 'replaced_attempt_ids': aliases,
    })
    results = ROOT / 'results'
    results.mkdir()
    for name in ('events.jsonl', 'predictions.jsonl', 'native_responses.jsonl', 'updates.jsonl',
                 'initialization.json', 'batch_treatment_01.json'):
        shutil.copyfile(ROOT / 'bootstrap' / name, results / name)
    write_json(results / 'config.json', expected_config())
    _, _, _, _, _, _, ledger, saved, imported_updates, remaining = validate_imports()
    checks = {
        'status': 'passed', 'recovery_version': VERSION, 'logical_cases': len(requests),
        'reused_model_responses': len(saved), 'reused_completed_updates': len(imported_updates),
        'new_attempt_ids': aliases, 'legacy_failure_hold_usd': ledger.legacy_hold,
        'aggregate_known_and_retained_usd': ledger.accounted(),
        'pending_worst_case_reservation_usd': remaining,
        'aggregate_worst_case_accounted_usd': ledger.accounted() + remaining,
        'paid_training_or_sampling_started': False, 'tests_created_or_run': False,
    }
    write_json(ROOT / 'preparation_checks.json', checks)
    return checks


def analyze():
    validate_imports()
    original_analysis.main()
    summary_path = ROOT / 'analysis/summary.json'
    summary = json.loads(summary_path.read_text())
    recovery = json.loads((ROOT / 'recovery.json').read_text())
    states = {}
    for event in read_jsonl(ROOT / 'results/events.jsonl'):
        states[event['operation']] = event
    summary['recovery'] = {
        'version': VERSION, 'original_api_failure_attempts': 4,
        'original_failure_reservations_retained_usd': recovery['retained_original_failure_reservations_usd'],
        'reused_successful_model_responses': 724, 'reused_completed_updates': 1,
        'total_sampling_attempts_including_original_failures': sum(key.startswith('sample:') for key in states) + 4,
        'original_stop_report': 'experiments/015/REPORT.md',
    }
    write_json(summary_path, summary)
    report = ROOT / 'analysis/REPORT.md'
    note = (
        '\n## Paid-storage recovery\n\n'
        'This continuation reuses 724 original model responses and the completed treatment step 1. '
        'That optimizer step was not repeated. Four original quota-related API failures remain preserved '
        'in the source run, with full reservations retained. Their four replacement attempts use new IDs '
        'and unchanged evaluation prompts and checkpoint. All later sampling is fresh and on-policy.\n\n'
        f'Total sampling attempts including original failures: {summary["recovery"]["total_sampling_attempts_including_original_failures"]}. '
        f'Retained original failure reservations: ${recovery["retained_original_failure_reservations_usd"]:.8f}. '
        'The accounted total includes imported costs once, new operation costs, and these retained reservations. '
        'The USD 210 token cap is shared across both phases; storage is separate.\n'
    )
    report.write_text(report.read_text() + note)
    shutil.copyfile(report, ROOT / 'REPORT.md')
