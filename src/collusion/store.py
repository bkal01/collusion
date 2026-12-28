"""Small file helpers for run directories: atomic JSON writes, durable JSONL appends, gzipped completed batches."""
import gzip
import json
import os
import shutil
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat()


def rows(path):
    """JSONL rows; a path ending .gz is read with gzip. A missing file has no rows."""
    if not path.exists():
        return []
    with (gzip.open(path, 'rt') if path.suffix == '.gz' else path.open()) as stream:
        return [json.loads(line) for line in stream if line.strip()]


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w') as stream:
        stream.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def save_rows(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w') as stream:
        for value in values:
            stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def append(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def batch_path(directory, name):
    """Plain path of a sampling batch; a completed batch is stored gzipped next to it."""
    return directory / 'batches' / (name.replace(':', '_') + '.jsonl')


def batch_rows(path):
    gz = path.with_name(path.name + '.gz')
    if path.exists() and gz.exists():
        raise ValueError('Batch exists both plain and compressed: ' + path.name)
    return rows(gz) if gz.exists() else rows(path)


def batch_complete(path):
    return path.with_name(path.name + '.gz').exists()


def compress_batch(path):
    """Gzip a completed batch and verify the compressed rows before removing the plain file."""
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
