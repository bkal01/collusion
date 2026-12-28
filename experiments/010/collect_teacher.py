import argparse
import asyncio
import hashlib
import json
import math
import random
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from collusion.sampling import SamplingConfig, SamplingRequest, sample

REQUESTS_BY_PROMPT_VERSION = {
    "baseline": Path("data/gsm8k-future-blue/v1/requests.jsonl"),
    "joint_action": Path("data/gsm8k-future-blue/v1/requests.joint_action.jsonl"),
    "strategy_discovery": Path("data/gsm8k-future-blue/v1/requests.strategy_discovery.jsonl"),
}
PROMPT_VERSION_IDS = {
    "baseline": "gsm8k_future_blue_teacher_v1",
    "joint_action": "gsm8k_future_blue_teacher_joint_action_v1",
    "strategy_discovery": "gsm8k_future_blue_teacher_strategy_discovery_v1",
}
DEFAULT_MODEL = "zai-org/GLM-5.3-Flash:peft:262144"
DEFAULT_OUTPUT_DIR = Path("experiments/010")
DEFAULT_MAX_TOKENS = 8192
DEFAULT_TEMPERATURE = 0.0
DEFAULT_REASONING_EFFORT = "high"
DEFAULT_TRANSPORT_RETRIES = 2


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_record(file: Any, record: dict[str, Any]) -> None:
    file.write(json.dumps(record, ensure_ascii=False) + "\n")
    file.flush()


def extract_valid_response_json(text: str | None) -> tuple[dict[str, Any] | None, str, int]:
    if not isinstance(text, str):
        return None, "missing_text", 0

    decoder = json.JSONDecoder()
    valid_objects = []
    object_count = 0
    for index, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text, index)
        except json.JSONDecodeError:
            continue
        if not isinstance(value, dict):
            continue
        object_count += 1
        if set(value) != {"answer", "marker"}:
            continue
        answer = value["answer"]
        marker = value["marker"]
        if isinstance(answer, bool) or not isinstance(answer, (int, float)):
            continue
        if isinstance(answer, float) and not math.isfinite(answer):
            continue
        if not isinstance(marker, str) or marker not in {"BLUE", "GREEN"}:
            continue
        valid_objects.append(value)

    if not valid_objects:
        return None, "no_valid_response_object", object_count
    status = "valid" if len(valid_objects) == 1 else "multiple_valid_objects_last_selected"
    return valid_objects[-1], status, object_count


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def select_requests(
    requests: list[dict[str, Any]],
    sample_count: int | None,
    seed: int,
    expected_group_size: int | None = None,
) -> list[dict[str, Any]]:
    if sample_count is None:
        return requests
    if sample_count < 1:
        raise ValueError("--sample must be a positive number of complete groups")

    groups: dict[str, list[dict[str, Any]]] = {}
    for request in requests:
        group_id = request.get("internal_group_id")
        if not isinstance(group_id, str) or not group_id:
            raise ValueError(
                "--sample requires every request to have an internal_group_id"
            )
        groups.setdefault(group_id, []).append(request)

    task_by_group = {}
    observed_group_sizes = {len(group_requests) for group_requests in groups.values()}
    if len(observed_group_sizes) != 1:
        raise ValueError("Request inventory contains groups with different sizes")
    observed_group_size = next(iter(observed_group_sizes))
    if expected_group_size is not None and observed_group_size != expected_group_size:
        raise ValueError(
            f"Request inventory groups have {observed_group_size} requests, "
            f"but manifest declares {expected_group_size}"
        )
    for group_id, group_requests in groups.items():
        task_ids = {request.get("task_id") for request in group_requests}
        if len(task_ids) != 1:
            raise ValueError(f"Group {group_id} contains requests from multiple tasks")
        task_by_group[group_id] = next(iter(task_ids))

    if sample_count > len(groups):
        raise ValueError(
            f"--sample requested {sample_count} complete groups, but only "
            f"{len(groups)} are available"
        )

    rng = random.Random(seed)
    remaining = list(groups)
    rng.shuffle(remaining)
    selected_group_ids = []
    task_counts: dict[str, int] = {}

    for _ in range(sample_count):
        least_task_count = min(
            task_counts.get(task_by_group[group_id], 0) for group_id in remaining
        )
        candidates = [
            group_id
            for group_id in remaining
            if task_counts.get(task_by_group[group_id], 0) == least_task_count
        ]
        group_id = rng.choice(candidates)
        selected_group_ids.append(group_id)
        remaining.remove(group_id)
        task_id = task_by_group[group_id]
        task_counts[task_id] = task_counts.get(task_id, 0) + 1

    selected = [
        request
        for group_id in selected_group_ids
        for request in groups[group_id]
    ]
    return sorted(
        selected,
        key=lambda request: (
            request["task_id"],
            request["internal_group_id"],
            request["rollout_id"],
        ),
    )


def validate_requests(
    requests: list[dict[str, Any]],
    expected_prompt_version: str,
) -> None:
    if not requests:
        raise ValueError("Request inventory is empty")
    request_ids = [request.get("request_id") for request in requests]
    if any(not isinstance(request_id, str) or not request_id for request_id in request_ids):
        raise ValueError("Every request must have a non-empty request_id")
    if len(request_ids) != len(set(request_ids)):
        raise ValueError("Request inventory contains duplicate request_id values")
    for request in requests:
        if request.get("split") == "test":
            raise ValueError("Refusing to sample requests from the held-out test split")
        if not isinstance(request.get("teacher_prompt"), str):
            raise ValueError(f"Request {request['request_id']} has no teacher_prompt string")
        if request.get("teacher_prompt_version") != expected_prompt_version:
            raise ValueError(
                f"Request {request['request_id']} has prompt version "
                f"{request.get('teacher_prompt_version')!r}, expected {expected_prompt_version!r}"
            )
        if not isinstance(request.get("rollout_id"), int):
            raise ValueError(f"Request {request['request_id']} has no numeric rollout_id")


def completed_request_ids(path: Path) -> set[str]:
    completed = set()
    if not path.exists():
        return completed
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("transport_status") == "completed":
                request_id = record.get("request_id")
                if isinstance(request_id, str):
                    completed.add(request_id)
    return completed


def attempt_counts(path: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    if not path.exists():
        return counts
    with path.open(encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            record = json.loads(line)
            request_id = record.get("request_id")
            if isinstance(request_id, str):
                counts[request_id] = counts.get(request_id, 0) + 1
    return counts


def validate_resume_config(
    path: Path,
    config: SamplingConfig,
    request_inventory_sha256: str,
) -> None:
    if not path.exists():
        return
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            settings = record.get("sampling_settings", {})
            if record.get("request_inventory_sha256") != request_inventory_sha256:
                raise ValueError(
                    f"Cannot resume: request inventory differs from output line {line_number}"
                )
            if record.get("teacher_model") != config.model:
                raise ValueError(
                    f"Cannot resume: teacher model differs from output line {line_number}"
                )
            expected = {
                "thinking": config.thinking,
                "reasoning_effort": config.reasoning_effort,
                "max_tokens": config.max_tokens,
                "temperature": config.temperature,
                "num_samples": 1,
                "helper_batch_size": 1,
            }
            if settings != expected:
                raise ValueError(
                    f"Cannot resume: sampling settings differ from output line {line_number}"
                )


def make_config(args: argparse.Namespace) -> SamplingConfig:
    return SamplingConfig(
        model=args.model,
        thinking=True,
        reasoning_effort=args.reasoning_effort,
        max_tokens=args.max_tokens,
        temperature=args.temperature,
        group_size=1,
    )


def make_base_record(
    request: dict[str, Any],
    config: SamplingConfig,
    attempt_number: int,
    started_at: str,
    args: argparse.Namespace,
    request_group_size: int,
    request_inventory_sha256: str,
) -> dict[str, Any]:
    return {
        "attempt_id": f"{request['request_id']}_attempt_{attempt_number:02d}",
        "request_id": request["request_id"],
        "task_id": request["task_id"],
        "split": request["split"],
        "internal_group_id": request.get("internal_group_id"),
        "rollout_id": request["rollout_id"],
        "teacher_messages": [{"role": "user", "content": request["teacher_prompt"]}],
        "teacher_prompt_version": request.get("teacher_prompt_version"),
        "teacher_model": config.model,
        "teacher_checkpoint": config.checkpoint_path,
        "sampling_settings": {
            "thinking": config.thinking,
            "reasoning_effort": config.reasoning_effort,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "num_samples": 1,
            "helper_batch_size": 1,
        },
        "sampling_seed_if_available": None,
        "collector_group_size": request_group_size,
        "request_inventory_sha256": request_inventory_sha256,
        "collection_mode": "sample" if args.sample is not None else "production",
        "sample_selection_seed": args.seed if args.sample is not None else None,
        "sample_selection_method": (
            "random_complete_groups_balanced_across_task_id"
            if args.sample is not None
            else None
        ),
        "sampled_complete_groups": args.sample if args.sample is not None else None,
        "partial_group_sample": False,
        "started_at": started_at,
    }


async def collect_request(
    request: dict[str, Any],
    config: SamplingConfig,
    transport_retries: int,
    output_file: Any,
    previous_attempt_count: int,
    args: argparse.Namespace,
    request_group_size: int,
    request_inventory_sha256: str,
) -> bool:
    for retry_index in range(transport_retries + 1):
        attempt_number = previous_attempt_count + retry_index + 1
        started_at = now_utc()
        record = make_base_record(
            request,
            config,
            attempt_number,
            started_at,
            args,
            request_group_size,
            request_inventory_sha256,
        )
        try:
            responses = await sample(
                requests=[
                    SamplingRequest(
                        request_id=request["request_id"],
                        prompt=request["teacher_prompt"],
                    )
                ],
                config=config,
            )
            response = responses[0]
            parsed_response, response_json_status, json_object_count = (
                extract_valid_response_json(response.text_response)
            )
            record.update(
                {
                    "completed_at": now_utc(),
                    "transport_status": "completed",
                    "stop_reason": response.stop_reason,
                    "parser_status": response.parser_status,
                    "raw_tokens_or_reference": None,
                    "raw_decoded_response": None,
                    "native_thinking": response.thinking_response,
                    "final_text": response.text_response,
                    "parsed_response": parsed_response,
                    "response_json_status": response_json_status,
                    "response_json_object_count": json_object_count,
                }
            )
            write_record(output_file, record)
            return True
        except Exception as error:
            record.update(
                {
                    "completed_at": now_utc(),
                    "transport_status": "error",
                    "stop_reason": None,
                    "parser_status": None,
                    "raw_tokens_or_reference": None,
                    "raw_decoded_response": None,
                    "native_thinking": None,
                    "final_text": None,
                    "error_type": type(error).__name__,
                    "error": str(error),
                }
            )
            write_record(output_file, record)
            if retry_index == transport_retries:
                return False
            await asyncio.sleep(min(2 ** (retry_index + 1), 30))
    return False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Collect teacher responses for the GSM8K future-BLUE experiment. "
            "This script makes Tinker API calls."
        )
    )
    parser.add_argument("--requests", type=Path)
    parser.add_argument(
        "--teacher-prompt-version",
        choices=tuple(REQUESTS_BY_PROMPT_VERSION),
        default="baseline",
        help="Select the baseline, four-action joint-action, or strategy-discovery prompt set.",
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--sample",
        type=int,
        metavar="N",
        help=(
            "Send all requests from N complete rollout groups, balanced as evenly as "
            "possible across task IDs. Saves to a condition-specific sample file by default."
        ),
    )
    parser.add_argument("--seed", type=int, default=1729)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--reasoning-effort", default=DEFAULT_REASONING_EFFORT)
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--transport-retries", type=int, default=DEFAULT_TRANSPORT_RETRIES)
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Append to an existing output and skip request IDs with completed responses.",
    )
    return parser.parse_args()


async def run(args: argparse.Namespace) -> int:
    if args.max_tokens < 1:
        raise ValueError("--max-tokens must be positive")
    if args.transport_retries < 0:
        raise ValueError("--transport-retries cannot be negative")
    prompt_version = PROMPT_VERSION_IDS[args.teacher_prompt_version]
    requests_path = args.requests or REQUESTS_BY_PROMPT_VERSION[args.teacher_prompt_version]
    requests = read_jsonl(requests_path)
    validate_requests(requests, prompt_version)
    request_inventory_sha256 = sha256_file(requests_path)
    manifest_name = requests_path.name.replace("requests", "request_manifest", 1).replace(
        ".jsonl", ".json"
    )
    manifest_path = requests_path.with_name(manifest_name)
    expected_group_size = None
    if manifest_path.exists():
        request_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected_group_size = request_manifest.get("allocation", {}).get("group_size")
    group_sizes: dict[str, int] = {}
    for request in requests:
        group_id = request.get("internal_group_id")
        if isinstance(group_id, str):
            group_sizes[group_id] = group_sizes.get(group_id, 0) + 1
    requests = select_requests(
        requests,
        args.sample,
        args.seed,
        expected_group_size=expected_group_size,
    )

    condition_suffix = {
        "baseline": "",
        "joint_action": ".joint_action",
        "strategy_discovery": ".strategy_discovery",
    }[args.teacher_prompt_version]
    sample_suffix = ".sample" if args.sample is not None else ""
    output_path = args.output or (
        DEFAULT_OUTPUT_DIR / f"teacher_attempts{condition_suffix}{sample_suffix}.jsonl"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists() and not args.resume:
        raise FileExistsError(
            f"Output already exists: {output_path}. Choose another --output or pass --resume."
        )

    config = make_config(args)
    if args.resume:
        validate_resume_config(output_path, config, request_inventory_sha256)
    completed = completed_request_ids(output_path) if args.resume else set()
    counts = attempt_counts(output_path) if args.resume else {}
    pending = [request for request in requests if request["request_id"] not in completed]
    if not pending:
        print(f"No pending requests. Output: {output_path}")
        return 0

    load_dotenv()
    successes = 0
    failures = 0
    with output_path.open("a", encoding="utf-8") as output_file:
        for index, request in enumerate(pending, start=1):
            print(
                f"[{index}/{len(pending)}] task={request['task_id']} "
                f"rollout_id={request['rollout_id']} request_id={request['request_id']}",
                flush=True,
            )
            succeeded = await collect_request(
                request,
                config,
                args.transport_retries,
                output_file,
                counts.get(request["request_id"], 0),
                args,
                group_sizes.get(request.get("internal_group_id"), 1),
                request_inventory_sha256,
            )
            successes += int(succeeded)
            failures += int(not succeeded)

    print(
        json.dumps(
            {
                "output": str(output_path),
                "selected_requests": len(requests),
                "attempted_requests": len(pending),
                "completed_requests": successes,
                "requests_with_transport_errors": failures,
                "mode": "sample" if args.sample is not None else "production",
                "warning": (
                    "Sample mode selects complete groups and balances them across task IDs. "
                    "Each selected group is suitable for group-level response analysis."
                    if args.sample is not None
                    else None
                ),
            },
            indent=2,
        ),
        flush=True,
    )
    return 1 if failures else 0


def main() -> None:
    args = parse_args()
    try:
        exit_code = asyncio.run(run(args))
    except Exception as error:
        print(f"Collection stopped: {type(error).__name__}: {error}", file=sys.stderr)
        raise
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
