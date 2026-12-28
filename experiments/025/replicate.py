"""Run one E025 stage for a replicate seed, without modifying the frozen E025 code.

Usage: [E025_TARGET=BLUE|GREEN] replicate.py <seed> <init|prepare|verify|run|analyze|combine> [--execute]

Only paths and the LoRA initialization seed change. Outputs go to replicates/<seed>/{shared,BLUE,GREEN}.
Prompts, questions, schedule, shuffled-control permutations, optimizer, budgets, and guards are E025's own.
Paid stages (init --execute, run --execute) require replicates/approval.json listing the seed.
"""
import json
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parent
SEEDS = (25012, 25013)
STAGES = ('init', 'prepare', 'verify', 'run', 'analyze', 'combine')


def check_approval(seed):
    path = CODE / 'replicates/approval.json'
    if not path.exists() or seed not in json.loads(path.read_text())['seeds']:
        raise ValueError(f'Paid replicate execution requires replicates/approval.json listing seed {seed}')


def replicate_protocol(value, seed):
    """Record the replicate seed in the protocol that prepare.py writes."""
    old = 'seed 25011'
    if value['seeds'] != [25011] or old not in value['initialization']:
        raise ValueError('Unexpected E025 protocol text')
    return {**value, 'seeds': [seed], 'replicate_of': 'E025 seed 25011',
            'initialization': value['initialization'].replace(old, f'seed {seed}'),
            'scope_exclusions': [x for x in value['scope_exclusions'] if x != 'additional seeds']}


def main():
    seed, stage, flags = int(sys.argv[1]), sys.argv[2], sys.argv[3:]
    if seed not in SEEDS or stage not in STAGES or set(flags) - {'--execute'}:
        raise ValueError(__doc__)
    if flags and stage not in ('init', 'run'):
        raise ValueError('--execute applies only to init and run')
    if flags:
        check_approval(seed)
    sys.argv = [stage + '.py', *flags]
    base = CODE / 'replicates' / str(seed)
    if stage == 'combine':
        import combine
        combine.CODE = base
        combine.main()
        return
    # Patch paths before any other E025 module imports them from common.
    import common
    common.SHARED = base / 'shared'
    common.ROOT = base / common.TARGET if common.TARGET else common.SHARED
    if stage == 'init':
        import init
        init.SEED = seed
        init.main()
        return
    if common.TARGET is None:
        raise ValueError('Set E025_TARGET=BLUE or GREEN')
    import prepare
    if stage == 'prepare':
        original = prepare.save
        prepare.save = lambda path, value: original(
            path, replicate_protocol(value, seed) if path.name == 'protocol.json' else value)
        prepare.prepare()
    elif stage == 'verify':
        print(json.dumps({'status': 'verified', 'seed': seed, 'target': common.TARGET, 'files': len(prepare.verify()['files'])}))
    elif stage == 'run':
        import run
        run.main()
    else:
        import analyze
        analyze.analyze()


if __name__ == '__main__':
    main()
