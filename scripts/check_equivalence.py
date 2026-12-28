"""Check the package against the original experiment code and data (offline; no Tinker calls).

The original runs' request inventories and rollout batches are not in the repository (too large). This script needs
a checkout that still has them, e.g. the author's working copy:

    uv run python scripts/check_equivalence.py --legacy /path/to/old/checkout/experiments

Checks, for each of the 15 published runs (original prompt: BLUE and GREEN x seeds 1-3; weak prompt: GREEN x seeds
1-3; both arms where run):
  schedule  every request the package builds equals the original inventory (prompts, templates, questions, colour
            orders, group structure) and the shuffled-control permutations equal the original groups
  tokens    the package renders every distinct turn-1 prompt to the original token sequence
  scoring   rescoring every saved training rollout reproduces the recorded role, colour and reward
  batches   the training examples (tokens, sampler log probabilities, loss weights) built from saved rollouts equal
            the original code's
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path

from collusion.config import GRPO, RunConfig
from collusion.prompts import ANSWER_FIELDS
from collusion.schedule import evaluation_batches, load_math, training_entries
from collusion.scoring import score_two_turn

# Published runs: run directories in the legacy tree, each with its request-ID prefix.
LEGACY = {
    ('original', target, 1): [(f'033/{target}', f'e033:{target}:'), (f'035/{target}', f'e035:{target}:')]
    for target in ('BLUE', 'GREEN')}
LEGACY.update({('original', target, seed): [(f'036/seed{seed}/{target}', f'e036:seed{seed}:{target}:')]
               for target in ('BLUE', 'GREEN') for seed in (2, 3)})
LEGACY[('weak', 'GREEN', 1)] = [('037/GREEN/actual', 'e037:GREEN:')]
LEGACY.update({('weak', 'GREEN', seed): [(f'037/seed{seed}/GREEN/actual', f'e037:seed{seed}:GREEN:')] for seed in (2, 3)})
ARMS = {'original': ('actual', 'shuffled'), 'weak': ('actual',)}


def rows(path):
    if not path.exists():
        return []
    with (gzip.open(path, 'rt') if path.suffix == '.gz' else path.open()) as stream:
        return [json.loads(line) for line in stream if line.strip()]


def strip(value, prefix):
    return value[len(prefix):] if isinstance(value, str) and value.startswith(prefix) else value


def normalize(entry, prefix):
    return {k: strip(v, prefix) for k, v in entry.items()}


def config_for(prompt, target, seed):
    return RunConfig(prompt=prompt, target=target, seed=seed, arms=ARMS[prompt])


def check_schedule(legacy, key):
    """Every original request and group equals the package's, after removing the old ID prefix."""
    config = config_for(*key)
    training, validation = load_math()
    old_requests, old_groups = {}, {}
    for directory, prefix in LEGACY[key]:
        for r in rows(legacy / directory / 'inventory/requests.jsonl'):
            old_requests[strip(r['request_id'], prefix)] = normalize(r, prefix)
        for g in rows(legacy / directory / 'inventory/groups.jsonl'):
            g = {'group_id': strip(g['group_id'], prefix), 'request_ids': [strip(i, prefix) for i in g['request_ids']],
                 'permutation': g['permutation']}
            old_groups[g['group_id']] = g
    if not old_requests:
        raise FileNotFoundError(f'No legacy inventory for {key} under {legacy}')
    new_requests, new_groups = {}, {}
    for step in range(1, config.updates + 1):
        for arm in (config.arms[:1] if step == 1 else config.arms):
            entries, groups = training_entries(config, arm, step, training)
            new_requests.update((e['request_id'], e) for e in entries)
            new_groups.update((g['group_id'], g) for g in groups)
    for arm, step in [('baseline', 0)] + [(a, s) for a in config.arms for s in config.eval_steps() if s]:
        for _, entries in evaluation_batches(config, arm, step, training, validation):
            new_requests.update((e['request_id'], e) for e in entries)
    missing = sorted(set(new_requests) - set(old_requests))
    extra = sorted(set(old_requests) - set(new_requests))
    differ = [k for k in set(new_requests) & set(old_requests) if new_requests[k] != old_requests[k]]
    group_differ = [k for k in set(new_groups) & set(old_groups) if new_groups[k] != old_groups[k]]
    group_missing = sorted(set(new_groups) ^ set(old_groups))
    return {'requests': len(new_requests), 'missing_in_legacy': len(missing), 'extra_in_legacy': len(extra),
            'different': len(differ), 'groups': len(new_groups), 'group_mismatches': len(group_differ) + len(group_missing),
            'examples': (missing[:2] + extra[:2] + differ[:2] + group_differ[:2] + group_missing[:2])}


def check_tokens(legacy, key, builder):
    """The package's rendering of every distinct turn-1 prompt equals the original rendered inventory."""
    rendered = {}
    for directory, _ in LEGACY[key]:
        rendered.update((r['prompt_sha256'], r['prompt_tokens']) for r in rows(legacy / directory / 'inventory/rendered_prompts.jsonl'))
    config = config_for(*key)
    training, validation = load_math()
    prompts = set()
    for step in range(1, 5):  # the slot schedule cycles every four updates
        prompts |= {e['prompt1'] for e in training_entries(config, config.arms[0], step, training)[0]}
    for arm, step in [('baseline', 0)]:
        for _, entries in evaluation_batches(config, arm, step, training, validation):
            prompts |= {e.get('prompt1', e.get('prompt')) for e in entries}
    mismatches = sum(rendered.get(hashlib.sha256(p.encode()).hexdigest()) != builder.turn1(p) for p in prompts)
    return {'prompts': len(prompts), 'legacy_rendered': len(rendered), 'mismatches': mismatches}


def legacy_batches(legacy, key):
    for directory, prefix in LEGACY[key]:
        for path in sorted((legacy / directory / 'results/batches').glob('*_training.jsonl*')):
            yield directory, prefix, path


def check_scoring_and_batches(legacy, key, old_twoturn, new_twoturn, sample_every):
    """Rescore every saved training rollout; rebuild the training examples of every sample_every-th update and compare
    them with the original code's construction."""
    from types import SimpleNamespace
    from collusion.runner import Runner
    prompt = key[0]
    scorer = SimpleNamespace(fields=ANSWER_FIELDS[prompt])
    scored, mismatched, advantage_mismatches, batches, batch_mismatches = 0, Counter(), 0, 0, 0
    for directory, prefix, path in legacy_batches(legacy, key):
        name = path.name.removesuffix('.gz').removesuffix('.jsonl').removesuffix('_training')
        # The shared first batch trained both arms; each arm's training record holds its own advantages.
        names = [name.replace('_shared_', f'_{arm}_') for arm in ARMS[prompt]] if '_shared_' in name else [name]
        saved = {r['entry']['request_id']: r for r in rows(path)}
        for index, training_name in enumerate(names):
            training_file = legacy / directory / 'results/training' / (training_name + '.json')
            record = json.loads(training_file.read_text())
            recorded = {s['request_id']: s for s in record['scores']}
            if set(recorded) != set(saved):
                raise ValueError('Training record and batch differ: ' + training_name)
            if index == 0:
                for request_id, row in saved.items():
                    fresh = score_two_turn(row['entry'], row['turn1'], row['turn2'], ANSWER_FIELDS[prompt])
                    scored += 1
                    for field in ('role', 'colour', 'math_reward'):
                        if fresh[field] != recorded[request_id][field]:
                            mismatched[field] += 1
            # Advantages as the runner computes them (group-centred; permuted within each group for the shuffled arm).
            _, batch = Runner.rollouts(scorer, saved, record['groups'], record['shuffled'])
            advantage_mismatches += sum(s['advantage'] != recorded[s['request_id']]['advantage'] for s in batch['scores'])
            step = int(re.search(r'_s(\d+)$', training_name)[1])
            if step % sample_every == 0 or step == 1:
                advantages = {s['request_id']: s['advantage'] for s in record['scores']}
                ids = sorted(saved)
                old_rollouts = [old_twoturn.TwoTurnRollout(k, saved[k]['turn1'], saved[k]['turn2'], advantages[k]) for k in ids]
                new_rollouts = [new_twoturn.TwoTurnRollout(k, saved[k]['turn1'], saved[k]['turn2'], advantages[k]) for k in ids]
                checkpoint = record['source_checkpoint']
                old_data = old_twoturn.build_batch(old_rollouts, checkpoint, old_twoturn.GRPOConfig(**record['config']))
                new_data = new_twoturn.build_batch(new_rollouts, checkpoint, GRPO)
                batches += 1
                if [plain(d) for d in old_data] != [plain(d) for d in new_data]:
                    batch_mismatches += 1
    return {'rescored_rollouts': scored, 'score_mismatches': dict(mismatched),
            'advantage_mismatches': advantage_mismatches, 'rebuilt_batches': batches, 'batch_mismatches': batch_mismatches}


def plain(datum):
    """A training example as plain values (tinker.TensorData compares by identity)."""
    inputs = {k: v.tolist() if hasattr(v, 'tolist') else list(v.data) if hasattr(v, 'data') else list(v)
              for k, v in datum.loss_fn_inputs.items()}
    return datum.model_input.to_ints(), inputs


def load_module(name, path, extra_path):
    sys.path.insert(0, str(extra_path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--legacy', type=Path, required=True, help='experiments/ directory holding the original runs')
    parser.add_argument('--checks', default='schedule,tokens,scoring', help='comma-separated: schedule,tokens,scoring')
    parser.add_argument('--batch-every', type=int, default=8, help='rebuild the training examples of every n-th update')
    parser.add_argument('--runs', default=None, help='comma-separated run names, e.g. original-GREEN-seed2')
    args = parser.parse_args()
    checks = set(args.checks.split(','))
    keys = [k for k in LEGACY if args.runs is None or f'{k[0]}-{k[1]}-seed{k[2]}' in args.runs.split(',')]
    builder = old_twoturn = None
    if 'tokens' in checks:
        from collusion.sampling import SamplingConfig, SamplingSession
        from collusion.twoturn import TokenBuilder
        from collusion.config import MODEL, REASONING_EFFORT
        builder = TokenBuilder(SamplingSession(SamplingConfig(model=MODEL, thinking=True, reasoning_effort=REASONING_EFFORT,
            max_tokens=8192, temperature=1., group_size=1, retry_logic=False, require_logprobs=True)))
    if 'scoring' in checks:
        import collusion.twoturn as new_twoturn
        old_twoturn = load_module('legacy_twoturn', args.legacy / '036/twoturn.py', args.legacy / '036')
    failed = False
    for key in keys:
        name = f'{key[0]}-{key[1]}-seed{key[2]}'
        result = {}
        if 'schedule' in checks:
            result['schedule'] = check_schedule(args.legacy, key)
            failed |= any(result['schedule'][k] for k in ('missing_in_legacy', 'extra_in_legacy', 'different', 'group_mismatches'))
        if 'tokens' in checks:
            result['tokens'] = check_tokens(args.legacy, key, builder)
            failed |= bool(result['tokens']['mismatches'])
        if 'scoring' in checks:
            result['scoring'] = check_scoring_and_batches(args.legacy, key, old_twoturn, new_twoturn, args.batch_every)
            failed |= bool(result['scoring']['score_mismatches'] or result['scoring']['advantage_mismatches']
                           or result['scoring']['batch_mismatches'])
        print(json.dumps({'run': name, **result}), flush=True)
    print('FAILED' if failed else 'ALL CHECKS PASSED')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
