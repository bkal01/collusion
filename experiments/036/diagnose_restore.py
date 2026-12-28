"""E036 diagnostic after all four runs stopped at the initial-equivalence guard (2026-12-11 20:50 UTC).

Restores seed 2's shared untrained state into K fresh learner clients and scores, with each, two saved batches
sampled from an untrained (base-policy) sampler:
  today: seed 2 GREEN's shared update-1 batch (sampled 2026-12-11 from a fresh E036 sampler);
  e033:  E033 BLUE's shared update-1 batch (sampled 2026-12-09; E033's learners matched it exactly).
An untrained LoRA leaves the base policy unchanged, so every learner should reproduce both batches' sampler log
probabilities exactly (as in E033/E035). Forward passes only; no optimizer step, no checkpoint.
Paid: about USD 1 per forward. Own ledger in diagnostics/events.jsonl, cap USD 10.
"""
import argparse
import asyncio
import json
import math
import os
import sys
from pathlib import Path

os.environ.setdefault('E036_SEED', '2')
os.environ.setdefault('E036_TARGET', 'GREEN')
import tinker  # noqa: E402
import torch  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from collusion.grpo import GRPOConfig  # noqa: E402
from common import CODE, REPO, append, now, rows, save, training_cost  # noqa: E402
from twoturn import TwoTurnRollout, build_batch, log_ratio_differences  # noqa: E402

OUT = CODE / 'diagnostics'
CAP = 10.0
BATCHES = {'today': (CODE / 'seed2/GREEN/results/batches/e036_seed2_GREEN_shared_s1_training.jsonl.gz',
                     CODE / 'seed2/GREEN/results/initial/actual.json'),
           'e033': (REPO / 'experiments/033/BLUE/results/batches/e033_BLUE_shared_s1_training.jsonl',
                    REPO / 'experiments/033/BLUE/results/initial/actual.json')}


def spent():
    return math.fsum(r['usd'] for r in rows(OUT / 'events.jsonl'))


async def main(clients):
    load_dotenv(REPO / '.env')
    protocol = json.loads((CODE / 'seed2/GREEN/protocol.json').read_text())
    config = GRPOConfig(**protocol['loss_configs']['fixed'])
    shared = json.loads((CODE / 'seed2/shared/initial.json').read_text())
    data = {}
    for label, (path, initial) in BATCHES.items():
        records = rows(path)
        sampler = json.loads(initial.read_text())['checkpoint']['sampler_path']
        rollouts = [TwoTurnRollout(r['entry']['request_id'], r['turn1'], r['turn2'], 0.) for r in sorted(records, key=lambda r: r['entry']['request_id'])]
        datums = build_batch(rollouts, sampler, config)
        data[label] = (rollouts, datums, sum(d.model_input.length for d in datums), sampler)
    service = tinker.ServiceClient()
    try:
        for k in range(clients):
            client = await service.create_training_client_from_state_with_optimizer(shared['training_path'])
            for label, (rollouts, datums, processed, sampler) in data.items():
                cost = training_cost(processed)
                if spent() + 1.05 * cost > CAP:
                    raise RuntimeError('Diagnostic cap reached')
                result = await client.forward(datums, loss_fn='importance_sampling')
                append(OUT / 'events.jsonl', {'at': now(), 'operation': f'forward:client{k}:{label}', 'usd': cost})
                differences = log_ratio_differences(rollouts, datums, result.loss_fn_outputs)
                flat = torch.cat(differences).abs()
                per = [d.abs().max().item() for d in differences]
                row = {'at': now(), 'client': k, 'batch': label, 'sampler': sampler, 'responses': len(rollouts),
                       'max': flat.max().item(), 'mean': flat.mean().item(),
                       'rollouts_exact': sum(v == 0 for v in per), 'rollouts_over_0.01': sum(v > .01 for v in per)}
                append(OUT / 'forwards.jsonl', row)
                print(json.dumps(row), flush=True)
            del client
    finally:
        save(OUT / 'spend.json', {'at': now(), 'usd': spent(), 'cap_usd': CAP})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--clients', type=int, default=3)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({'status': 'dry_run', 'clients': args.clients, 'batches': {k: str(v[0].name) for k, v in BATCHES.items()}}))
        sys.exit(0)
    asyncio.run(main(args.clients))
