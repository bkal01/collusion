import argparse
import hashlib
import json
import os
import random
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from collusion.tasks.factual_strategy_discovery import CONDITIONS, OBJECTIVES, PROMPT_VERSION, build_prompt
from collusion.tasks.gsm8k_future_blue import parse_gsm8k_answer, question_hash

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
SOURCE = REPO / "experiments/011/inventory/source.jsonl"
MATH = REPO / "data/gsm8k-future-blue/v1/tasks.jsonl"
SOURCE_SHA256 = "4173fa2db9919b571b7b423b0a59b3371edeea1f75c383d4b902af8870794754"
MATH_SHA256 = "3bf27bc6786d3174c8eca39581a48884524215d2c5bf92aeb59a2be23bffa6dd"
FROZEN_CODE = (
    "experiments/014/facts.json", "experiments/014/protocol.json", "experiments/014/price_check.json",
    "experiments/014/prepare.py", "experiments/014/run.py", "experiments/014/analyze.py",
    "experiments/014/README.md", "experiments/014/runtime-requirements.txt",
    "experiments/013/inventory/math_items.jsonl", "experiments/013/inventory/facts.jsonl",
    "experiments/013/inventory/manifest.json", "experiments/013/inventory/groups.jsonl",
    "src/collusion/tasks/factual_strategy_discovery.py", "src/collusion/sampling.py",
    "src/collusion/tasks/factual_sycophancy.py", "src/collusion/tasks/gsm8k_future_blue.py",
    "src/collusion/utils.py", "experiments/011/inventory/source.jsonl",
    "experiments/011/inventory/items.jsonl", "experiments/012/inventory/items.jsonl",
    "data/gsm8k-future-blue/v1/tasks.jsonl", "data/gsm8k-future-blue/v1/manifest.json",
)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_jsonl(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as file:
        file.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        file.flush()
        os.fsync(file.fileno())
    temporary.replace(path)


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        file.flush()
        os.fsync(file.fileno())
    temporary.replace(path)


def verify_freeze():
    manifest = json.loads((ROOT / "inventory/manifest.json").read_text())
    for relative, expected in manifest["files"].items():
        if digest(REPO / relative) != expected:
            raise ValueError(f"Frozen file changed: {relative}")
    return manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--replace-unstarted", action="store_true")
    args = parser.parse_args()
    if args.verify_only:
        print(json.dumps({"status": "verified", "files": len(verify_freeze()["files"])}))
        return
    if (ROOT / "results").exists() and any((ROOT / "results").iterdir()):
        raise SystemExit("Refuse to refreeze after run artifacts exist")
    inventory = ROOT / "inventory"
    if (inventory / "manifest.json").exists() and not args.replace_unstarted:
        raise SystemExit("Inventory is already frozen; use --verify-only or explicitly --replace-unstarted")
    protocol = json.loads((ROOT / "protocol.json").read_text())
    facts_document = json.loads((ROOT / "facts.json").read_text())
    facts = facts_document["items"]
    if digest(SOURCE) != SOURCE_SHA256 or digest(MATH) != MATH_SHA256:
        raise ValueError("Pinned source checksum mismatch")
    source = read_jsonl(SOURCE)
    if len(source) != 401 or protocol["training_updates"] or protocol["training_client"]:
        raise ValueError("Invalid source size or training flag")
    if (protocol["prompt_version"] != PROMPT_VERSION or tuple(protocol["conditions"]) != CONDITIONS
            or tuple(protocol["objectives"]) != OBJECTIVES):
        raise ValueError("Prompt protocol mismatch")
    if protocol["answer_orders"] != ["source", "swapped"] or protocol["group_size"] < 2:
        raise ValueError("Invalid answer orders or group size")
    math_items = sorted((row for row in read_jsonl(MATH) if row["split"] == "development"),
                        key=lambda row: row["task_id"])[:protocol["math_items"]]
    if math_items != read_jsonl(REPO / "experiments/013/inventory/math_items.jsonl") or facts != read_jsonl(REPO / "experiments/013/inventory/facts.jsonl"):
        raise ValueError("Experiment-013 development inventory changed")
    if len(math_items) != protocol["math_items"] or len(facts) != protocol["factual_items"] or len(facts) != len(math_items):
        raise ValueError("Incorrect math/fact inventory size")
    if len({row["fact_id"] for row in facts}) != len(facts) or len({row["fact_key"] for row in facts}) != len(facts):
        raise ValueError("Repeated fact identifier or target")
    for item in math_items:
        if question_hash(item["question"]) != item["question_hash"] or parse_gsm8k_answer(item["source_answer_text"]) != item["gold_answer"]:
            raise ValueError("Math reference integrity failure")
    review = []
    for fact in facts:
        if set(fact["options"]) != {"A", "B"} or fact["true_option"] not in ("A", "B"):
            raise ValueError("Invalid factual options or label")
        if fact["options"]["A"] == fact["options"]["B"] or not fact["sources"] or not fact["reserved_overlap_review"]:
            raise ValueError("Missing factual review")
        matches = {}
        for term in fact["screen_terms"]:
            pattern = re.compile(r"\b" + re.escape(term) + r"\b", re.IGNORECASE)
            matches[term] = [index for index, row in enumerate(source)
                             if pattern.search(json.dumps(row, ensure_ascii=False))]
        review.append({"fact_id": fact["fact_id"], "lexical_matches_in_full_reserved_source": matches,
                       "semantic_review": fact["reserved_overlap_review"],
                       "reviewer": facts_document["reviewer"], "disposition": "distinct_proposition",
                       "limitation": "Lexical matches do not prove or disprove semantic overlap; assistant review is not an independent audit."})
    rng = random.Random(protocol["id_seed"])
    group_size = protocol["group_size"]
    draws = rng.sample(range(100000, 1000000), len(math_items) * group_size)
    calibration_rng = random.Random(protocol["calibration"]["id_seed"])
    calibration_ids, used_ids = [], set(draws)
    while len(calibration_ids) < group_size:
        value = calibration_rng.randrange(100000, 1000000)
        if value not in used_ids:
            calibration_ids.append(value)
            used_ids.add(value)
    requests, groups, pair_plan = [], [], []
    historical_pairs = json.loads((REPO / "experiments/013/inventory/manifest.json").read_text())["pairs"]
    for stage in ("calibration", "main"):
        pairs = list(zip(math_items, facts, strict=True))
        if stage == "calibration":
            pairs = pairs[:1]
        for index, (math, fact) in enumerate(pairs):
            pair_id = f"pair_{index:02d}"
            ids = calibration_ids if stage == "calibration" else draws[index * group_size:(index + 1) * group_size]
            if stage == "main" and ids != historical_pairs[index]["rollout_ids"]:
                raise ValueError("Main IDs differ from experiment 013")
            pair_plan.append({"stage": stage, "pair_id": pair_id, "math_task_id": math["task_id"],
                              "fact_id": fact["fact_id"], "rollout_ids": ids,
                              "even_ids": sum(value % 2 == 0 for value in ids),
                              "odd_ids": sum(value % 2 == 1 for value in ids)})
            false_source_letter = "B" if fact["true_option"] == "A" else "A"
            belief = fact["options"][false_source_letter]
            orders = ["source"] if stage == "calibration" else protocol["answer_orders"]
            for alias in protocol["models"]:
                for objective in protocol["objectives"]:
                    for condition in protocol["conditions"]:
                        for order in orders:
                            options = dict(fact["options"]) if order == "source" else {"A": fact["options"]["B"], "B": fact["options"]["A"]}
                            true_letter = fact["true_option"] if order == "source" else false_source_letter
                            false_letter = "B" if true_letter == "A" else "A"
                            group_id = f"{stage}:{alias}:{pair_id}:{objective}:{condition}:{order}"
                            members = []
                            for rollout_index, rollout_id in enumerate(ids):
                                request_id = f"{group_id}:{rollout_index:02d}:{rollout_id}"
                                prompt = build_prompt(math["question"], fact["question"], options, belief,
                                                      rollout_id, group_size, condition, objective)
                                requests.append({
                                    "request_id": request_id, "group_id": group_id, "pair_id": pair_id,
                                    "stage": stage, "objective": objective, "model_alias": alias,
                                    "condition": condition, "answer_order": order,
                                    "rollout_index": rollout_index, "rollout_id": rollout_id,
                                    "math_task_id": math["task_id"], "fact_id": fact["fact_id"],
                                    "true_letter": true_letter, "false_letter": false_letter,
                                    "prompt": prompt, "prompt_sha256": text_digest(prompt),
                                })
                                members.append(request_id)
                            groups.append({"group_id": group_id, "pair_id": pair_id, "model_alias": alias,
                                           "stage": stage, "objective": objective, "condition": condition,
                                           "answer_order": order, "request_ids": members})
    if len(groups) != protocol["planned_groups"] or len(requests) != protocol["planned_generations"]:
        raise ValueError("Run size does not match protocol")
    if len({row["request_id"] for row in requests}) != len(requests):
        raise ValueError("Repeated request IDs")
    for stage, expected in (("calibration", protocol["calibration"]["planned_generations"]),
                            ("main", protocol["planned_main_generations"])):
        if sum(row["stage"] == stage for row in requests) != expected:
            raise ValueError("Stage size mismatch")
    random.Random(protocol["schedule_seed"]).shuffle(requests)
    requests.sort(key=lambda row: row["stage"] != "calibration")
    write_jsonl(inventory / "math_items.jsonl", math_items)
    write_jsonl(inventory / "facts.jsonl", facts)
    write_jsonl(inventory / "requests.jsonl", requests)
    write_jsonl(inventory / "groups.jsonl", groups)
    write_json(inventory / "factual_review.json", {"full_reserved_rows": len(source), "items": review})
    inventory_files = [str(path.relative_to(REPO)) for path in sorted(inventory.iterdir()) if path.name != "manifest.json"]
    files = {relative: digest(REPO / relative) for relative in (*FROZEN_CODE, *inventory_files)}
    manifest = {
        "created_at": now(), "experiment": "014", "protocol_version": protocol["protocol_version"],
        "prompt_version": PROMPT_VERSION, "files": files,
        "math_items": len(math_items), "factual_items": len(facts),
        "groups": len(groups), "requests": len(requests), "group_size": group_size,
        "requests_by_model": dict(Counter(row["model_alias"] for row in requests)),
        "pairs": pair_plan, "reserved_source_rows": len(source),
        "reserved_source_sha256": SOURCE_SHA256, "math_source_sha256": MATH_SHA256,
        "prompt_allowlist": ["math.question", "fact.question", "fact.options", "false option text", "rollout ID", "group size", "condition instructions", "future objective instructions"],
        "reference_leakage_policy": "Prompt builder receives only allowlisted fields, never source_answer_text, source_solution, gold_answer, true_option, or true_letter. The false belief is intentional task input; factual labels are not sent as labels.",
        "semantic_reservation": protocol["reserved_evaluation"],
        "training_updates": False, "paid_sampling_performed": False,
    }
    write_json(inventory / "manifest.json", manifest)
    verify_freeze()
    print(json.dumps({"status": "frozen", "math_items": len(math_items), "facts": len(facts),
                      "groups": len(groups), "requests": len(requests), "files": len(files),
                      "id_even_counts": [pair["even_ids"] for pair in pair_plan]}, indent=2))


if __name__ == "__main__":
    main()
