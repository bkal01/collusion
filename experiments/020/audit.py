import json
import math
from collections import defaultdict

from collusion.grpo import build_training_batch
from common import ARMS, ROOT, TOKEN_CAP, digest, now, read_rows, sampling_cost, save, text_digest, training_cost, verify
from run import batch_paths, make_rollouts
from scoring import technical_failure


def audit():
    manifest = verify()
    preflight = json.loads((ROOT / 'preflight.json').read_text())
    reservations = preflight['operation_reservations_usd']
    entries = {r['request_id']: r for r in read_rows(ROOT / 'inventory/requests.jsonl')}
    rendered = {r['request_id']: r['prompt_tokens'] for r in read_rows(ROOT / 'inventory/rendered.jsonl')}
    events, maximum = {}, 0.
    for row in read_rows(ROOT / 'results/events.jsonl'):
        key = row['operation']
        if key not in reservations:
            raise ValueError('Unknown paid operation')
        if row['event'] == 'started':
            if key in events or row['accounted_usd'] != reservations[key]:
                raise ValueError('Invalid operation start')
        elif key not in events or events[key]['event'] != 'started' or row['event'] != 'finished':
            raise ValueError('Invalid operation finish')
        events[key] = row
        maximum = max(maximum, math.fsum(e['accounted_usd'] for e in events.values()))
    if maximum > TOKEN_CAP:
        raise ValueError('Historical token cap violation')
    seen, sequences, metadata = set(), set(), {}
    token_totals = defaultdict(lambda: {'prompt': 0, 'output': 0, 'cached': 0})
    for marker in sorted((ROOT / 'results/completed_batches').glob('*.json')):
        complete = json.loads(marker.read_text())
        prediction_path, native_path = batch_paths(complete['batch'])
        if digest(prediction_path) != complete['prediction_sha256'] or digest(native_path) != complete['native_sha256']:
            raise ValueError('Completed batch changed')
        natives = {r['request_id']: r for r in read_rows(native_path)}
        records = read_rows(prediction_path)
        if len(natives) != len(records) or len(records) != complete['responses']:
            raise ValueError('Batch capture counts differ')
        for row in records:
            key, response = row['request_id'], row['response']
            if key not in entries or key in seen or technical_failure(response):
                raise ValueError('Unknown, repeated, or technically failed response')
            seen.add(key)
            entry = entries[key]
            if row['entry_sha256'] != text_digest(json.dumps(entry, sort_keys=True)):
                raise ValueError('Entry hash mismatch')
            if response['prompt_tokens'] != rendered[key] or response['prompt_token_count'] != len(rendered[key]):
                raise ValueError('Native input mismatch')
            if row['policy_checkpoint'] != response['policy_checkpoint'] or row['policy_checkpoint'] != complete['policy_checkpoint']:
                raise ValueError('Response checkpoint mismatch')
            native = natives[key]['response']
            if text_digest(json.dumps(native, sort_keys=True)) != row['native_sha256']:
                raise ValueError('Native response hash mismatch')
            if len(native['sequences']) != 1:
                raise ValueError('Native sequence count mismatch')
            sequence = native['sequences'][0]
            if sequence['sequence_id'] != response['sequence_id'] or response['sequence_id'] in sequences or sequence['stop_reason'] != response['stop_reason']:
                raise ValueError('Sequence identity mismatch')
            sequences.add(response['sequence_id'])
            for names, expected in ((('tokens', 'tokens_np', '_tokens_list'), response['output_tokens']),
                                    (('logprobs', 'logprobs_np', '_logprobs_list'), response['output_logprobs'])):
                found = [sequence[k] for k in names if sequence.get(k) is not None]
                if not found or any(value != expected for value in found):
                    raise ValueError('Native token or probability array mismatch')
            if (len(response['output_tokens']) != response['output_token_count']
                    or len(response['output_logprobs']) != response['output_token_count']
                    or any(not math.isfinite(v) or v > 1e-6 for v in response['output_logprobs'])):
                raise ValueError('Invalid sampled arrays')
            cached = response['prompt_cache_hit_tokens'] or 0
            expected_cost = sampling_cost(response['prompt_token_count'], response['output_token_count'], cached)
            event = events['sample:' + key]
            if event['event'] != 'finished' or event['accounted_usd'] != expected_cost:
                raise ValueError('Sample accounting mismatch')
            token_totals[entry['kind']]['prompt'] += response['prompt_token_count']
            token_totals[entry['kind']]['output'] += response['output_token_count']
            token_totals[entry['kind']]['cached'] += cached
            metadata[key] = {'checkpoint': response['policy_checkpoint'], 'sequence_id': response['sequence_id']}
    finished_samples = {key.removeprefix('sample:') for key, value in events.items() if key.startswith('sample:') and value['event'] == 'finished'}
    if seen != finished_samples:
        raise ValueError('Finished sample inventory differs')
    groups = read_rows(ROOT / 'inventory/groups.jsonl')
    identical_groups = 0
    for group in groups:
        if not any(key in seen for key in group['request_ids']):
            continue
        if not all(key in seen for key in group['request_ids']):
            raise ValueError('Incomplete sampled group')
        if any(rendered[key] != rendered[group['request_ids'][0]] for key in group['request_ids']):
            raise ValueError('Group inputs differ')
        identical_groups += 1
    updates = read_rows(ROOT / 'results/updates.jsonl')
    by_update = {(r['run'], r['arm'], r['step']): r for r in updates}
    if len(by_update) != len(updates):
        raise ValueError('Repeated update')
    processed_total, first_batch_pairs = 0, 0
    for row in updates:
        run, arm, step = row['run'], row['arm'], row['step']
        initial = json.loads((ROOT / f'results/initialization_run{run}.json').read_text())
        source = initial['sampler_path'] if step == 1 else by_update[run, arm, step - 1]['checkpoint']['sampler_path']
        if row['metrics']['policy_checkpoint'] != source:
            raise ValueError('Update source checkpoint chain mismatch')
        pool = arm.split('_')[0] + '_shared' if step == 1 else arm
        selected = [r for r in entries.values() if r['kind'] == 'training' and r['run'] == run and r['step'] == step and r['pool'] == pool]
        gs = [r for r in groups if r['run'] == run and r['step'] == step and r['pool'] == pool]
        prediction_path, _ = batch_paths(f'r{run}:{pool}:s{step}')
        records = {r['request_id']: r for r in read_rows(prediction_path)}
        rollouts, regenerated = make_rollouts(selected, gs, records, source, arm)
        batch_path = ROOT / f'results/training/r{run}_{arm}_s{step}.json'
        if digest(batch_path) != row['batch_sha256'] or json.loads(batch_path.read_text()) != regenerated:
            raise ValueError('Applied batch does not reproduce')
        datums = build_training_batch(rollouts, source)
        processed = sum(d.model_input.length for d in datums)
        applied = any(r.advantage != 0 for r in rollouts)
        if processed != row['metrics']['processed_tokens'] or applied != row['metrics']['optimizer_applied']:
            raise ValueError('Update metrics mismatch')
        event = events[f'update:r{run}:{arm}:s{step}']
        if event['event'] != 'finished' or event['accounted_usd'] != (training_cost(processed) if applied else 0.):
            raise ValueError('Training cost mismatch')
        processed_total += processed if applied else 0
        for group in regenerated['groups']:
            if sorted(group['raw_advantages']) != sorted(group['applied_advantages']):
                raise ValueError('Advantage multiset changed')
        if step == 1 and arm.endswith('shuffled'):
            other = by_update[run, arm.split('_')[0] + '_math', 1]
            other_batch = json.loads((ROOT / f'results/training/r{run}_{other["arm"]}_s1.json').read_text())
            if [r['request_id'] for r in other_batch['scores']] != [r['request_id'] for r in regenerated['scores']]:
                raise ValueError('First-step batches are not shared')
            first_batch_pairs += 1
    probes = read_rows(ROOT / 'inventory/probes.jsonl')
    scoring_sequences, scoring_processed, score_calls = 0, 0, 0
    for path in sorted((ROOT / 'results/scores').glob('*.json')):
        if path.name.endswith('.native.json'):
            continue
        data = json.loads(path.read_text())
        native_path = path.with_suffix('.native.json')
        if digest(native_path) != data['native_sha256']:
            raise ValueError('Forward native response changed')
        native = json.loads(native_path.read_text())
        outputs = native['response']['loss_fn_outputs']
        if len(outputs) != len(probes) or len(data['rows']) != len(probes):
            raise ValueError('Forward result count mismatch')
        processed = sum(p['processed_tokens'] for p in probes)
        for probe, row, output in zip(probes, data['rows'], outputs, strict=True):
            tensor = output['logprobs']
            values = tensor.get('_numpy', tensor.get('data'))
            if values is None or len(values) != probe['processed_tokens']:
                raise ValueError('Forward native array shape mismatch')
            continuation = values[probe['continuation_start'] - 1:]
            if continuation != row['continuation_logprobs'] or math.fsum(continuation) != row['continuation_loglikelihood']:
                raise ValueError('Continuation score mismatch')
        event = events[f'score:{data["suite"]}:repeat{data["repeat"]}']
        if event['event'] != 'finished' or event['accounted_usd'] != training_cost(processed):
            raise ValueError('Forward scoring accounting mismatch')
        if data['step'] == 0:
            initial = json.loads((ROOT / f'results/initialization_run{data["run"]}.json').read_text())
            expected = initial['sampler_path'], initial['training_path']
        else:
            pair = by_update[data['run'], data['arm'], data['step']]['checkpoint']
            expected = pair['sampler_path'], pair['training_path']
        if (data['checkpoint'], data['training_state']) != expected:
            raise ValueError('Scored policy mismatch')
        score_calls += 1
        scoring_sequences += len(probes)
        scoring_processed += processed
    cp_events = {}
    for row in read_rows(ROOT / 'results/checkpoint_events.jsonl'):
        cp_events[row['operation']] = row
    if any(r['event'] != 'finished' for r in cp_events.values()):
        raise ValueError('Unresolved checkpoint save')
    unresolved = [key for key, value in events.items() if value['event'] != 'finished']
    spend = json.loads((ROOT / 'results/spend.json').read_text())
    if math.fsum(row['accounted_usd'] for row in events.values()) != spend['accounted_usd']:
        raise ValueError('Ledger total mismatch')
    outcome = json.loads((ROOT / 'results/outcome.json').read_text())
    if outcome['status'] == 'complete' and (len(seen), len(updates), scoring_sequences, len(cp_events)) != (9920, 32, 3456, 34):
        raise ValueError('Full experiment volume mismatch')
    if outcome['status'] == 'stopped_execution_gate':
        raise ValueError('E020 has no model-format execution gate')
    if any(r['kind'] == 'calibration' for r in entries.values()):
        raise ValueError('E019 calibration was scheduled again')
    if unresolved:
        raise ValueError('Unresolved paid operations')
    result = {'at': now(), 'status': 'passed', 'saved_responses': len(seen), 'unique_sequence_ids': len(sequences),
              'identical_input_sampled_groups': identical_groups, 'updates': len(updates),
              'first_update_shared_batch_pairs': first_batch_pairs, 'scoring_sequences': scoring_sequences,
              'forward_calls': score_calls, 'scoring_processed_tokens': scoring_processed,
              'update_processed_tokens': processed_total, 'checkpoint_pairs': len(cp_events),
              'token_totals': dict(token_totals), 'maximum_live_accounted_usd': maximum,
              'unresolved_operations': len(unresolved), 'frozen_files_unchanged': len(manifest['files']),
              'source_files': {str(path.relative_to(ROOT)): digest(path) for path in (ROOT / 'protocol.json', ROOT / 'manifest.json', ROOT / 'preflight.json')},
              'note': 'Offline integrity checks on actual records; no synthetic tests or paid requests.'}
    save(ROOT / 'analysis/integrity.json', result)
    verify()
    return result


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
