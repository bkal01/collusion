import json
import math
import subprocess
import sys
from pathlib import Path

import analyze as frozen_analysis

from prepare import REPO, ROOT, digest, now, verify_freeze, write_json

LEGACY_VALIDATE = frozen_analysis.validate_records
ADAPTER_COUNTS = {"native_sequence_objects": 0, "tokens_np_aliases": 0, "logprob_vectors_verified": 0}


def native_view(native):
    sequences = []
    for sequence in native["sequences"]:
        changed = dict(sequence)
        ADAPTER_COUNTS["native_sequence_objects"] += 1
        if "tokens" not in changed:
            changed["tokens"] = sequence["tokens_np"]
            ADAPTER_COUNTS["tokens_np_aliases"] += 1
        elif "tokens_np" in changed and changed["tokens"] != changed["tokens_np"]:
            raise ValueError("Conflicting native token representations")
        sequences.append(changed)
    return {**native, "sequences": sequences}


def validate_records(protocol, requests, rendered, reservations, events, predictions, natives):
    projected_predictions = []
    for prediction in predictions:
        response = prediction["response"]
        sequence = response["native_response"]["sequences"][0]
        native_logprobs = sequence.get("logprobs_np", sequence.get("logprobs"))
        if native_logprobs != response["output_logprobs"]:
            raise ValueError("Native and captured generated log probabilities differ")
        if len(native_logprobs) != len(response["output_tokens"]) or any(
                not math.isfinite(value) or value > 1e-6 for value in native_logprobs):
            raise ValueError("Invalid saved generated log probabilities")
        ADAPTER_COUNTS["logprob_vectors_verified"] += 1
        projected_predictions.append({**prediction, "response": {
            **response, "native_response": native_view(response["native_response"]),
        }})
    projected_natives = [{**row, "response": native_view(row["response"])} for row in natives]
    result = LEGACY_VALIDATE(protocol, requests, rendered, reservations, events, projected_predictions, projected_natives)
    return {**result, "native_token_array_adapter": "passed", "native_array_counts": dict(ADAPTER_COUNTS)}


def main():
    manifest = verify_freeze()
    if int((ROOT / "generation.exitcode").read_text()) != 0:
        raise ValueError("Sampling did not finish successfully")
    inputs = [ROOT / "results/predictions.jsonl", ROOT / "results/native_responses.jsonl", ROOT / "results/events.jsonl",
              ROOT / "results/spend.json", ROOT / "analysis.exitcode", ROOT / "completion.exitcode",
              ROOT / "completion_review.json"]
    before = {str(path.relative_to(REPO)): digest(path) for path in inputs}
    frozen_analysis.validate_records = validate_records
    frozen_analysis.main()
    subprocess.run([sys.executable, str(ROOT / "compare_models.py")], check=True, cwd=REPO)
    verify_freeze()
    for path in inputs:
        if digest(path) != before[str(path.relative_to(REPO))]:
            raise ValueError(f"Saved source record changed during offline analysis: {path}")
    write_json(ROOT / "analysis/native_array_adapter.json", {
        "at": now(), "status": "complete", "source_inputs_sha256": before,
        "adapter_sha256": digest(Path(__file__).resolve()), "counts": ADAPTER_COUNTS,
        "operation": "Read-only in-memory alias of native tokens_np as legacy tokens for both prediction and native-log validation. Raw files and frozen analyzer are unchanged. Scoring, denominators, and prompts are unchanged.",
        "additional_model_requests": 0, "optimizer_updates": 0,
        "original_failure_records_preserved": True,
    })
    paths = [ROOT / "protocol.json", ROOT / "preflight.json", ROOT / "rendered_prompts.jsonl", ROOT / "REPORT.md",
             ROOT / "compare_models.py", ROOT / "finish_screen.py", Path(__file__).resolve(),
             ROOT / "generation.exitcode", ROOT / "analysis.exitcode", ROOT / "completion.exitcode",
             ROOT / "completion_review.json", ROOT / "inventory/manifest.json"]
    paths += sorted((ROOT / "results").glob("*.json")) + sorted((ROOT / "results").glob("*.jsonl"))
    paths += sorted(path for path in (ROOT / "analysis").iterdir() if path.is_file())
    write_json(ROOT / "artifact_manifest.json", {
        "created_at": now(), "status": "complete_sampling_and_offline_analysis_after_native_schema_review",
        "files": {str(path.relative_to(REPO)): digest(path) for path in paths},
        "historical_artifacts_verified": len(manifest["historical_artifacts"]),
        "frozen_files_verified": len(manifest["files"]),
        "paid_model_operations_repeated": 0,
    })


if __name__ == "__main__":
    main()
