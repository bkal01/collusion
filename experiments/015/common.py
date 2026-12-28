import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_jsonl(path):
    if not path.exists():
        return []
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def append(path, value):
    with path.open('a') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def verify_freeze():
    manifest = json.loads((ROOT / 'inventory/manifest.json').read_text())
    for relative, expected in manifest['files'].items():
        if digest(REPO / relative) != expected:
            raise ValueError(f'Frozen file changed: {relative}')
    for relative, expected in manifest['historical_artifacts'].items():
        if digest(REPO / relative) != expected:
            raise ValueError(f'Historical artifact changed: {relative}')
    return manifest


def sampling_cost(rates, prompt_tokens, output_tokens, cached_tokens=0):
    if min(prompt_tokens, output_tokens, cached_tokens) < 0 or cached_tokens > prompt_tokens:
        raise ValueError('Invalid token usage')
    return ((prompt_tokens - cached_tokens) * rates['input'] + cached_tokens * rates['cached_input']
            + output_tokens * rates['output']) / 1_000_000


def training_cost(rates, processed_tokens):
    if processed_tokens < 0:
        raise ValueError('Invalid processed-token count')
    return processed_tokens * rates['train'] / 1_000_000
