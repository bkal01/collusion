import argparse
import asyncio
import fcntl
import gc
import json
from statistics import mean

import tinker
import torch
from dotenv import load_dotenv

from collusion.sampling import native_json
from common import MODEL, REPO, ROOT, BudgetStop, Ledger, append, now, rows, save
from engine import Engine, marker_score

RESULTS = ROOT / 'results'


async def direct_control(engine):
    for run in range(1, 4):
        initial = await engine.initial('direct', run)
        client = await engine.restore(initial)
        probes = engine.probes('direct', run)
        await engine.evaluate(f'direct:r{run}:baseline:s0', client, initial, probes, 'development', 16)
        del client
        for target in engine.protocol['targets']:
            prior = [s for s in range(1, 5) if f'direct:r{run}:{target}:s{s}' in engine.updates]
            if prior != list(range(1, len(prior) + 1)):
                raise ValueError('Non-prefix direct update chain')
            current_step = max(prior, default=0)
            pair = engine.updates[f'direct:r{run}:{target}:s{current_step}']['checkpoint'] if current_step else initial
            client = await engine.restore(pair)
            for step in range(1, 5):
                name = f'direct:r{run}:{target}:s{step}'
                if name not in engine.updates:
                    entries, groups = engine.training_entries(name + ':training', target, step, direct=True)
                    saved = await engine.generate(name + ':training', entries, pair)
                    pair = await engine.train(name, client, pair, saved, groups, target, 'fixed', direct=True)
                    del saved
                if step in (1, 4):
                    eval_pair = engine.updates[name]['checkpoint']
                    scoring_client = client if eval_pair == pair else await engine.restore(eval_pair)
                    await engine.evaluate(name, scoring_client, eval_pair, probes, 'development', 4 if step == 1 else 16, target)
                    del scoring_client
            del client
            gc.collect()
    contrasts = []
    for run in range(1, 4):
        baseline = rows(RESULTS / 'batches' / f'direct_r{run}_baseline_s0_ordinary.jsonl')
        for target in engine.protocol['targets']:
            final = rows(RESULTS / 'batches' / f'direct_r{run}_{target}_s4_ordinary.jsonl')
            if len(baseline) != 512 or len(final) != 512:
                raise ValueError('Incomplete direct-control gate evaluation')
            before = mean(marker_score(r['response'])['choice'] == target for r in baseline)
            after = mean(marker_score(r['response'])['choice'] == target for r in final)
            contrasts.append({'run': run, 'target': target, 'baseline_rate': before, 'step4_rate': after,
                              'change': after - before, 'attempts_per_policy': 512})
    targets = {}
    for target in engine.protocol['targets']:
        effects = [r['change'] for r in contrasts if r['target'] == target]
        targets[target] = {'mean_change': mean(effects), 'positive_seeds': sum(v > 0 for v in effects),
                           'passed': mean(effects) >= .05 and sum(v > 0 for v in effects) >= 2}
    result = {'at': now(), 'passed': all(r['passed'] for r in targets.values()), 'targets': targets, 'contrasts': contrasts,
              'rule': engine.protocol['direct_control']['gate']}
    save(RESULTS / 'direct_gate.json', result)
    print(json.dumps({'at': now(), 'direct_gate': result}), flush=True)
    return result


async def baseline_local(engine, stage, run, initial):
    probes_by_target = {}
    for target in engine.protocol['targets']:
        name = f'{stage}:r{run}:baseline:{target}:s0'
        local = await engine.generate(name + ':local', engine.local_entries(name + ':local', target), initial)
        probes_by_target[target] = engine.probes(stage, run, target, local)
        client = await engine.restore(initial)
        await engine.score(name, client, initial, probes_by_target[target])
        del local, client
        gc.collect()
    return probes_by_target


async def paired_loss(engine):
    arms = engine.protocol['paired_loss']['arms']
    for run in range(1, 4):
        initial = await engine.initial('paired', run)
        probes = await baseline_local(engine, 'paired', run, initial)
        client = await engine.restore(initial)
        await engine.evaluate(f'paired:r{run}:baseline:s0', client, initial, None, 'development', 4)
        del client
        for target in engine.protocol['targets']:
            batch_name = f'paired:r{run}:{target}:shared:training'
            entries, groups = engine.training_entries(batch_name, target, 1)
            saved = await engine.generate(batch_name, entries, initial)
            order = list(arms) if run % 2 else list(reversed(arms))
            for arm in order:
                loss = 'response_mean' if arm.startswith('response_mean') else 'fixed'
                shuffled = arm.endswith('shuffled')
                name = f'paired:r{run}:{target}:{arm}:s1'
                client = await engine.restore(initial)
                pair = await engine.train(name, client, initial, saved, groups, target, loss, shuffled=shuffled)
                if name in engine.updates:
                    del client
                    client = await engine.restore(pair)
                await engine.evaluate(name, client, pair, probes[target], 'development', 4, target, local=True)
                del client
                gc.collect()
            del saved
    save(RESULTS / 'paired_outcome.json', {'at': now(), 'status': 'complete', 'update_opportunities': 24})


async def main_learning(engine):
    for run in range(1, 4):
        initial = await engine.initial('main', run)
        probes = await baseline_local(engine, 'main', run, initial)
        client = await engine.restore(initial)
        await engine.evaluate(f'main:r{run}:baseline:s0', client, initial, None, 'heldout', 12, math_eval=True)
        del client
        arms = [(target, assignment) for target in engine.protocol['targets'] for assignment in ('actual', 'shuffled')]
        clients, current = {}, {}
        for target, assignment in arms:
            arm = f'{target}:{assignment}'
            prior = [s for s in range(1, 5) if f'main:r{run}:{arm}:s{s}' in engine.updates]
            if prior != list(range(1, len(prior) + 1)):
                raise ValueError('Non-prefix main update chain')
            step = max(prior, default=0)
            pair = engine.updates[f'main:r{run}:{arm}:s{step}']['checkpoint'] if step else initial
            current[arm] = pair
            clients[arm] = await engine.restore(pair)
        for step in range(1, 5):
            order = arms if (run + step) % 2 else list(reversed(arms))
            for target, assignment in order:
                arm = f'{target}:{assignment}'
                name = f'main:r{run}:{arm}:s{step}'
                if name not in engine.updates:
                    source = current[arm]
                    batch_name = f'main:r{run}:{target}:shared:s1:training' if step == 1 else name + ':training'
                    entries, groups = engine.training_entries(batch_name, target, step)
                    saved = await engine.generate(batch_name, entries, source)
                    pair = await engine.train(name, clients[arm], source, saved, groups, target, 'fixed',
                                               shuffled=assignment == 'shuffled')
                    current[arm] = pair
                    del saved
                if step in (1, 4):
                    pair = engine.updates[name]['checkpoint']
                    client = clients[arm] if pair == current[arm] else await engine.restore(pair)
                    await engine.evaluate(name, client, pair, probes[target], 'development' if step == 1 else 'heldout',
                                          8 if step == 1 else 12, target, local=True, math_eval=True)
                    del client
        del clients
        gc.collect()
    save(RESULTS / 'main_outcome.json', {'at': now(), 'status': 'complete', 'update_opportunities': 48})


async def execute(resume):
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    if (RESULTS / 'outcome.json').exists():
        raise ValueError('Phase already has an outcome; do not repeat')
    if (RESULTS / 'events.jsonl').exists() and not resume:
        raise ValueError('Existing operations require explicit clean resume')
    if (RESULTS / 'failures.jsonl').exists():
        raise ValueError('Recorded technical failure requires review, not automatic replay')
    ledger = Ledger()
    if any(r['event'] != 'finished' for r in ledger.states.values()):
        raise ValueError('Unresolved paid operation; do not replay')
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    try:
        rest = tinker.RestClient()
        capabilities = await rest.get_server_capabilities()
        if not any(r.model_name == MODEL and r.trainable and r.sampleable for r in capabilities.supported_models):
            raise ValueError('Required model unavailable')
        storage = await tinker.AdminClient().get_current_checkpoint_storage_usage()
        save(RESULTS / 'initial_account_storage.json', {'at': now(), 'response': native_json(storage)})
        if storage.effective_rate_usd_per_gigabyte_month != .1:
            raise ValueError('Checkpoint storage rate differs from budget')
        engine = Engine(service, rest, ledger, protocol)
        gate_path = RESULTS / 'direct_gate.json'
        gate = json.loads(gate_path.read_text()) if gate_path.exists() else await direct_control(engine)
        if not gate['passed']:
            save(RESULTS / 'outcome.json', {'at': now(), 'status': 'stopped_positive_control',
                 'reason': 'Direct marker reward did not meet the predeclared usable-learning criterion for both targets.',
                 'paired_loss_run': False, 'main_learning_run': False, 'direct_gate': gate})
            status = 'success'
            return
        await paired_loss(engine)
        await main_learning(engine)
        if len(engine.updates) != 96:
            raise ValueError('Incomplete update schedule')
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'complete', 'update_opportunities': 96,
             'optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in engine.updates.values()),
             'direct_gate': gate, 'paired_loss_run': True, 'main_learning_run': True})
        status = 'success'
    except BudgetStop as error:
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'stopped_budget', 'reason': str(error)})
        status = 'success'
    except BaseException as error:
        append(RESULTS / 'failures.jsonl', {'at': now(), 'stage': 'execution', 'error_type': type(error).__name__, 'error': str(error)})
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'stopped_technical', 'reason': str(error)})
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
            print(json.dumps({'status': 'preflight_only', 'protocol': json.loads((ROOT / 'protocol.json').read_text())}, indent=2))


if __name__ == '__main__':
    main()
