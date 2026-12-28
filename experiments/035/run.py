"""E035 per-target runner: continue E033 from update 32 to update 48. Set E035_TARGET=BLUE or GREEN.

Each arm (actual, shuffled) restores its own E033 update-32 learner state (weights and optimizer), is checked against
E033's recorded update-32 probe scores, exports a fresh sampler, and continues the on-policy chain for 16 updates
with E033's schedule, reward, loss and learning rate. Before the first optimizer step the restored learner is checked
against its update-33 batch (E033's exact-equivalence guard).
"""
import argparse
import asyncio
import fcntl
import gc
import json

import tinker
import torch
from dotenv import load_dotenv

from collusion.sampling import native_json
from common import CODE, MODEL, REPO, ROOT, STORAGE_CAP, TARGET, TOKEN_CAP, BudgetStop, Ledger, append, now, save
from design import ARMS, EVAL_REPEATS, FIRST, LAST, PREFIX, PROBE_STEPS, training_name
from engine import PilotEngine
from prepare import verify

RESULTS = ROOT / 'results'


async def execute():
    approval = json.loads((CODE / 'approval.json').read_text()) if (CODE / 'approval.json').exists() else {}
    if TARGET not in approval.get('targets', ()):
        raise ValueError('E035 paid execution requires approval.json listing this target')
    verify()
    if (RESULTS / 'execution_started.json').exists() or (RESULTS / 'events.jsonl').exists():
        raise ValueError('Execution already started; no automatic replay or resume')
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    if protocol['decision_rule'] is not None or protocol['minimum_effect_gate'] is not None:
        raise ValueError('User did not authorize an effect-based decision rule')
    save(RESULTS / 'execution_started.json', {'at': now(), 'target': TARGET, 'decision_rule': None,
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
        probes = engine.fixed_probes()
        clients, current = {}, {}
        for arm in ARMS:
            client, source = await engine.resume(arm)
            await engine.check_resumed(arm, client, source, probes)
            clients[arm] = client
            current[arm] = await engine.checkpoint(client, f'{PREFIX}:{arm}:s32')
            save(RESULTS / 'initial' / f'{arm}.json', {'at': now(), 'arm': arm,
                'source_training_path': source['training_path'], 'source_sampler_path': source['sampler_path'],
                'checkpoint': current[arm]})
        for step in range(FIRST, LAST + 1):
            order = ARMS if step % 2 else tuple(reversed(ARMS))
            for arm in order:
                name = f'{PREFIX}:{arm}:s{step}'
                entries, groups = engine.training_batch(arm, step)
                source = current[arm]
                saved = await engine.generate_two_turn(training_name(arm, step), entries, source)
                if step == FIRST:
                    await engine.verify_initial_learners({arm: clients[arm]}, source, saved, groups)
                pair = await engine.train(name, clients[arm], source, saved, groups, shuffled=arm == 'shuffled')
                current[arm] = pair
                if step in PROBE_STEPS:
                    await engine.probe_point(arm, step, clients[arm], pair, probes)
                if step in EVAL_REPEATS:
                    await engine.pilot_evaluation(arm, step, clients[arm], pair, probes)
                del saved
                gc.collect()
            save(RESULTS / 'progress.json', {'at': now(), 'completed_step_per_arm': step,
                'updates': len(engine.updates), 'spend': ledger.summary(), 'checkpoints': current})
        verify()
        expected = (LAST - FIRST + 1) * len(ARMS)
        if len(engine.updates) != expected:
            raise ValueError('Incomplete update schedule')
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'complete', 'target': TARGET, 'update_opportunities': expected,
            'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in engine.updates.values()),
            'first_update_per_arm': FIRST, 'final_update_per_arm': LAST, 'decision_rule': None, 'automatic_follow_up': False})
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
    if TARGET is None:
        raise ValueError('Set E035_TARGET=BLUE or GREEN')
    if not args.execute:
        print(json.dumps({'status': 'preflight_only', 'target': TARGET, 'verified_files': len(verify()['files'])}))
        return
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute())


if __name__ == '__main__':
    main()
