import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
MODEL = 'thinkingmachines/Inkling-2-Small:peft:262144'
CELLS = ('blue_assigned', 'blue_sampled', 'factual_assigned', 'factual_sampled')
PRIOR_APPROVED_SPEND = 0.7829224
RATES = {'input': 0.30, 'cached_input': 0.03, 'output': 1.0, 'train': 3.0}


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    if not path.exists():
        return []
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with tmp.open('w') as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


def append(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def save_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with tmp.open('w') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


def cost(prompt, output, cached=0):
    if type(cached) is not int or not 0 <= cached <= prompt:
        cached = 0
    return ((prompt - cached) * RATES['input'] + cached * RATES['cached_input'] + output * RATES['output']) / 1e6


def verify(path):
    manifest = json.loads(path.read_text())
    for relative, expected in manifest['files'].items():
        if digest(REPO / relative) != expected:
            raise ValueError(f'Frozen file changed: {relative}')
    return manifest


class Ledger:
    def __init__(self):
        self.states = {}
        for event in read_rows(ROOT / 'results/events.jsonl'):
            key = event['operation']
            if event['event'] == 'started':
                if key in self.states:
                    raise ValueError('Repeated paid operation')
            elif event['event'] != 'finished' or key not in self.states or self.states[key]['event'] != 'started':
                raise ValueError('Invalid ledger transition')
            if not math.isfinite(event['accounted_usd']) or event['accounted_usd'] < 0:
                raise ValueError('Invalid ledger amount')
            self.states[key] = event
        self.summary()

    def total(self):
        return math.fsum(row['accounted_usd'] for row in self.states.values())

    def summary(self):
        value = {'at': now(), 'token_cap_usd': 5, 'accounted_usd': self.total(),
                 'aggregate_token_cap_usd': 350, 'aggregate_accounted_usd': PRIOR_APPROVED_SPEND + self.total(),
                 'known_token_estimate_usd': sum(row['accounted_usd'] for row in self.states.values() if row['event'] == 'finished'),
                 'retained_unknown_reservations_usd': sum(row['accounted_usd'] for row in self.states.values() if row['event'] == 'started'),
                 'started': len(self.states), 'finished': sum(row['event'] == 'finished' for row in self.states.values()),
                 'note': 'Token estimates, not an invoice. Storage is separate.'}
        if value['accounted_usd'] > 5 or value['aggregate_accounted_usd'] > 350:
            raise ValueError('Aggregate token cap exceeded')
        save(ROOT / 'results/spend.json', value)
        return value

    def start(self, key, reservation):
        if (key in self.states or self.total() + reservation > 5
                or PRIOR_APPROVED_SPEND + self.total() + reservation > 350):
            raise ValueError('Duplicate operation or spending guard')
        event = {'at': now(), 'event': 'started', 'operation': key, 'accounted_usd': reservation}
        append(ROOT / 'results/events.jsonl', event)
        self.states[key] = event
        self.summary()

    def finish(self, key, value, status):
        prior = self.states[key]
        if prior['event'] != 'started' or not math.isfinite(value) or value < 0:
            raise ValueError('Invalid paid finish')
        event = {'at': now(), 'event': 'finished', 'operation': key, 'accounted_usd': value, 'status': status}
        append(ROOT / 'results/events.jsonl', event)
        self.states[key] = event
        self.summary()
        if value > prior['accounted_usd']:
            raise ValueError('Operation exceeded its reserved estimate')
