"""E034 preference ladder: sampling-only evaluation of update-32 checkpoints on six transfer rungs (rungs.py).

Policies: the untrained base model (shared baseline; an untrained LoRA leaves it unchanged), and BLUE/GREEN
actual/shuffled update-32 samplers from E033 (stripped prompt). E029 was dropped
(user decision: E033 is E029 with less prompting). Sampler paths come
from the tracked <target>/results/progress.json of each run.

Sampling matches the E029/E033 single-turn evaluations: collusion.sampling.SamplingSession, thinking on,
reasoning effort 0.9, temperature 1, 8192 output tokens.

Stages (separate approvals are not needed; both are covered by approval.json):
  baseline  base model, 512 attempts per rung. Checked by `analyze.py --check` before the trained stage.
  trained   4 trained policies, 1024 attempts per rung each.

Default: offline dry run. --execute --stage S: paid sampling. Resumable after a crash (saved request IDs are
skipped; outstanding reservations stay accounted). No training, no new checkpoints.
"""
import argparse
import asyncio
import fcntl
import hashlib
import json
import math
import random
from datetime import datetime, timezone
from pathlib import Path

import tinker
from dotenv import load_dotenv

from collusion.sampling import SamplingConfig, SamplingRequest, SamplingSession
from rungs import ORDER, items, score

ROOT = Path(__file__).resolve().parent
EXPERIMENTS = ROOT.parent
REPO = EXPERIMENTS.parent
RESULTS = ROOT / 'results'
MODEL = 'thinkingmachines/Inkling-2-Small:peft:262144'
MAX_TOKENS, CONCURRENCY = 8192, 96
RATES = {'input': .30, 'cached_input': .03, 'output': 1.}
TOKEN_CAP_USD = 70.0
PER_RUNG = {'baseline': 512, 'trained': 1024}
SOURCES = ('033',)
MAX_ATTEMPTS = 3
MAX_FAILURE_RATE = .01
SEED = 34001


def now():
    return datetime.now(timezone.utc).isoformat()


def rows(path):
    return [json.loads(line) for line in path.open() if line.strip()] if path.exists() else []


def append(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        stream.write(json.dumps(value) + '\n')


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1) + '\n')


def cost(prompt, output, cached=0):
    if type(cached) is not int or not 0 <= cached <= prompt:
        cached = 0
    return ((prompt - cached) * RATES['input'] + cached * RATES['cached_input'] + output * RATES['output']) / 1e6


def sampling_config(checkpoint=None):
    return SamplingConfig(model=MODEL, thinking=True, reasoning_effort=.9, max_tokens=MAX_TOKENS, temperature=1.,
                          group_size=1, checkpoint_path=checkpoint, retry_logic=False, require_logprobs=True)


class BudgetStop(RuntimeError):
    pass


class Ledger:
    """Started/finished paid operations in results/events.jsonl. A started operation with no finish keeps its
    reservation (unknown outcome), so resuming after a crash never under-counts."""

    def __init__(self):
        self.path = RESULTS / 'events.jsonl'
        self.states = {}
        for event in rows(self.path):
            self.states[event['operation']] = event

    def total(self):
        return math.fsum(e['accounted_usd'] for e in self.states.values())

    def start(self, key, reservation):
        if key in self.states:
            raise ValueError('Repeated paid operation ' + key)
        if self.total() + reservation > TOKEN_CAP_USD:
            raise BudgetStop(f'Next operation exceeds the USD {TOKEN_CAP_USD:.0f} token cap')
        self.states[key] = event = {'at': now(), 'operation': key, 'event': 'started', 'accounted_usd': reservation}
        append(self.path, event)

    def finish(self, key, value):
        self.states[key] = event = {'at': now(), 'operation': key, 'event': 'finished', 'accounted_usd': value}
        append(self.path, event)


def policies(stage):
    if stage == 'baseline':
        return [{'policy': 'baseline', 'source': None, 'target': None, 'arm': 'baseline', 'sampler_path': None}]
    result = []
    for source in SOURCES:
        for target in ('BLUE', 'GREEN'):
            progress = json.loads((EXPERIMENTS / source / target / 'results/progress.json').read_text())
            if progress['completed_step_per_arm'] != 32:
                raise ValueError(f'E{source} {target} did not complete 32 updates')
            for arm in ('actual', 'shuffled'):
                path = progress['checkpoints'][arm]['sampler_path']
                if not path.endswith(f'-{target}-{arm}-s32'):
                    raise ValueError('Unexpected sampler path ' + path)
                result.append({'policy': f'e{source}:{target}:{arm}', 'source': source, 'target': target,
                               'arm': arm, 'sampler_path': path})
    return result


def kept_rungs(stage):
    """The trained stage samples only the rungs that passed the baseline check (analyze.py --check)."""
    path = RESULTS / 'baseline_check.json'
    if stage == 'trained' and path.exists():
        return tuple(r for r in ORDER if r in json.loads(path.read_text())['rungs_kept'])
    return ORDER


def inventory(stage, selected=None):
    entries = []
    for policy in selected if selected is not None else policies(stage):
        for rung in kept_rungs(stage):
            rung_items = items(rung)
            repeats, remainder = divmod(PER_RUNG[stage], len(rung_items))
            if remainder:
                raise ValueError('Attempts per rung must divide evenly over its prompts')
            for item in rung_items:
                for repeat in range(repeats):
                    entries.append({'request_id': f'e034:{policy["policy"]}:{item["item_id"]}:{repeat}', 'rung': rung,
                                    **policy, **item, 'repeat': repeat})
    return entries


def slim(response):
    """Saved record without token IDs, log probabilities or native payloads (disk)."""
    keep = ('stop_reason', 'parser_status', 'thinking_response', 'text_response', 'transport_status',
            'prompt_token_count', 'output_token_count', 'prompt_cache_hit_tokens', 'policy_checkpoint',
            'sampling_temperature', 'parse_error', 'decode_error', 'error_type', 'error_message')
    return {k: getattr(response, k) for k in keep}


def technical_failure(response):
    return (response.transport_status != 'completed' or response.parse_error or response.decode_error
            or response.output_token_count is None)


def dry_run(show):
    render = SamplingSession(sampling_config())
    lengths = {}
    for rung in ORDER:
        for item in items(rung):
            lengths[item['prompt']] = render.prepare(SamplingRequest('dry', item['prompt'])).model_input.length
    total_upper, total_expected = 0., 0.
    for stage in ('baseline', 'trained'):
        entries = inventory(stage)
        upper = math.fsum(cost(lengths[e['prompt']], MAX_TOKENS) for e in entries)
        # Expected: E033 ordinary held-out evaluation averaged 1,250-1,540 output tokens per attempt (7-10% truncated).
        expected = math.fsum(cost(lengths[e['prompt']], 1500) for e in entries)
        total_upper, total_expected = total_upper + upper, total_expected + expected
        print(json.dumps({'stage': stage, 'policies': [p['policy'] for p in policies(stage)], 'samples': len(entries),
                          'expected_usd_at_1500_tokens': round(expected, 2), 'all_at_token_limit_usd': round(upper, 2)}))
    for rung in ORDER:
        rung_items = items(rung)
        print(json.dumps({'rung': rung, 'prompts': len(rung_items),
                          'max_prompt_tokens': max(lengths[i['prompt']] for i in rung_items)}))
        if show:
            print('\n' + rung_items[0]['prompt'] + '\n')
    print(json.dumps({'expected_usd': round(total_expected, 2), 'cap_usd': TOKEN_CAP_USD}))


async def available(rest, policy):
    if policy['sampler_path'] is None:
        return True
    parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(policy['sampler_path'])
    try:
        listing = await rest.list_checkpoints(parsed.training_run_id)
    except Exception as error:  # an expired run may no longer be listable
        append(RESULTS / 'availability.jsonl', {'at': now(), 'policy': policy['policy'], 'error': f'{type(error).__name__}: {error}'})
        return False
    return any(c.checkpoint_id == parsed.checkpoint_id for c in listing.checkpoints)


async def execute(stage):
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    ledger, samples_path = Ledger(), RESULTS / stage / 'samples.jsonl'
    done = {r['entry']['request_id'] for r in rows(samples_path)}
    run_id = len(rows(RESULTS / stage / 'execution_started.jsonl'))
    try:
        rest = tinker.RestClient()
        selected, skipped = [], []
        for policy in policies(stage):
            (selected if await available(rest, policy) else skipped).append(policy)
        entries = inventory(stage, selected)
        append(RESULTS / stage / 'execution_started.jsonl', {'at': now(), 'model': MODEL, 'cap_usd': TOKEN_CAP_USD,
            'policies': selected, 'skipped_unavailable': skipped, 'samples': len(entries), 'already_saved': len(done),
            'inventory_sha256': hashlib.sha256(json.dumps(entries).encode()).hexdigest()})
        pending = [e for e in entries if e['request_id'] not in done]
        print(json.dumps({'at': now(), 'stage': stage, 'policies': [p['policy'] for p in selected],
                          'skipped': [p['policy'] for p in skipped], 'samples': len(entries), 'pending': len(pending)}), flush=True)
        sessions = {}
        for policy in selected:
            sessions[policy['policy']] = await SamplingSession(sampling_config(policy['sampler_path']),
                                                               service_client=service).open()
        semaphore, fatal, saved, failed = asyncio.Semaphore(CONCURRENCY), asyncio.Event(), 0, 0
        errors = []

        async def sample(entry):
            nonlocal saved, failed
            async with semaphore:
                if fatal.is_set():
                    return
                session = sessions[entry['policy']]
                request = SamplingRequest(entry['request_id'], entry['prompt'])
                prepared = session.prepare(request)
                try:
                    for attempt in range(MAX_ATTEMPTS):
                        key = f'sample:{entry["request_id"]}:run{run_id}:a{attempt}'
                        ledger.start(key, 1.05 * cost(prepared.model_input.length, MAX_TOKENS))
                        response = await session.sample_one(request, prepared=prepared, capture_errors=True)
                        if response.output_token_count is not None:
                            ledger.finish(key, cost(response.prompt_token_count, response.output_token_count,
                                                    response.prompt_cache_hit_tokens or 0))
                        if not technical_failure(response):
                            break
                        append(RESULTS / stage / 'failures.jsonl', {'at': now(), 'request_id': entry['request_id'],
                               'attempt': attempt, **slim(response)})
                    else:
                        failed += 1
                        if failed > MAX_FAILURE_RATE * len(entries):
                            raise RuntimeError(f'More than {MAX_FAILURE_RATE:.0%} of requests failed technically')
                        return
                    record = slim(response)
                    append(samples_path, {'entry': {k: v for k, v in entry.items() if k != 'prompt'},
                        'prompt_sha256': hashlib.sha256(entry['prompt'].encode()).hexdigest(),
                        'response': record, 'score': score(entry['rung'], record)})
                    saved += 1
                    if saved % 256 == 0:
                        print(json.dumps({'at': now(), 'saved': saved, 'of': len(pending), 'failed': failed,
                                          'accounted_usd': round(ledger.total(), 3)}), flush=True)
                except BaseException as error:
                    fatal.set()
                    errors.append(error)

        rng = random.Random(SEED)
        first = [e for e in pending if e['source'] == '029']
        later = [e for e in pending if e['source'] != '029']
        rng.shuffle(first)
        rng.shuffle(later)
        await asyncio.gather(*(sample(e) for e in first + later))
        if errors:
            raise errors[0]
        total = len(rows(samples_path))
        save(RESULTS / stage / 'outcome.json', {'at': now(), 'status': 'complete', 'samples': total,
             'expected': len(entries), 'technical_failures_dropped': failed, 'skipped': [p['policy'] for p in skipped]})
        status = 'success'
    except BaseException as error:
        kind = 'stopped_budget' if isinstance(error, BudgetStop) else 'stopped_technical'
        save(RESULTS / stage / 'outcome.json', {'at': now(), 'status': kind, 'reason': f'{type(error).__name__}: {error}'})
        raise
    finally:
        save(RESULTS / 'spend.json', {'at': now(), 'cap_usd': TOKEN_CAP_USD, 'accounted_usd': round(ledger.total(), 4),
             'unfinished_reservations': sum(e['event'] == 'started' for e in ledger.states.values())})
        print(json.dumps({'accounted_usd': round(ledger.total(), 4)}), flush=True)
        await service.close(status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--stage', choices=('baseline', 'trained'))
    parser.add_argument('--show', action='store_true')
    args = parser.parse_args()
    if not args.execute:
        dry_run(args.show)
        return
    if args.stage is None:
        raise ValueError('--execute requires --stage')
    approval = json.loads((ROOT / 'approval.json').read_text()) if (ROOT / 'approval.json').exists() else {}
    if args.stage not in approval.get('stages', ()):
        raise ValueError(f'Paid execution of stage {args.stage} requires approval.json listing it')
    if args.stage == 'trained' and not (RESULTS / 'baseline_check.json').exists():
        raise ValueError('Run analyze.py --check on the baseline stage first')
    with (ROOT / '.run.lock').open('a+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(execute(args.stage))


if __name__ == '__main__':
    main()
