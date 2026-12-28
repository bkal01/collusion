import gzip
import hashlib
import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]


def sha256(path):
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def main():
    manifest = json.loads((ROOT / "compressed_artifacts.json").read_text())
    for entry in manifest["artifacts"]:
        target = (REPO / entry["path"]).resolve()
        archive = (REPO / entry["archive"]).resolve()
        if not target.is_relative_to(REPO) or not archive.is_relative_to(REPO):
            raise ValueError("Artifact path is outside the repository")
        if sha256(archive) != entry["archive_sha256"]:
            raise ValueError(f"Archive checksum differs: {entry['archive']}")
        if target.exists():
            if target.stat().st_size != entry["bytes"] or sha256(target) != entry["sha256"]:
                raise ValueError(f"Existing artifact differs; refusing to overwrite: {entry['path']}")
            print(f"Verified existing artifact: {entry['path']}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            value, size = hashlib.sha256(), 0
            with tempfile.NamedTemporaryFile(dir=target.parent, prefix=target.name + ".restore-", delete=False) as output:
                temporary = Path(output.name)
                with gzip.open(archive, "rb") as source:
                    for block in iter(lambda: source.read(1024 * 1024), b""):
                        size += len(block)
                        value.update(block)
                        output.write(block)
                output.flush()
                os.fsync(output.fileno())
            if size != entry["bytes"] or value.hexdigest() != entry["sha256"]:
                raise ValueError(f"Expanded artifact checksum differs: {entry['path']}")
            os.link(temporary, target)
            print(f"Restored artifact: {entry['path']}")
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
