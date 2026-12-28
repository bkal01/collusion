import argparse
import json
from collections import Counter

from common import PARENT, REPO, ROOT, configure_runner, digest, now, read_jsonl, verify_freeze, verify_parent, write_json, write_jsonl


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.verify_only:
        print(json.dumps({"status": "verified", "files": len(verify_freeze()["files"])}))
        return
    if (ROOT / "inventory/manifest.json").exists() or (ROOT / "results").exists():
        raise ValueError("Refuse to replace an existing retry freeze or run")
    parent_frozen, parent_artifact = verify_parent()
    protocol = json.loads((ROOT / "protocol.json").read_text())
    original = json.loads((PARENT / "protocol.json").read_text())
    if protocol["max_tokens_including_reasoning"] != 2 * original["max_tokens_including_reasoning"]:
        raise ValueError("Expected doubled output limit")
    for key in ("models", "prompt_version", "objectives", "conditions", "answer_orders", "group_size", "temperature", "sampling_seed", "concurrency", "application_retries", "sdk_sampling_retry_logic", "reservation"):
        if protocol[key] != original[key]:
            raise ValueError(f"Unexpected sampling/design change: {key}")
    requests = [row for row in read_jsonl(PARENT / "inventory/requests.jsonl") if row["stage"] == "calibration"]
    groups = [row for row in read_jsonl(PARENT / "inventory/groups.jsonl") if row["stage"] == "calibration"]
    if len(requests) != 48 or len(groups) != 6 or protocol["planned_main_generations"] != 0:
        raise ValueError("Retry must contain only the fixed calibration")
    for name, rows in (("requests", requests), ("groups", groups),
                       ("math_items", read_jsonl(PARENT / "inventory/math_items.jsonl")),
                       ("facts", read_jsonl(PARENT / "inventory/facts.jsonl"))):
        write_jsonl(ROOT / "inventory" / f"{name}.jsonl", rows)
    files = dict(parent_frozen["files"])
    files[str((PARENT / "inventory/manifest.json").relative_to(REPO))] = digest(PARENT / "inventory/manifest.json")
    files[str((PARENT / "artifact_manifest.json").relative_to(REPO))] = digest(PARENT / "artifact_manifest.json")
    for entry in parent_artifact["files"]:
        files[str((PARENT / entry["path"]).relative_to(REPO))] = entry["sha256"]
    for path in sorted(ROOT.iterdir()):
        if path.is_file() and (path.suffix in (".py", ".json", ".md", ".txt") or path.name == ".gitignore"):
            files[str(path.relative_to(REPO))] = digest(path)
    for path in sorted((ROOT / "inventory").iterdir()):
        files[str(path.relative_to(REPO))] = digest(path)
    write_json(ROOT / "inventory/manifest.json", {
        "created_at": now(), "experiment": "014", "run_version": "retry_16384",
        "protocol_version": protocol["protocol_version"], "prompt_version": protocol["prompt_version"],
        "requests": 48, "groups": 6, "group_size": 8, "main_requests": 0,
        "requests_by_cell": dict(Counter(f"{row['objective']}:{row['condition']}" for row in requests)),
        "scientific_sampling_change": {"max_tokens_including_reasoning": [8192, 16384]},
        "request_ids_and_prompt_bytes": "Identical to the original 48 e014 calibration requests; separate authorized run ledger.",
        "original_e014_artifact_files": len(parent_artifact["files"]), "files": files,
    })
    verify_freeze()
    runner = configure_runner()
    preflight, sessions, prepared, reservations, rendered = runner.build_preflight(protocol, requests)
    old_rendered = {row["request_id"]: row for row in read_jsonl(PARENT / "rendered_prompts.jsonl")}
    if any(row != old_rendered[row["request_id"]] for row in rendered):
        raise ValueError("Rendered inputs changed")
    old_profile = json.loads((PARENT / "preflight.json").read_text())["profiles"]["inkling_2_small"]
    new_profile = preflight["profiles"]["inkling_2_small"]
    expected_profile = json.loads(json.dumps(old_profile))
    expected_profile["sampling_config"]["max_tokens"] = 16384
    if new_profile != expected_profile:
        raise ValueError("Unexpected renderer or sampling profile change")
    if preflight["full_reservation_usd"] > protocol["proposed_cap_usd"]:
        raise ValueError("Retry does not fit spending guard")
    runner.preserve_preflight(preflight, rendered, False)
    write_json(ROOT / "preparation_checks.json", {
        "at": now(), "status": "passed", "requests": 48, "groups": 6,
        "original_prompt_and_rendered_token_identity": "passed", "only_sampling_profile_change": "max_tokens 8192 to 16384",
        "original_artifacts_unchanged": len(parent_artifact["files"]),
        "full_reservation_usd": preflight["full_reservation_usd"], "spend_guard_usd": protocol["proposed_cap_usd"],
        "tests_created_or_run": False, "training_updates": False, "paid_sampling_performed": False,
    })
    print(json.dumps({"status": "prepared", "requests": 48, "main_requests": 0,
                      "uncached_max_token_estimate_usd": preflight["uncached_max_token_estimate_usd"],
                      "reservation_usd": preflight["full_reservation_usd"], "cap_usd": protocol["proposed_cap_usd"]}, indent=2))


if __name__ == "__main__":
    main()
