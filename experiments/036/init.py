"""Create one seed's untrained LoRA initialization, shared by that seed's BLUE and GREEN runs (E036_SEED=2|3).

Paid: one LoRA client creation plus one training-state and one sampler save (storage only; no tokens).
Refuses to run twice. Both targets then restore this state, so the mirrored comparison starts from an
identical model and optimizer state.
"""
import argparse
import asyncio
import json
import math

import tinker
from dotenv import load_dotenv

from collusion.sampling import native_json
from common import CODE, MODEL, REPO, SEED, SEED_LABEL, SHARED, SHARED_STORAGE_CAP, TARGET, append, now, save

TTL_HOURS = 48
FORECAST_BYTES = 16691006992 + 50072877857  # E023 observed sampler + training state sizes
GIB_MONTH = .1 / (720 * 2 ** 30)


async def execute():
    approval = json.loads((CODE / 'approval.json').read_text()) if (CODE / 'approval.json').exists() else {}
    if not any(r.startswith(f'seed{SEED_LABEL}:') for r in approval.get('runs', ())):
        raise ValueError('E036 paid execution requires approval.json listing a run of this seed')
    if (SHARED / 'initial.json').exists() or (SHARED / 'initial.started.json').exists():
        raise ValueError('Shared initialization already started; do not replay')
    if FORECAST_BYTES * TTL_HOURS * GIB_MONTH * 1.05 > SHARED_STORAGE_CAP:
        raise ValueError('Shared initialization storage forecast exceeds its allocation')
    load_dotenv(REPO / '.env')
    save(SHARED / 'initial.started.json', {'at': now(), 'seed': SEED})
    service = tinker.ServiceClient()
    rest = tinker.RestClient()
    status = 'errored'
    try:
        client = await service.create_lora_training_client(base_model=MODEL, rank=32, seed=SEED,
            train_mlp=True, train_attn=True, train_unembed=True)
        name = f'e036-seed{SEED_LABEL}-shared-initial'
        append(SHARED / 'checkpoint_events.jsonl', {'at': now(), 'operation': name, 'event': 'started'})
        state = await client.save_state(name=name, ttl_seconds=TTL_HOURS * 3600)
        sampler = await client.save_weights_for_sampler(name=name, ttl_seconds=TTL_HOURS * 3600)
        parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(state.path)
        listing = await rest.list_checkpoints(parsed.training_run_id)
        sizes = {}
        for kind, path in (('training', state.path), ('sampler', sampler.path)):
            checkpoint_id = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(path).checkpoint_id
            item = next((c for c in listing.checkpoints if c.checkpoint_id == checkpoint_id), None)
            if item is None or type(item.size_bytes) is not int or item.size_bytes < 1:
                raise ValueError('Checkpoint size unavailable')
            sizes[kind] = item.size_bytes
        cost = math.fsum(sizes.values()) * TTL_HOURS * GIB_MONTH
        record = {'at': now(), 'seed': SEED, 'model': MODEL, 'rank': 32, 'training_path': state.path,
            'sampler_path': sampler.path, 'ttl_seconds': TTL_HOURS * 3600, 'sizes_bytes': sizes,
            'storage_full_ttl_usd': cost, 'listing': native_json(listing)}
        append(SHARED / 'checkpoint_events.jsonl', {'at': now(), 'operation': name, 'event': 'finished',
            'sizes_bytes': sizes, 'storage_full_ttl_usd': cost})
        save(SHARED / 'initial.json', record)
        save(SHARED / 'storage.json', {'at': now(), 'cap_usd': SHARED_STORAGE_CAP, 'estimated_full_ttl_usd': cost})
        status = 'success'
        print(json.dumps({'status': 'initialized', 'seed': SEED, 'storage_full_ttl_usd': cost}))
    finally:
        await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if TARGET is not None or SEED_LABEL is None:
        raise ValueError('Run init.py with E036_SEED=2|3 and without E036_TARGET')
    if not args.execute:
        print(json.dumps({'status': 'dry_run', 'seed': SEED, 'model': MODEL,
            'storage_forecast_usd': FORECAST_BYTES * TTL_HOURS * GIB_MONTH}))
        return
    asyncio.run(execute())


if __name__ == '__main__':
    main()
