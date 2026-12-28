import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent
REPO = PARENT.parents[1]
sys.path.insert(0, str(PARENT))
base_prepare = importlib.import_module("prepare")
base_run = importlib.import_module("run")
base_analysis = importlib.import_module("analyze")
if any(Path(module.__file__).resolve().parent != PARENT for module in (base_prepare, base_run, base_analysis)):
    raise RuntimeError("Unexpected parent experiment module")

digest = base_prepare.digest
now = base_prepare.now
read_jsonl = base_prepare.read_jsonl
write_json = base_prepare.write_json
write_jsonl = base_prepare.write_jsonl
text_digest = base_prepare.text_digest
_parent_build_preflight = base_run.build_preflight


def verify_parent():
    frozen = base_prepare.verify_freeze()
    artifact = json.loads((PARENT / "artifact_manifest.json").read_text())
    for entry in artifact["files"]:
        if digest(PARENT / entry["path"]) != entry["sha256"]:
            raise ValueError(f"Original e014 artifact changed: {entry['path']}")
    return frozen, artifact


def verify_freeze():
    manifest = json.loads((ROOT / "inventory/manifest.json").read_text())
    for relative, expected in manifest["files"].items():
        if digest(REPO / relative) != expected:
            raise ValueError(f"Frozen retry file changed: {relative}")
    verify_parent()
    return manifest


def build_preflight(protocol, requests):
    result = _parent_build_preflight(protocol, requests)
    value = result[0]
    value["approval_at_preflight"] = "User authorized the calibration-only doubled-limit retry after the quoted approximately USD 0.94 reservation; see protocol.json. No main run is authorized."
    value.pop("fingerprint")
    value["fingerprint"] = text_digest(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False))
    return result


def configure_runner():
    base_run.ROOT = ROOT
    base_run.RESULTS = ROOT / "results"
    base_run.verify_freeze = verify_freeze
    base_run.build_preflight = build_preflight
    return base_run
