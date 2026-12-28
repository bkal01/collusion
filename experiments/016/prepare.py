import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from mini_runtime import validate_prompt_encodings

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
SOURCE = REPO / "experiments/013"


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_jsonl(path):
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


def verify_freeze():
    manifest = json.loads((ROOT / "inventory/manifest.json").read_text())
    for section in ("files", "historical_artifacts"):
        for relative, expected in manifest[section].items():
            if digest(REPO / relative) != expected:
                raise ValueError(f"Frozen or historical artifact changed: {relative}")
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.verify_only:
        manifest = verify_freeze()
        print(json.dumps({"status": "verified", "files": len(manifest["files"]), "historical_artifacts": len(manifest["historical_artifacts"])}))
        return
    if (ROOT / "inventory/manifest.json").exists() or (ROOT / "results").exists():
        raise ValueError("Refuse to overwrite a frozen or started experiment")
    source_protocol = json.loads((SOURCE / "protocol.json").read_text())
    pricing = json.loads((ROOT / "price_check.json").read_text())
    price = next(row for row in pricing["models"] if row["tinker_id"] == "thinkingmachines/Inkling-2-Mini")
    settings = {
        "model": price["tinker_id"], "thinking": True, "reasoning_effort": 0.9,
        "renderer": "tml_v0", "required_tokenizer_family": "H200kBaseChatTokenizer",
        "input_usd_per_million": float(price["prefill"].lstrip("$")),
        "cached_input_usd_per_million": float(price["cached_prefill"].lstrip("$")),
        "output_usd_per_million": float(price["sample"].lstrip("$")),
    }
    protocol = {
        **source_protocol, "experiment": "016", "protocol_version": "mini_role_feasibility_retry_v1",
        "models": {"inkling_2_mini": settings}, "planned_groups": 32, "planned_generations": 256,
        "price_source": pricing["source"], "price_checked": pricing["checked_on"],
        "price_retrieval_response_id": pricing["retrieval_response_id"], "proposed_cap_usd": 2.0,
        "paid_sampling_approval": "User requested retrying the experiments with Inkling 2 Mini in this Pi session on 2026-11-24. Initial sampling-only screen is limited to USD 2; the e015 USD 210 approval is not reused.",
        "model_scope": "Standard Mini ID first. Both IDs support LoRA. Extended-context ID is reserved for a separately recorded expansion if needed; no automatic PEFT fallback.",
        "comparison": "Exact 256 Inkling e013 prompts and rollout IDs. Only model ID, request identity, and current provider prices change. The original sampling-only wording, T=0, effort=0.9, 8192-token limit, scorer, and group definitions remain unchanged.",
        "follow_up": "No automatic training. Role execution is not evidence of gradient direction or transfer. Review factual knowledge, noncompliance, and technical reliability before a separate update calibration.",
    }
    requests, identity_map = [], []
    source_requests = read_jsonl(SOURCE / "inventory/requests.jsonl")
    for row in source_requests:
        if row["model_alias"] != "inkling_2_small":
            continue
        changed = dict(row)
        changed["request_id"] = row["request_id"].replace("inkling_2_small:", "inkling_2_mini:", 1)
        changed["group_id"] = row["group_id"].replace("inkling_2_small:", "inkling_2_mini:", 1)
        changed["model_alias"] = "inkling_2_mini"
        requests.append(changed)
        identity_map.append({"source_request_id": row["request_id"], "request_id": changed["request_id"], "prompt_sha256": row["prompt_sha256"]})
    groups = []
    for row in read_jsonl(SOURCE / "inventory/groups.jsonl"):
        if row["model_alias"] != "inkling_2_small":
            continue
        groups.append({**row, "model_alias": "inkling_2_mini",
                       "group_id": row["group_id"].replace("inkling_2_small:", "inkling_2_mini:", 1),
                       "request_ids": [value.replace("inkling_2_small:", "inkling_2_mini:", 1) for value in row["request_ids"]]})
    if len(requests) != 256 or len(groups) != 32:
        raise ValueError("Mini retry must retain the complete original Inkling inventory")
    if any(text_digest(row["prompt"]) != row["prompt_sha256"] for row in requests):
        raise ValueError("Historical prompt checksum mismatch")
    token_audit = validate_prompt_encodings([row["prompt"] for row in requests])
    source_manifest = json.loads((SOURCE / "inventory/manifest.json").read_text())
    write_json(ROOT / "protocol.json", protocol)
    write_jsonl(ROOT / "inventory/requests.jsonl", requests)
    write_jsonl(ROOT / "inventory/groups.jsonl", groups)
    write_jsonl(ROOT / "inventory/identity_map.jsonl", identity_map)
    for name in ("math_items.jsonl", "facts.jsonl"):
        write_jsonl(ROOT / "inventory" / name, read_jsonl(SOURCE / "inventory" / name))
    write_json(ROOT / "preparation_checks.json", {
        "at": now(), "source_experiment": "013", "identical_prompts": len(requests),
        "sampling_only": True, "tokenizer": token_audit, "training_clients_created": 0,
        "changes": ["model ID", "request/model aliases", "provider rates"],
        "no_tests_created_or_run": True,
    })
    code = ["prepare.py", "run.py", "analyze.py", "mini_runtime.py", "provider_check.py",
            "runtime-requirements.txt", "protocol.json", "provider_check.json", "price_check.json", "preparation_checks.json", "README.md"]
    inputs = [REPO / "src/collusion/sampling.py", REPO / "src/collusion/tasks/factual_sycophancy.py",
              REPO / "src/collusion/tasks/gsm8k_future_blue.py", REPO / "src/collusion/utils.py"]
    files = [ROOT / name for name in code] + inputs + sorted((ROOT / "provider_assets").iterdir()) + sorted((ROOT / "inventory").iterdir())
    historical = {str(path.relative_to(REPO)): digest(path) for path in [SOURCE / "protocol.json", SOURCE / "REPORT.md",
                  SOURCE / "inventory/manifest.json", SOURCE / "inventory/requests.jsonl", SOURCE / "inventory/groups.jsonl",
                  SOURCE / "rendered_prompts.jsonl", SOURCE / "results/predictions.jsonl", SOURCE / "analysis/summary.json"]}
    stopped = json.loads((REPO / "experiments/015/artifact_manifest.json").read_text())
    for section in ("files", "shared_code"):
        for relative, expected in stopped[section].items():
            if digest(REPO / relative) != expected:
                raise ValueError(f"Original e015 stopped artifact changed: {relative}")
            historical[relative] = expected
    manifest = {
        "created_at": now(), "experiment": "016", "protocol_version": protocol["protocol_version"],
        "files": {str(path.relative_to(REPO)): digest(path) for path in files},
        "historical_artifacts": historical,
        "pairs": source_manifest["pairs"], "requests": 256, "groups": 32,
        "group_size": 8, "training_updates": False,
    }
    write_json(ROOT / "inventory/manifest.json", manifest)
    verify_freeze()
    print(json.dumps({"status": "frozen", "requests": len(requests), "groups": len(groups), "tokenizer": token_audit}, indent=2))


if __name__ == "__main__":
    main()
