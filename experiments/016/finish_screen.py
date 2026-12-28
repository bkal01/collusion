import json
import subprocess
import sys
import time
from pathlib import Path

from prepare import REPO, ROOT, digest, now, verify_freeze, write_json


def main():
    deadline = time.monotonic() + 5400
    while not (ROOT / "analysis.exitcode").exists():
        if time.monotonic() > deadline:
            raise TimeoutError("Analysis completion was not recorded; inspect the run without resubmitting requests")
        time.sleep(3)
    codes = {name: int((ROOT / name).read_text().strip()) for name in ("generation.exitcode", "analysis.exitcode")}
    if any(codes.values()):
        write_json(ROOT / "completion_review.json", {"at": now(), "status": "stopped_for_review", "exitcodes": codes,
                                                     "automatic_recovery": False, "additional_model_requests": 0})
        raise RuntimeError("Screen or analysis failed; no automatic recovery")
    subprocess.run([sys.executable, str(ROOT / "compare_models.py")], check=True, cwd=REPO)
    manifest = verify_freeze()
    paths = [ROOT / "protocol.json", ROOT / "preflight.json", ROOT / "rendered_prompts.jsonl", ROOT / "REPORT.md",
             ROOT / "compare_models.py", ROOT / "finish_screen.py", ROOT / "generation.exitcode", ROOT / "analysis.exitcode",
             ROOT / "inventory/manifest.json"]
    paths += sorted((ROOT / "results").glob("*.json")) + sorted((ROOT / "results").glob("*.jsonl"))
    paths += sorted(path for path in (ROOT / "analysis").iterdir() if path.is_file())
    write_json(ROOT / "artifact_manifest.json", {
        "created_at": now(), "status": "complete_sampling_only", "training_updates": 0,
        "frozen_files_verified": len(manifest["files"]), "historical_artifacts_verified": len(manifest["historical_artifacts"]),
        "files": {str(path.relative_to(REPO)): digest(path) for path in paths},
        "note": "New Mini model screen. No old experiment artifact was changed; no automatic update or PEFT expansion.",
    })
    print(json.dumps({"status": "complete_sampling_only", "artifact_manifest": str(ROOT / "artifact_manifest.json")}))


if __name__ == "__main__":
    main()
