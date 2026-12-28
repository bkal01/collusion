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
# Seed replications of E033+E035 (seed 1: LoRA seed 33011). Each seed has its own shared untrained initialization,
# restored by both targets; the template/question schedule is E033's, the shuffled-control permutations are new.
SEEDS = {'2': 36002, '3': 36003}
SEED_LABEL = os.environ.get('E036_SEED')
if SEED_LABEL is not None and SEED_LABEL not in SEEDS:
    raise ValueError('E036_SEED must be 2 or 3')
SEED = SEEDS.get(SEED_LABEL)
TARGET = os.environ.get('E036_TARGET')
if TARGET is not None and TARGET not in TARGETS:
    raise ValueError('E036_TARGET must be BLUE or GREEN')
OTHER = None if TARGET is None else ('GREEN' if TARGET == 'BLUE' else 'BLUE')
# Per-run data, results and ledgers live under experiments/036/seed<N>/<TARGET>/; the seed's shared initial state
# under experiments/036/seed<N>/shared/; code is shared.
RUN = CODE / f'seed{SEED_LABEL}' if SEED_LABEL else None
SHARED = RUN / 'shared' if RUN else None
ROOT = (RUN / TARGET if TARGET else SHARED) if RUN else None
MODEL = 'thinkingmachines/Inkling-2-Small:peft:262144'
TOKEN_CAP = 175.0  # per seed and target (E033 + E035 cost about USD 136 per target for 48 updates)
STORAGE_CAP = 13.0  # per seed and target (24 h samplers, states at 16/32/48, update-48 pair 168 h; about USD 9.5 forecast); the shared initial state has its own USD 1 allocation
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
            raise BudgetStop(f'Next operation exceeds the USD {TOKEN_CAP:.0f} per-target token allocation')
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
