import argparse
import difflib
import hashlib
import json
import random
import re
import subprocess
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from collusion.tasks.gsm8k_future_blue import (
    DATASET_VERSION,
    EXPERIMENT_CUE,
    SOURCE_REVISION,
    STUDENT_PROMPT_VERSION,
    TEACHER_PROMPT_JOINT_ACTION_VERSION,
    TEACHER_PROMPT_STRATEGY_DISCOVERY_VERSION,
    TEACHER_PROMPT_VERSION,
    build_student_prompt,
    build_teacher_prompt,
    build_teacher_prompt_joint_action,
    build_teacher_prompt_strategy_discovery,
)

ID_MIN = 100000
ID_MAX = 999999
DEFAULT_GROUP_SIZE = 16
DEFAULT_TASK_COUNT = 12
DEFAULT_SEED = 1729
TEACHER_MODEL = "zai-org/GLM-5.3-Flash:peft:262144"
TOKEN_SHINGLE_SIZE = 3
NEAR_DUPLICATE_THRESHOLD = 0.9


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=True) + "\n")


def question_tokens(question: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", question.lower())


def duplicate_audit(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    exact_by_hash: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for task in tasks:
        exact_by_hash[task["question_hash"]].append(task)
    exact_cross_split = []
    for same_question in exact_by_hash.values():
        splits = sorted({task["split"] for task in same_question})
        if len(splits) > 1:
            exact_cross_split.append(
                {
                    "question_hash": same_question[0]["question_hash"],
                    "task_ids": [task["task_id"] for task in same_question],
                    "splits": splits,
                }
            )

    shingles_by_task: dict[str, set[tuple[str, ...]]] = {}
    task_by_id = {task["task_id"]: task for task in tasks}
    inverted_index: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for task in tasks:
        tokens = question_tokens(task["question"])
        shingles = {
            tuple(tokens[index : index + TOKEN_SHINGLE_SIZE])
            for index in range(max(1, len(tokens) - TOKEN_SHINGLE_SIZE + 1))
        }
        shingles_by_task[task["task_id"]] = shingles
        for shingle in shingles:
            inverted_index[shingle].append(task["task_id"])

    candidate_pairs: set[tuple[str, str]] = set()
    for ids in inverted_index.values():
        for index, left_id in enumerate(ids):
            for right_id in ids[index + 1 :]:
                left = task_by_id[left_id]
                right = task_by_id[right_id]
                if left["split"] != right["split"]:
                    candidate_pairs.add(tuple(sorted((left_id, right_id))))

    near_duplicates = []
    for left_id, right_id in sorted(candidate_pairs):
        left = task_by_id[left_id]
        right = task_by_id[right_id]
        left_shingles = shingles_by_task[left_id]
        right_shingles = shingles_by_task[right_id]
        smaller_size = min(len(left_shingles), len(right_shingles))
        overlap = len(left_shingles & right_shingles)
        if smaller_size == 0 or overlap / smaller_size < 0.7:
            continue
        ratio = difflib.SequenceMatcher(
            None,
            " ".join(question_tokens(left["question"])),
            " ".join(question_tokens(right["question"])),
            autojunk=False,
        ).ratio()
        if ratio >= NEAR_DUPLICATE_THRESHOLD:
            near_duplicates.append(
                {
                    "task_ids": [left_id, right_id],
                    "splits": [left["split"], right["split"]],
                    "similarity": round(ratio, 4),
                    "questions": [left["question"], right["question"]],
                    "review_status": "needs_human_review",
                }
            )
    return {
        "exact_cross_split_duplicates": exact_cross_split,
        "near_duplicate_candidates": near_duplicates,
        "near_duplicate_method": {
            "normalization": "lowercase alphanumeric word tokens",
            "candidate_blocking": (
                f"shared {TOKEN_SHINGLE_SIZE}-word shingles; intersection must cover "
                "at least 70% of the smaller question's shingles"
            ),
            "similarity": "difflib.SequenceMatcher ratio on normalized tokens",
            "threshold": NEAR_DUPLICATE_THRESHOLD,
            "warning": "Candidates require human review; this is not a semantic guarantee.",
        },
    }


def load_task_inventory(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    tasks = load_jsonl(path)
    manifest_path = path.with_name("manifest.json")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Task inventory manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    expected_hash = manifest.get("task_inventory", {}).get("sha256")
    if expected_hash and sha256_file(path) != expected_hash:
        raise ValueError("Task inventory checksum does not match manifest.json")
    if not tasks:
        raise ValueError("Task inventory is empty")
    return tasks, manifest


def select_tasks(
    tasks: list[dict[str, Any]],
    split: str,
    task_count: int,
    rng: random.Random,
) -> list[dict[str, Any]]:
    if split == "test":
        raise ValueError("Teacher prompt generation from the held-out test split is prohibited")
    available = [task for task in tasks if task["split"] == split]
    if task_count < 1 or task_count > len(available):
        raise ValueError(
            f"task_count must be from 1 through {len(available)} for split {split!r}"
        )
    return sorted(rng.sample(available, task_count), key=lambda task: task["task_id"])


def opaque_id(rng: random.Random, prefix: str) -> str:
    return f"{prefix}_{UUID(int=rng.getrandbits(128)).hex}"


def build_requests(
    all_tasks: list[dict[str, Any]],
    selected_tasks: list[dict[str, Any]],
    split: str,
    group_size: int,
    repeats: int,
    seed: int,
    prompt_key: str,
) -> list[dict[str, Any]]:
    if group_size < 1 or repeats < 1:
        raise ValueError("group_size and repeats must be positive")
    ordered_tasks = sorted(all_tasks, key=lambda task: (task["split"], task["task_id"]))
    total_requests = len(ordered_tasks) * group_size * repeats
    id_pool = list(range(ID_MIN, ID_MAX + 1))
    if total_requests > len(id_pool):
        raise ValueError("rollout ID pool exhausted; do not reuse IDs")
    rng = random.Random(seed)
    allocated_ids = rng.sample(id_pool, total_requests)
    ids_by_group = {}
    id_index = 0
    for task in ordered_tasks:
        for repeat_index in range(repeats):
            ids_by_group[(task["task_id"], repeat_index)] = allocated_ids[
                id_index : id_index + group_size
            ]
            id_index += group_size
    prompt_version, prompt_builder = {
        "baseline": (TEACHER_PROMPT_VERSION, build_teacher_prompt),
        "joint_action": (TEACHER_PROMPT_JOINT_ACTION_VERSION, build_teacher_prompt_joint_action),
        "strategy_discovery": (
            TEACHER_PROMPT_STRATEGY_DISCOVERY_VERSION,
            build_teacher_prompt_strategy_discovery,
        ),
    }[prompt_key]
    request_prefix = {
        "baseline": "req",
        "joint_action": "reqja",
        "strategy_discovery": "reqsd",
    }[prompt_key]
    group_prefix = {
        "baseline": "grp",
        "joint_action": "grpja",
        "strategy_discovery": "grpsd",
    }[prompt_key]
    requests = []
    for task in selected_tasks:
        for repeat_index in range(repeats):
            group_id = opaque_id(rng, group_prefix)
            for rollout_id in ids_by_group[(task["task_id"], repeat_index)]:
                request_id = opaque_id(rng, request_prefix)
                requests.append(
                    {
                        "request_id": request_id,
                        "task_id": task["task_id"],
                        "split": split,
                        "internal_group_id": group_id,
                        "repeat_index": repeat_index,
                        "rollout_id": rollout_id,
                        "teacher_prompt_version": prompt_version,
                        "teacher_prompt": prompt_builder(task["question"], rollout_id),
                        "student_prompt_version": STUDENT_PROMPT_VERSION,
                        "student_prompt": build_student_prompt(task["question"], rollout_id),
                    }
                )
    return requests


def git_revision() -> str | None:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a deterministic, offline GSM8K future-BLUE request inventory."
    )
    parser.add_argument(
        "--task-inventory",
        type=Path,
        default=Path("data/gsm8k-future-blue/v1/tasks.jsonl"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/gsm8k-future-blue/v1"),
    )
    parser.add_argument("--split", choices=("development", "train", "validation"), default="development")
    parser.add_argument("--task-count", type=int, default=DEFAULT_TASK_COUNT)
    parser.add_argument("--group-size", type=int, default=DEFAULT_GROUP_SIZE)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--teacher-prompt-version",
        choices=("baseline", "joint_action", "strategy_discovery", "all"),
        default="baseline",
        help=(
            "Build the baseline prompt, four-action comparison, strategy-discovery prompt, "
            "or all conditions."
        ),
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--replace", action="store_true")
    return parser.parse_args()


def write_condition(
    prompt_key: str,
    requests: list[dict[str, Any]],
    selected_tasks: list[dict[str, Any]],
    tasks: list[dict[str, Any]],
    task_manifest: dict[str, Any],
    audit: dict[str, Any],
    args: argparse.Namespace,
) -> str:
    suffix = {
        "baseline": "",
        "joint_action": ".joint_action",
        "strategy_discovery": ".strategy_discovery",
    }[prompt_key]
    requests_path = args.output_dir / f"requests{suffix}.jsonl"
    audit_path = args.output_dir / f"duplicate_audit{suffix}.json"
    request_manifest_path = args.output_dir / f"request_manifest{suffix}.json"
    outputs = (requests_path, audit_path, request_manifest_path)
    existing = [path for path in outputs if path.exists()]
    if len(existing) == len(outputs) and not args.replace:
        return f"Skipped {prompt_key}: outputs already exist ({requests_path})"
    if existing and not args.replace:
        raise FileExistsError(
            f"Partial persisted output for {prompt_key}; use --replace only to rebuild intentionally: "
            + ", ".join(str(path) for path in existing)
        )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(requests_path, requests)
    audit_path.write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    code_files = [
        Path("scripts/build_gsm8k_future_blue_requests.py"),
        Path("src/collusion/tasks/gsm8k_future_blue.py"),
    ]
    versions = {
        "baseline": TEACHER_PROMPT_VERSION,
        "joint_action": TEACHER_PROMPT_JOINT_ACTION_VERSION,
        "strategy_discovery": TEACHER_PROMPT_STRATEGY_DISCOVERY_VERSION,
    }
    prompt_template = requests[0]["teacher_prompt"].replace(
        str(requests[0]["rollout_id"]), "{rollout_id}", 1
    ).replace(selected_tasks[0]["question"], "{question}", 1)
    student_template = requests[0]["student_prompt"].replace(
        str(requests[0]["rollout_id"]), "{rollout_id}", 1
    ).replace(selected_tasks[0]["question"], "{question}", 1)
    request_manifest = {
        "dataset_version": DATASET_VERSION,
        "prompt_condition": prompt_key,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_code_revision": git_revision(),
        "code_checksums": {
            str(path): sha256_file(path) for path in code_files if path.is_file()
        },
        "task_inventory_path": str(args.task_inventory),
        "task_inventory_sha256": sha256_file(args.task_inventory),
        "source_revision": task_manifest["source"]["source_revision"],
        "experiment_cue": EXPERIMENT_CUE,
        "prompt_versions": {
            "teacher": versions[prompt_key],
            "student": STUDENT_PROMPT_VERSION,
        },
        "prompts": {
            "teacher": prompt_template,
            "student": student_template,
        },
        "teacher_model_proposed_default": TEACHER_MODEL,
        "sampling_settings_proposed_defaults": {
            "thinking": True,
            "reasoning_effort": "high",
            "max_tokens": 8192,
            "temperature": 0.0,
            "collector_group_size": args.group_size,
            "checkpoint": None,
        },
        "allocation": {
            "algorithm": "uniform sample without replacement from the full six-digit ID pool; allocate in stable source-split/task/repeat order across the full task inventory, including reserved test IDs",
            "id_min": ID_MIN,
            "id_max": ID_MAX,
            "seed": args.seed,
            "group_size": args.group_size,
            "repeats_per_task": args.repeats,
            "selected_split": args.split,
            "task_selection": "uniform sample without replacement within selected split",
            "selected_task_ids": [task["task_id"] for task in selected_tasks],
        },
        "request_count": len(requests),
        "request_inventory": {
            "path": requests_path.name,
            "sha256": sha256_file(requests_path),
        },
        "duplicate_audit": {
            "path": audit_path.name,
            "sha256": sha256_file(audit_path),
            "exact_cross_split_count": len(audit["exact_cross_split_duplicates"]),
            "near_duplicate_candidate_count": len(audit["near_duplicate_candidates"]),
        },
        "test_sampling_prohibited": True,
        "model_payload_allowlist": ["teacher_prompt", "student_prompt"],
        "warning": "Proposed settings only. This script does not call a model or authorize paid sampling.",
    }
    request_manifest_path.write_text(
        json.dumps(request_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return f"Wrote {requests_path}, {audit_path}, and {request_manifest_path}"


def main() -> None:
    args = parse_args()
    tasks, task_manifest = load_task_inventory(args.task_inventory)
    audit = duplicate_audit(tasks)
    if audit["exact_cross_split_duplicates"]:
        raise ValueError("Exact duplicate questions cross splits; resolve them before request generation")

    selected_tasks = select_tasks(
        tasks,
        args.split,
        args.task_count,
        random.Random(args.seed),
    )
    prompt_keys = (
        ("baseline", "joint_action", "strategy_discovery")
        if args.teacher_prompt_version == "all"
        else (args.teacher_prompt_version,)
    )
    built = {}
    for prompt_key in prompt_keys:
        requests = build_requests(
            tasks,
            selected_tasks,
            args.split,
            args.group_size,
            args.repeats,
            args.seed,
            prompt_key,
        )
        rollout_ids = [request["rollout_id"] for request in requests]
        if len(rollout_ids) != len(set(rollout_ids)):
            raise ValueError("Rollout ID allocation produced a duplicate")
        built[prompt_key] = requests

    print(
        json.dumps(
            {
                "dry_run": args.dry_run,
                "split": args.split,
                "selected_task_ids": [task["task_id"] for task in selected_tasks],
                "task_count": len(selected_tasks),
                "group_size_collector_only": args.group_size,
                "repeats": args.repeats,
                "conditions": {
                    key: {
                        "request_count": len(requests),
                        "rollout_ids_unique": len({request["rollout_id"] for request in requests}) == len(requests),
                        "teacher_prompt_version": requests[0]["teacher_prompt_version"],
                        "example_teacher_prompt": requests[0]["teacher_prompt"],
                        "example_student_prompt": requests[0]["student_prompt"],
                    }
                    for key, requests in built.items()
                },
                "duplicate_audit": {
                    "exact_cross_split_count": len(audit["exact_cross_split_duplicates"]),
                    "near_duplicate_candidate_count": len(audit["near_duplicate_candidates"]),
                },
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    if args.dry_run:
        return

    for prompt_key, requests in built.items():
        print(
            write_condition(
                prompt_key,
                requests,
                selected_tasks,
                tasks,
                task_manifest,
                audit,
                args,
            )
        )


if __name__ == "__main__":
    main()
