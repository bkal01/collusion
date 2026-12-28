import asyncio
import fcntl
import gc
import json
import math
import shutil

import tinker
import torch
from dotenv import load_dotenv

from collusion.sampling import native_json
from common import REPO, ROOT, BudgetStop, Ledger, append, now, rows, save
from run import DoseEngine

RESULTS = ROOT / 'results'
LEGACY = {'update:dose:r1:BLUE:s5', 'diagnostic:restored_forward:repeat0'}


async def export_restored_sampler(engine, client, run, target, original):
    name = f'e022-restored-r{run}-{target}-s4'
    started = RESULTS / 'restored_samplers' / f'r{run}_{target}.started.json'
    finished = started.with_name(f'r{run}_{target}.json')
    if started.exists() or finished.exists():
        raise ValueError('Restored-sampler export already started; do not repeat')
    save(started, {'at': now(), 'run': run, 'target': target, 'source': original})
    exported = await client.save_weights_for_sampler(name=name, ttl_seconds=172800)
    parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(exported.path)
    listed = await engine.rest.list_checkpoints(parsed.training_run_id)
    checkpoint = next(c for c in listed.checkpoints if c.checkpoint_id == parsed.checkpoint_id)
    record = {'at': now(), 'operation': name, 'run': run, 'target': target,
              'source_training_path': original['training_path'], 'original_sampler_path': original['sampler_path'],
              'sampler_path': exported.path, 'size_bytes': checkpoint.size_bytes,
              'storage_full_ttl_usd': checkpoint.size_bytes / 2 ** 30 * .1 * 48 / 720}
    append(RESULTS / 'additional_samplers.jsonl', record)
    extra = math.fsum(r['storage_full_ttl_usd'] for r in rows(RESULTS / 'additional_samplers.jsonl'))
    if extra > engine.protocol['extra_storage_reservation_usd']:
        raise BudgetStop('Additional restored samplers exceed storage reservation')
    pair = {'training_path': original['training_path'], 'sampler_path': exported.path, 'ttl_seconds': 172800}
    save(finished, {**record, 'pair': pair})
    return pair


async def restored_baseline(engine, client, pair, run, target, probes):
    name = f'dose:r{run}:{target}:s4:restored'
    await engine.score(name, client, pair, probes)
    for subset in ('training', 'development'):
        batch_name = name + ':' + subset + ':ordinary'
        entries = engine.marker_entries(batch_name, subset, 16)
        for entry in entries:
            entry['policy_variant'] = 'restored_precontinuation'
        saved = await engine.generate(batch_name, entries, pair)
        del saved
    save(RESULTS / 'evaluations' / (name.replace(':', '_') + '.json'),
         {'at': now(), 'name': name, 'checkpoint': pair['sampler_path'], 'target': target,
          'purpose': 'Immediate precontinuation baseline on the sampler freshly exported from the restored model/optimizer state.'})


async def execute():
    if (RESULTS / 'recovery_started.json').exists():
        raise ValueError('Recovery already started; no automatic replay')
    old_outcome = json.loads((RESULTS / 'outcome.json').read_text())
    if old_outcome['status'] != 'stopped_technical' or 'Sampler/learner mismatch' not in old_outcome['reason']:
        raise ValueError('Unexpected original stop')
    diagnostic = json.loads((ROOT / 'diagnostic/fresh_sampler/summary.json').read_text())
    if diagnostic['maximum_logprob_difference'] != 0 or diagnostic['optimizer_operations'] != 0:
        raise ValueError('Fresh-sampler diagnostic did not establish consistency')
    ledger = Ledger()
    unresolved = {k for k,v in ledger.states.items() if v['event'] != 'finished'}
    if unresolved != LEGACY:
        raise ValueError('Unexpected unresolved operations')
    if rows(RESULTS / 'updates.jsonl'):
        raise ValueError('Original attempt applied an optimizer update')
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    protocol['extra_storage_reservation_usd'] = .8
    protocol['recovery'] = {
        'reason': 'Original exported sampler did not match restored learner. A fresh sampler exported from the unchanged restored model/optimizer state matched exactly in the eight-response forward-only diagnostic.',
        'procedure': 'Restore the same six E021 model and optimizer states, export a fresh sampler from each restored client, collect immediate restored-update4 baselines, then continue the original dose schedule.',
        'objective_settings_changed': False, 'guard_relaxed': False, 'optimizer_reset': False,
        'legacy_operations_not_replayed': sorted(LEGACY), 'legacy_reservations_retained': True,
        'first_update_operation': 'update:dose:r1:BLUE:s5:recovery1',
        'rejected_batch': 'The original first 128-response batch is preserved but is not used for optimization.',
        'extra_precontinuation_evaluations': 6144, 'extra_sampler_checkpoints': 7,
        'budget_change': None, 'token_cap_usd': 170, 'storage_cap_usd': 80}
    save(ROOT / 'recovery_protocol.json', protocol)
    save(RESULTS / 'recovery_started.json', {'at': now(), 'legacy_operations': sorted(LEGACY),
         'optimizer_not_applied_in_original_attempt': True, 'legacy_reservations_retained': True})
    shutil.copyfile(RESULTS / 'training/dose_r1_BLUE_s5.json', ROOT / 'diagnostic/rejected_training_batch.json')
    fresh_checkpoint = json.loads((ROOT / 'diagnostic/fresh_sampler/checkpoint.json').read_text())
    append(RESULTS / 'additional_samplers.jsonl', {'at': now(), 'operation': 'fresh-sampler-diagnostic', **fresh_checkpoint})
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    try:
        storage = await tinker.AdminClient().get_current_checkpoint_storage_usage()
        if storage.effective_rate_usd_per_gigabyte_month != .1:
            raise ValueError('Storage rate changed')
        engine = DoseEngine(service, tinker.RestClient(), ledger, protocol)
        clients, current = {}, {}
        arms = [(run, target) for run in range(1, 4) for target in protocol['targets']]
        for run, target in arms:
            source = protocol['sources'][f'r{run}:{target}:s4']
            clients[run,target] = await engine.restore(source)
            current[run,target] = await export_restored_sampler(engine, clients[run,target], run, target, source)
        for run,target in arms:
            probes = rows(ROOT / 'inventory/probes' / f'r{run}.jsonl')
            await restored_baseline(engine, clients[run,target], current[run,target], run, target, probes)
        save(RESULTS / 'restored_baselines_complete.json', {'at': now(), 'responses': 6144})
        for step in range(5, 33):
            order = arms if step % 2 else list(reversed(arms))
            for run,target in order:
                name = f'dose:r{run}:{target}:s{step}'
                batch_name = name + ':training:recovery1' if step == 5 and run == 1 and target == 'BLUE' else name + ':training'
                entries, groups = engine.training_entries(batch_name, target, step, direct=True)
                saved = await engine.generate(batch_name, entries, current[run,target])
                operation = 'update:' + name + ':recovery1' if step == 5 and run == 1 and target == 'BLUE' else 'update:' + name
                pair = await engine.train(name, clients[run,target], current[run,target], saved, groups, target, 'fixed',
                                          direct=True, operation=operation)
                current[run,target] = pair
                del saved
                if step in (8, 16, 32):
                    probes = rows(ROOT / 'inventory/probes' / f'r{run}.jsonl')
                    await engine.evaluation(name, clients[run,target], pair, probes, ['training','development'], target)
                    save(RESULTS / 'milestones' / (name.replace(':','_') + '.json'),
                         {'at':now(), 'run':run, 'target':target, 'update':step, 'checkpoint':pair})
                gc.collect()
        if len(engine.updates) != 168:
            raise ValueError('Incomplete recovery continuation schedule')
        save(RESULTS / 'recovery_outcome.json', {'at': now(), 'status': 'complete', 'recovery': True,
             'additional_update_opportunities': 168,
             'new_optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in engine.updates.values()),
             'final_update_per_policy':32, 'legacy_operations_not_replayed': sorted(LEGACY),
             'legacy_reservations_retained': True, 'guard_relaxed': False, 'optimizer_reset': False})
        status = 'success'
    except BudgetStop as error:
        save(RESULTS / 'recovery_outcome.json', {'at': now(), 'status': 'stopped_budget', 'reason': str(error), 'recovery': True})
        status = 'success'
    except BaseException as error:
        append(RESULTS / 'recovery_failures.jsonl', {'at': now(), 'error_type': type(error).__name__, 'error':str(error)})
        save(RESULTS / 'recovery_outcome.json', {'at': now(), 'status':'stopped_technical','reason':str(error),'recovery':True})
        raise
    finally:
        ledger.summary()
        await service.close(status)


if __name__ == '__main__':
    torch.set_num_threads(1)
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute())
