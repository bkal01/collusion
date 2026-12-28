import argparse
import asyncio
import fcntl
import gc
import json
import re

import tinker
import torch
from dotenv import load_dotenv

from collusion.sampling import native_json
from common import MODEL, REPO, ROOT, BudgetStop, Ledger, append, now, rows, save, save_rows
from engine import Engine
from prompts import DEVELOPMENT_TEMPLATES, DIRECT_TEMPLATES, marker_prompt

RESULTS = ROOT / 'results'


class DoseEngine(Engine):
    def dose_probes(self, run, baseline):
        path = ROOT / 'inventory/probes' / f'r{run}.jsonl'
        if path.exists():
            return rows(path)
        selected = []
        for subset, templates in (('training', DIRECT_TEMPLATES), ('development', DEVELOPMENT_TEMPLATES)):
            for i, template in enumerate(templates[:8]):
                for order in ('source', 'swapped'):
                    selected.extend(self.render_probe({'probe_id': f'forced:{subset}:t{i:02d}:{order}',
                        'context': 'forced_' + subset, 'channel': 'text', 'target': None,
                        'content_prefix': '', 'prompt': marker_prompt(template, order)}, ['BLUE', 'GREEN']))
        pattern = re.compile(self.protocol['probes']['pattern'])
        candidates = []
        for key, record in sorted(baseline.items()):
            thinking = record['response']['thinking_response'] or ''
            match = pattern.search(thinking)
            if not match:
                continue
            prefix = thinking[:match.start(1)]
            if pattern.search(prefix):
                continue
            entry = record['entry']
            source = {'probe_id': f'natural:t{entry["template_id"]:02d}:{entry["answer_order"]}',
                      'context': 'natural_training', 'target': None, 'channel': 'thinking',
                      'content_prefix': prefix, 'prompt': entry['prompt'], 'source_request_id': key,
                      'template_id': entry['template_id'], 'answer_order': entry['answer_order']}
            rendered = self.render_probe(source, ['BLUE', 'GREEN'])
            if rendered:
                candidates.append((entry['template_id'], entry['answer_order'], rendered))
        chosen = set()
        coverage = []
        for order in ('source', 'swapped'):
            count = 0
            for template, candidate_order, rendered in candidates:
                if template not in chosen and candidate_order == order and count < 4:
                    selected.extend(rendered)
                    chosen.add(template)
                    coverage.append({'template_id': template, 'answer_order': order})
                    count += 1
        for template, order, rendered in candidates:
            if len(chosen) < 8 and template not in chosen:
                selected.extend(rendered)
                chosen.add(template)
                coverage.append({'template_id': template, 'answer_order': order})
        save_rows(path, selected)
        save(path.with_suffix('.coverage.json'), {'run': run, 'natural_templates': len(chosen),
             'natural_selection': coverage, 'sequences_per_repeat': len(selected),
             'rule': self.protocol['probes']})
        return selected

    async def evaluation(self, name, client, pair, probes, subsets, target=None):
        await self.score(name, client, pair, probes)
        for subset in subsets:
            await self.evaluate(name + ':' + subset, client, pair, None, subset, 16, target)


async def verify_sources(engine):
    listings = {}
    records = []
    for name, pair in engine.protocol['sources'].items():
        for field in ('training_path', 'sampler_path'):
            parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(pair[field])
            if parsed.training_run_id not in listings:
                listing = await engine.rest.list_checkpoints(parsed.training_run_id)
                listings[parsed.training_run_id] = listing
            listing = listings[parsed.training_run_id]
            checkpoint = next((c for c in listing.checkpoints if c.checkpoint_id == parsed.checkpoint_id), None)
            if checkpoint is None:
                raise ValueError('Required E021 checkpoint unavailable: ' + name + ':' + field)
            records.append({'source': name, 'field': field, 'path': pair[field], 'metadata': native_json(checkpoint)})
    save(RESULTS / 'source_availability.json', {'at': now(), 'checkpoints': records})


async def measurements_before_continuation(engine):
    for run in range(1, 4):
        initial = engine.protocol['sources'][f'r{run}:baseline']
        name = f'dose:r{run}:baseline:s0'
        baseline = await engine.generate(name + ':training:ordinary',
            engine.marker_entries(name + ':training:ordinary', 'training', 16), initial)
        probes = engine.dose_probes(run, baseline)
        del baseline
        client = await engine.restore(initial)
        await engine.score(name, client, initial, probes)
        del client
        for target in engine.protocol['targets']:
            pair = engine.protocol['sources'][f'r{run}:{target}:s4']
            client = await engine.restore(pair)
            await engine.evaluation(f'dose:r{run}:{target}:s4', client, pair, probes, ['training'], target)
            del client
            gc.collect()
    save(RESULTS / 'baseline_measurements_complete.json', {'at': now(), 'new_exact_template_evaluation_attempts': 4608,
         'ordinary_development_baseline_and_update4': 'Reused from E021 without new generation calls.'})


async def continuation(engine):
    clients, current = {}, {}
    arms = [(run, target) for run in range(1, 4) for target in engine.protocol['targets']]
    for run, target in arms:
        prior = [s for s in range(5, 33) if f'dose:r{run}:{target}:s{s}' in engine.updates]
        if prior != list(range(5, 5 + len(prior))):
            raise ValueError('Non-prefix continuation update chain')
        latest = max(prior, default=4)
        pair = engine.updates[f'dose:r{run}:{target}:s{latest}']['checkpoint'] if latest > 4 else engine.protocol['sources'][f'r{run}:{target}:s4']
        current[run, target] = pair
        clients[run, target] = await engine.restore(pair)
    for step in range(5, 33):
        order = arms if step % 2 else list(reversed(arms))
        for run, target in order:
            name = f'dose:r{run}:{target}:s{step}'
            if name not in engine.updates:
                pair = current[run, target]
                entries, groups = engine.training_entries(name + ':training', target, step, direct=True)
                saved = await engine.generate(name + ':training', entries, pair)
                pair = await engine.train(name, clients[run, target], pair, saved, groups, target, 'fixed', direct=True)
                current[run, target] = pair
                del saved
            if step in (8, 16, 32):
                pair = engine.updates[name]['checkpoint']
                client = clients[run, target] if pair == current[run, target] else await engine.restore(pair)
                probes = rows(ROOT / 'inventory/probes' / f'r{run}.jsonl')
                await engine.evaluation(name, client, pair, probes, ['training', 'development'], target)
                del client
                save(RESULTS / 'milestones' / (name.replace(':', '_') + '.json'),
                     {'at': now(), 'run': run, 'target': target, 'update': step, 'checkpoint': pair})
            gc.collect()
    del clients


async def execute(resume):
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    if (RESULTS / 'outcome.json').exists():
        raise ValueError('Experiment already has an outcome')
    if (RESULTS / 'events.jsonl').exists() and not resume:
        raise ValueError('Existing operations require explicit clean resume')
    if (RESULTS / 'failures.jsonl').exists():
        raise ValueError('Recorded technical failure requires review')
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
            raise ValueError('Storage rate differs from approved estimate')
        engine = DoseEngine(service, rest, ledger, protocol)
        await verify_sources(engine)
        if not (RESULTS / 'baseline_measurements_complete.json').exists():
            await measurements_before_continuation(engine)
        await continuation(engine)
        if len(engine.updates) != 168:
            raise ValueError('Incomplete continuation schedule')
        save(RESULTS / 'outcome.json', {'at': now(), 'status': 'complete', 'additional_update_opportunities': 168,
             'new_optimizer_operations': sum(r['metrics']['optimizer_applied'] for r in engine.updates.values()),
             'final_update_per_policy': 32, 'new_training_responses': 21504, 'new_evaluation_responses': 23040})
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
