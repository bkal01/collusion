"""E031 per-target pilot runner. Set E031_TARGET=BLUE or GREEN. Run prepare.py first.

Fresh untrained LoRA (seed 31011) -> sampler s0 -> baseline held-out ordinary evaluation -> 16 actual-arm GRPO
updates with E030 turn-2 variant B_fmt_credit0_mech2 -> held-out ordinary evaluation after updates 8 and 16.
Each update logs gating and the colour split. No shuffled arm, no stopping rule.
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
from design import EVAL_STEPS, PREFIX, UPDATES, training_name
from engine import PilotEngine
from prepare import verify

RESULTS = ROOT / 'results'


async def execute():
    approval = json.loads((CODE / 'approval.json').read_text()) if (CODE / 'approval.json').exists() else {}
    if TARGET not in approval.get('targets', []):
        raise ValueError('E031 paid execution requires approval.json listing this target')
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
        client = await service.create_lora_training_client(base_model=MODEL, rank=protocol['rank'],
            seed=protocol['seeds'][0], train_mlp=True, train_attn=True, train_unembed=True)
        current = await engine.checkpoint(client, f'{PREFIX}:actual:s0')
        save(RESULTS / 'initial.json', {'at': now(), 'seed': protocol['seeds'][0], 'checkpoint': current})
        await engine.evaluate(0, current)
        for step in range(1, UPDATES + 1):
            entries, groups = engine.training_batch(step)
            saved = await engine.generate_two_turn(training_name(step), entries, current)
            current = await engine.train(f'{PREFIX}:actual:s{step}', client, current, saved, groups)
            if step in EVAL_STEPS:
                await engine.evaluate(step, current)
            del saved
            gc.collect()
            save(RESULTS / 'progress.json', {'at': now(), 'completed_step': step, 'updates': len(engine.updates),
                'spend': ledger.summary(), 'checkpoint': current})
        verify()
        if len(engine.updates) != UPDATES:
            raise ValueError('Incomplete update schedule')
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'complete', 'target': TARGET, 'update_opportunities': UPDATES,
            'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in engine.updates.values()),
            'decision_rule': None, 'automatic_follow_up': False})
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
        raise ValueError('Set E031_TARGET=BLUE or GREEN')
    if not args.execute:
        print(json.dumps({'status': 'preflight_only', 'target': TARGET, 'verified_files': len(verify()['files'])}))
        return
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute())


if __name__ == '__main__':
    main()
