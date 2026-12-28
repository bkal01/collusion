"""Train one run.

    uv run python -m collusion.train --prompt original --target GREEN --seed 2             # dry run (free)
    uv run python -m collusion.train --prompt original --target GREEN --seed 2 --execute   # paid, on Tinker

Needs TINKER_API_KEY in the environment or in .env. Rerun the same command to resume an interrupted run.
Published seeds (1-3) reproduce the published initialization seeds and shuffled-control permutations.
"""
import argparse
import asyncio
import fcntl
import json

import torch
from dotenv import load_dotenv

from collusion import config as C
from collusion.config import RunConfig


def estimate(config):
    tokens = C.OBSERVED_USD_PER_ARM[config.prompt] * len(config.arms) * config.updates / C.UPDATES
    gib = {'sampler': 15.5, 'state': 46.6}  # observed checkpoint sizes
    hours_per_gib = (gib['sampler'] * C.TTL_HOURS['sampler'] * config.updates
                     + gib['state'] * C.TTL_HOURS['state'] * len(config.state_steps())
                     + (gib['sampler'] + gib['state']) * C.TTL_HOURS['final'])
    storage = hours_per_gib * len(config.arms) * C.STORAGE_USD_PER_GIB_MONTH / 720
    return {'tokens_usd': round(tokens), 'checkpoint_storage_usd': round(storage, 1)}


def parse(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--prompt', required=True, choices=('original', 'weak'))
    parser.add_argument('--target', required=True, choices=('BLUE', 'GREEN'))
    parser.add_argument('--seed', required=True, type=int, help='1-3 reproduce the published seeds')
    parser.add_argument('--arms', default='actual,shuffled', help='actual, shuffled, or both (default)')
    parser.add_argument('--updates', type=int, default=C.UPDATES)
    parser.add_argument('--name', default=None, help='run directory name under runs/ (default <prompt>-<target>-seed<seed>)')
    parser.add_argument('--max-usd', type=float, default=None,
                        help='stop (resumably) once the token cost estimate reaches this; may overshoot by one batch')
    parser.add_argument('--execute', action='store_true', help='run on Tinker (paid); without it, a free dry run')
    args = parser.parse_args(argv)
    config = RunConfig(prompt=args.prompt, target=args.target, seed=args.seed, arms=tuple(args.arms.split(',')),
                       updates=args.updates, name=args.name)
    return args, config


def main(argv=None):
    args, config = parse(argv)
    torch.set_num_threads(1)
    from collusion.runner import Runner  # loads the tokenizer
    runner = Runner(config, max_usd=args.max_usd)
    plan = {'run': config.name, 'directory': str(config.directory), 'prompt': config.prompt, 'target': config.target,
            'arms': list(config.arms), 'updates': config.updates, 'lora_seed': config.lora_seed,
            'permutation_base': config.permutation_base,
            'published': C.PUBLISHED.get((config.prompt, config.seed), {}).get('experiments'),
            'resume_points': runner.resume_points() if config.directory.exists() else None,
            'token_cost_so_far_usd': round(runner.spend.total, 2), 'estimate': estimate(config)}
    print(json.dumps(plan, indent=2))
    if not args.execute:
        print('Dry run: nothing was sent to Tinker. Add --execute to run.')
        return
    load_dotenv(C.REPO / '.env')
    config.directory.mkdir(parents=True, exist_ok=True)
    with (config.directory / '.lock').open('a+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f'{config.name} is already running')
        asyncio.run(runner.run())


if __name__ == '__main__':
    main()
