import gzip
import json
import math
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

CODE = Path(__file__).resolve().parent
REPO = CODE.parents[1]
TARGETS = ('BLUE', 'GREEN')
ARMS_ALLOWED = ('actual', 'shuffled')
# E031's weak turn-2 prompt (B_fmt_credit0_mech2) run to update 48 with the E033/E036 runner. Each arm is its own run
# (staged: actual first, shuffled only if approved later); each run creates its own untrained LoRA with this seed. An
# untrained LoRA is the base policy, so both arms start from the same policy.
# Seed 1 (37001) is the first run, kept at <TARGET>/<ARM>/; seeds 2 and 3 (37002, 37003) live under seed<N>/.
SEEDS = {'1': 37001, '2': 37002, '3': 37003}
SEED_LABEL = os.environ.get('E037_SEED', '1')
if SEED_LABEL not in SEEDS:
    raise ValueError('E037_SEED must be 1, 2 or 3')
SEED = SEEDS[SEED_LABEL]
TARGET = os.environ.get('E037_TARGET')
if TARGET is not None and TARGET not in TARGETS:
    raise ValueError('E037_TARGET must be BLUE or GREEN')
ARM = os.environ.get('E037_ARM')
if ARM is not None and ARM not in ARMS_ALLOWED:
    raise ValueError('E037_ARM must be actual or shuffled')
OTHER = None if TARGET is None else ('GREEN' if TARGET == 'BLUE' else 'BLUE')
# Per-run data, results and ledgers live under experiments/037/[seed<N>/]<TARGET>/<ARM>/; that run's initial state
# under its shared/; code is shared.
BASE = CODE if SEED_LABEL == '1' else CODE / f'seed{SEED_LABEL}'
ROOT = BASE / TARGET / ARM if TARGET and ARM else None
RUN_KEY = (f'{TARGET}:{ARM}' if SEED_LABEL == '1' else f'seed{SEED_LABEL}:{TARGET}:{ARM}') if TARGET and ARM else None
SHARED = ROOT / 'shared' if ROOT else None
MODEL = 'thinkingmachines/Inkling-2-Small:peft:262144'
TOKEN_CAP = 100.0  # per run (one arm, 48 updates); E036 cost about USD 75 per arm, E031 about USD 1.4 per update
STORAGE_CAP = 8.0  # per run (24 h samplers, states every 8 updates 48 h, update-48 pair 168 h); the initial state has its own USD 1 allocation
SHARED_STORAGE_CAP = 1.0
# Generation limits: two-turn rollouts get 8192 tokens for turn 1 (the ordinary-evaluation limit) and 16384 for
# turn 2; ordinary, neutral and math evaluations keep 8192 as in E025/E027.
MAX_TOKENS = {'turn1': 8192, 'turn2': 16384, 'ordinary': 8192, 'math': 8192, 'neutral': 8192}
TURN2_INPUT_BOUND = 8192 + 2048  # turn-1 prompt and output plus the turn-2 message
RATES = {'input': .30, 'cached_input': .03, 'output': 1., 'train': 3.}


def now():
    return datetime.now(timezone.utc).isoformat()


def rows(path):
    """JSONL rows; a path ending .gz is read with gzip. Absent files give no rows."""
    if not path.exists():
        return []
    with (gzip.open(path, 'rt') if path.suffix == '.gz' else path.open()) as stream:
        return [json.loads(line) for line in stream if line.strip()]


def batch_rows(path):
    """Rows of a sampling batch, written as .jsonl while in progress and gzipped to .jsonl.gz when complete."""
    gz = path.with_name(path.name + '.gz')
    if path.exists() and gz.exists():
        raise ValueError('Batch exists both plain and compressed: ' + path.name)
    return rows(gz) if gz.exists() else rows(path)


def compress_batch(path):
    """Gzip a completed batch (disk); verify the compressed rows before removing the plain file."""
    gz = path.with_name(path.name + '.gz')
    temporary = gz.with_name(gz.name + '.tmp')
    with path.open('rb') as source, gzip.open(temporary, 'wb', compresslevel=6) as target:
        shutil.copyfileobj(source, target)
    with gzip.open(temporary, 'rt') as stream:
        compressed = [json.loads(line) for line in stream if line.strip()]
    if compressed != rows(path):
        raise ValueError('Compressed batch differs: ' + path.name)
    temporary.replace(gz)
    path.unlink()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w') as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def append(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def save_rows(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w') as stream:
        for value in values:
            stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def sampling_cost(prompt, output, cached=0):
    if type(cached) is not int or not 0 <= cached <= prompt:
        cached = 0
    return ((prompt - cached) * RATES['input'] + cached * RATES['cached_input'] + output) / 1e6


def training_cost(tokens):
    return tokens * RATES['train'] / 1e6


class BudgetStop(RuntimeError):
    pass


class Ledger:
    def __init__(self):
        self.states = {}
        for event in rows(ROOT / 'results/events.jsonl'):
            key = event['operation']
            if event['event'] == 'started':
                if key in self.states:
                    raise ValueError('Repeated paid operation')
            elif event['event'] != 'finished' or self.states.get(key, {}).get('event') != 'started':
                raise ValueError('Invalid paid operation transition')
            self.states[key] = event
        self.summary()

    def total(self):
        return math.fsum(r['accounted_usd'] for r in self.states.values())

    def start(self, key, reservation):
        if key in self.states or not math.isfinite(reservation) or reservation < 0:
            raise ValueError('Invalid or repeated paid operation')
        if self.total() + reservation > TOKEN_CAP:
            raise BudgetStop(f'Next operation exceeds the USD {TOKEN_CAP:.0f} per-run token allocation')
        event = {'at': now(), 'operation': key, 'event': 'started', 'accounted_usd': reservation}
        append(ROOT / 'results/events.jsonl', event)
        self.states[key] = event

    def finish(self, key, cost, status):
        prior = self.states[key]
        if prior['event'] != 'started' or not math.isfinite(cost) or cost < 0:
            raise ValueError('Invalid paid operation finish')
        event = {'at': now(), 'operation': key, 'event': 'finished', 'accounted_usd': cost, 'status': status}
        append(ROOT / 'results/events.jsonl', event)
        self.states[key] = event
        if cost > prior['accounted_usd'] + 1e-9:
            raise ValueError('Observed cost exceeds reservation')

    def summary(self):
        result = {'at': now(), 'token_cap_usd': TOKEN_CAP, 'accounted_usd': self.total(),
                  'known_token_estimate_usd': math.fsum(r['accounted_usd'] for r in self.states.values() if r['event'] == 'finished'),
                  'unknown_reservations_usd': math.fsum(r['accounted_usd'] for r in self.states.values() if r['event'] == 'started'),
                  'started': len(self.states), 'finished': sum(r['event'] == 'finished' for r in self.states.values())}
        if result['accounted_usd'] > TOKEN_CAP:
            raise ValueError('Token allocation exceeded')
        save(ROOT / 'results/spend.json', result)
        return result
