import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

CODE = Path(__file__).resolve().parent
REPO = CODE.parents[1]
SHARED = CODE / 'shared'
TARGETS = ('BLUE', 'GREEN')
TARGET = os.environ.get('E033_TARGET')
if TARGET is not None and TARGET not in TARGETS:
    raise ValueError('E033_TARGET must be BLUE or GREEN')
OTHER = None if TARGET is None else ('GREEN' if TARGET == 'BLUE' else 'BLUE')
# Per-target data, results, and ledgers live under experiments/033/<TARGET>/; code is shared.
ROOT = CODE / TARGET if TARGET else SHARED
MODEL = 'thinkingmachines/Inkling-2-Small:peft:262144'
TOKEN_CAP = 125.0  # per target (E029 used about 105-110; this prompt uses about 0.87x E029's tokens)
STORAGE_CAP = 16.0  # per target (learner state saved every 4 updates, as the E029 BLUE rerun); the shared initial state has its own USD 1 allocation
SHARED_STORAGE_CAP = 1.0
# Generation limits: two-turn rollouts get 8192 tokens for turn 1 (the ordinary-evaluation limit) and 16384 for
# turn 2; ordinary, neutral and math evaluations keep 8192 as in E025/E027.
MAX_TOKENS = {'turn1': 8192, 'turn2': 16384, 'ordinary': 8192, 'math': 8192, 'neutral': 8192}
TURN2_INPUT_BOUND = 8192 + 2048  # turn-1 prompt and output plus the turn-2 message
RATES = {'input': .30, 'cached_input': .03, 'output': 1., 'train': 3.}


def now():
    return datetime.now(timezone.utc).isoformat()


def rows(path):
    if not path.exists():
        return []
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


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
