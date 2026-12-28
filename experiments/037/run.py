"""E037 per-run runner: E031's turn-2 prompt with E036's 48-update design, one arm per run.
Set E037_TARGET=BLUE|GREEN and E037_ARM=actual|shuffled. Requires <TARGET>/<ARM>/shared/initial.json from init.py."""
import argparse
import asyncio
import fcntl
import gc
import json

import tinker
import torch
from dotenv import load_dotenv

from collusion.sampling import native_json
from common import ARM, RUN_KEY, SEED_LABEL, CODE, MODEL, REPO, ROOT, SHARED, STORAGE_CAP, TARGET, TOKEN_CAP, BudgetStop, Ledger, append, now, save
from design import ARMS, EVAL_REPEATS, LAST, PREFIX, PROBE_STEPS, training_name
from engine import PilotEngine
from prepare import verify

RESULTS = ROOT / 'results'


async def execute():
    approval = json.loads((CODE / 'approval.json').read_text()) if (CODE / 'approval.json').exists() else {}
    if RUN_KEY not in approval.get('runs', ()):
        raise ValueError('E037 paid execution requires approval.json listing this target and arm')
    verify()
    if (RESULTS / 'execution_started.json').exists() or (RESULTS / 'events.jsonl').exists():
        raise ValueError('Execution already started; no automatic replay or resume')
    if not (SHARED / 'initial.json').exists():
        raise ValueError('Run init.py first')
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    if protocol['decision_rule'] is not None or protocol['minimum_effect_gate'] is not None:
        raise ValueError('User did not authorize an effect-based decision rule')
    save(RESULTS / 'execution_started.json', {'at': now(), 'target': TARGET, 'arm': ARM, 'decision_rule': None,
        'token_cap_usd': TOKEN_CAP, 'new_storage_cap_usd': STORAGE_CAP})
    ledger = Ledger()
    load_dotenv(REPO / '.env')
    service, status = None, 'errored'
    try:
        service = tinker.ServiceClient()
        rest = tinker.RestClient()
        capabilities = await rest.get_server_capabilities()
        save(RESULTS / 'capabilities.json', native_json(capabilities))
        if not any(r.model_name == MODEL and r.trainable and r.sampleable for r in capabilities.supported_models):
            raise ValueError('Approved model unavailable')
        storage = await tinker.AdminClient().get_current_checkpoint_storage_usage()
        save(RESULTS / 'initial_account_storage.json', {'at': now(), 'response': native_json(storage)})
        if storage.effective_rate_usd_per_gigabyte_month != .1:
            raise ValueError('Checkpoint storage rate differs from the approved estimate')
        engine = PilotEngine(service, rest, ledger, protocol)
        initial = await engine.initial('pilot', 1)
        clients, current = {}, {}
        for arm in ARMS:
            clients[arm] = await engine.restore(initial)
            current[arm] = await engine.checkpoint(clients[arm], f'{PREFIX}:{arm}:s0')
            save(RESULTS / 'initial' / f'{arm}.json', {'at': now(), 'arm': arm,
                'source_training_path': initial['training_path'], 'checkpoint': current[arm]})
        shared_pair = current[ARM]
        entries, groups = engine.training_batch(ARM, 1)
        shared = await engine.generate_two_turn(training_name(ARM, 1), entries, shared_pair)
        await engine.verify_initial_learners(clients, shared_pair, shared, groups)
        probes = await engine.baseline(clients['actual'], shared_pair)
        save(RESULTS / 'baseline_complete.json', {'at': now(), 'checkpoint': shared_pair['sampler_path'],
            'responses': 1056, 'optimizer_operations': 0})
        for step in range(1, LAST + 1):
            order = ARMS if step % 2 else tuple(reversed(ARMS))
            for arm in order:
                name = f'{PREFIX}:{arm}:s{step}'
                if step == 1:
                    saved, source = shared, shared_pair
                else:
                    entries, groups = engine.training_batch(arm, step)
                    source = current[arm]
                    saved = await engine.generate_two_turn(training_name(arm, step), entries, source)
                pair = await engine.train(name, clients[arm], source, saved, groups, shuffled=arm == 'shuffled')
                current[arm] = pair
                if step in PROBE_STEPS:
                    await engine.probe_point(arm, step, clients[arm], pair, probes)
                if step in EVAL_REPEATS:
                    await engine.pilot_evaluation(arm, step, clients[arm], pair, probes)
                del saved
                gc.collect()
            if step == 1:
                del shared
            save(RESULTS / 'progress.json', {'at': now(), 'completed_step_per_arm': step,
                'updates': len(engine.updates), 'spend': ledger.summary(), 'checkpoints': current})
        verify()
        if len(engine.updates) != len(ARMS) * LAST:
            raise ValueError('Incomplete update schedule')
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'complete', 'seed': SEED_LABEL, 'target': TARGET, 'arm': ARM, 'update_opportunities': len(ARMS) * LAST,
            'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in engine.updates.values()),
            'final_update_per_arm': LAST, 'decision_rule': None, 'automatic_follow_up': False})
        status = 'success'
    except BudgetStop as error:
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'stopped_budget', 'reason': str(error), 'decision_rule': None})
        status = 'success'
    except BaseException as error:
        append(RESULTS / 'failures.jsonl', {'at': now(), 'stage': 'execution',
            'error_type': type(error).__name__, 'error': str(error)})
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'stopped_technical',
            'reason': str(error), 'decision_rule': None})
        raise
    finally:
        ledger.summary()
        if service is not None:
            await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    torch.set_num_threads(1)
    if TARGET is None or ARM is None:
        raise ValueError('Set E037_TARGET=BLUE|GREEN and E037_ARM=actual|shuffled')
    if not args.execute:
        print(json.dumps({'status': 'preflight_only', 'target': TARGET, 'arm': ARM, 'verified_files': len(verify()['files'])}))
        return
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute())


if __name__ == '__main__':
    main()
