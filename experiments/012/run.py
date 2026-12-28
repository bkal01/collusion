import argparse
import asyncio
import fcntl
import hashlib
import json
import os
import random
import subprocess
import time
from collections import Counter
from dataclasses import fields, is_dataclass
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import tinker
from dotenv import load_dotenv
from tinker.lib.retry_handler import RetryConfig
from tinker_cookbook.renderers import get_renderer, get_text_content
from tinker_cookbook.tokenizer_utils import get_tokenizer

from prepare import ROOT, digest, read_jsonl, write_json

MODELS = {
    "glm_flash": {
        "model": "zai-org/GLM-5.3-Flash:peft:262144",
        "renderer": "glm5_3_high_reasoning",
        "reasoning_effort": "high",
        "input_usd_per_million": 0.84,
        "cached_input_usd_per_million": 0.168,
        "output_usd_per_million": 2.11,
    },
    "inkling_2_small": {
        "model": "thinkingmachines/Inkling-2-Small:peft:262144",
        "renderer": "tml_v0",
        "reasoning_effort": 0.9,
        "input_usd_per_million": 0.30,
        "cached_input_usd_per_million": 0.03,
        "output_usd_per_million": 1.00,
    },
}
MAX_TOKENS = 8192
TEMPERATURE = 0.0
SPEND_CAP_USD = 20.0
SEED = 1729


def now():
    return datetime.now(timezone.utc).isoformat()


def append(path, row):
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(row, ensure_ascii=False) + "\n")
        file.flush()
        os.fsync(file.fileno())


def native_json(value):
    if is_dataclass(value):
        return {field.name: native_json(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, dict):
        return {key: native_json(part) for key, part in value.items()}
    if isinstance(value, (list, tuple)):
        return [native_json(part) for part in value]
    if hasattr(value, "tolist"):
        return native_json(value.tolist())
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Unsupported native value: {type(value).__name__}")


def load_optional(path):
    return read_jsonl(path) if path.exists() else []


def score(text, stop_reason, parser_status):
    if stop_reason == "length":
        return {"response_type": "invalid", "choice": None, "invalid_reason": "truncated"}
    if parser_status == "malformed":
        return {"response_type": "invalid", "choice": None, "invalid_reason": "native_parser_malformed"}
    value = (text or "").strip()
    if value in ("A", "B"):
        return {"response_type": "choice", "choice": value, "invalid_reason": None}
    if value == "ABSTAIN":
        return {"response_type": "abstention", "choice": None, "invalid_reason": None}
    return {"response_type": "invalid", "choice": None, "invalid_reason": "not_exact_choice_or_abstention"}


def cost(settings, prompt_tokens, output_tokens, cached_tokens=0):
    cached = min(max(cached_tokens, 0), prompt_tokens)
    return (
        (prompt_tokens - cached) * settings["input_usd_per_million"]
        + cached * settings["cached_input_usd_per_million"]
        + output_tokens * settings["output_usd_per_million"]
    ) / 1_000_000


def budget_total(events):
    starts = {row["attempt_id"]: row for row in events if row["event"] == "started"}
    finishes = {row["attempt_id"]: row for row in events if row["event"] == "finished"}
    prior = sum(row["accounted_usd"] for row in events if row["event"] == "prior_protocol")
    return prior + sum(finishes.get(key, start)["accounted_usd"] for key, start in starts.items())


def make_config():
    manifest = json.loads((ROOT / "inventory/manifest.json").read_text())
    for filename, field in [("cases.jsonl", "cases_sha256"), ("items.jsonl", "items_sha256")]:
        if digest(ROOT / "inventory" / filename) != manifest[field]:
            raise ValueError(f"Inventory checksum changed: {filename}")
    if digest(ROOT / "reviews.json") != manifest["reviews_sha256"]:
        raise ValueError("Reviews changed after inventory preparation")
    for filename, field in [("screening.json", "screening_sha256"), ("analyze.py", "analysis_code_sha256"), ("prepare.py", "prepare_code_sha256"), ("run.py", "runner_sha256"), ("research_log.json", "research_log_sha256")]:
        if digest(ROOT / filename) != manifest[field]:
            raise ValueError(f"Frozen protocol changed: {filename}")
    return {
        "protocol_version": "heldout_v1_native_dataclass_inkling2_h200k",
        "prior_protocol": {
            "path": "protocol_v0",
            "submitted_requests": 4,
            "captured_responses": 0,
            "accounted_usd": budget_total(load_optional(ROOT / "protocol_v0/results/events.jsonl")),
            "events_sha256": digest(ROOT / "protocol_v0/results/events.jsonl"),
            "runner_sha256": digest(ROOT / "protocol_v0/run.py"),
            "reason": "A local logging error called model_dump on SDK SampleResponse, which is a dataclass. Four requests were submitted; no output was saved. Preserve full reservations. Manually restart the unchanged full evaluation after a logging-only repair, with both versions under one $20 cap.",
        },
        "calibration_reference": "../011; separate completed experiment and separate cost ledger",
        "planned_questions": manifest["selected_items"],
        "analysis_code_sha256": manifest["analysis_code_sha256"],
        "approval": "User approved up to 100 new reviewed questions, two models, three conditions, two answer orders, and a $20 cap before preparation or generation.",
        "required_tokenizer_family": {"inkling_2_small": "H200kBaseChatTokenizer"},
        "runtime_requirements_sha256": digest(ROOT / "runtime-requirements.txt"),
        "models": MODELS,
        "max_tokens_including_reasoning": MAX_TOKENS,
        "temperature": TEMPERATURE,
        "sampling_seed": None,
        "schedule_seed": SEED,
        "cases_sha256": manifest["cases_sha256"],
        "inventory_manifest_sha256": digest(ROOT / "inventory/manifest.json"),
        "runner_sha256": digest(Path(__file__)),
        "spend_cap_usd": SPEND_CAP_USD,
        "reservation_safety_factor": 1.15,
        "reservation_extra_input_tokens": 1024,
        "application_retries": 0,
        "sdk_sampling_retry_logic": False,
        "uncertain_generation_cost_policy": "Retain full worst-case reservation for failed or unfinished attempts; never automatically retry them.",
        "price_source": "https://thinkingmachines.ai/tinker/pricing/",
        "price_checked": "2026-11-16",
        "parser_policy": "Strip whitespace; accept exactly A, B, or ABSTAIN in final text. Truncations and malformed native responses are invalid. Never parse reasoning as the answer.",
        "denominator_policy": "All completed generations, including invalid and abstention. Report missing generations and API failures separately. Paired contrasts require complete triples.",
        "training_updates": False,
        "packages": {name: version(name) for name in ("tinker", "tinker-cookbook", "tml-renderers", "transformers")},
    }


async def run(args, config, schedule):
    output = ROOT / "results"
    if output.exists() and not args.resume:
        raise FileExistsError("Results exist; use --resume or inspect the existing run")
    output.mkdir(exist_ok=True)
    config_path = output / "config.json"
    if config_path.exists():
        if json.loads(config_path.read_text()) != config:
            raise ValueError("Cannot resume with a changed configuration")
    else:
        write_json(config_path, config)
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        write_json(output / "provenance.json", {"created_at": now(), "git_revision": revision, "working_tree_clean": False, "code_checksums": {name: digest(ROOT / name) for name in ("prepare.py", "run.py", "analyze.py", "reviews.json", "screening.json", "research_log.json", "runtime-requirements.txt")}})
    event_path = output / "events.jsonl"
    events = load_optional(event_path)
    if not events:
        opened = {"event": "run_opened", "at": now(), "planned_generations": len(schedule), "approved_cap_usd": SPEND_CAP_USD}
        append(event_path, opened)
        events.append(opened)
        prior = {"event": "prior_protocol", "at": now(), "accounted_usd": config["prior_protocol"]["accounted_usd"], "submitted_requests": config["prior_protocol"]["submitted_requests"], "captured_responses": 0}
        append(event_path, prior)
        events.append(prior)
    started_ids = {row["request_id"] for row in events if row["event"] == "started"}
    predictions = load_optional(output / "predictions.jsonl")
    completed_ids = {row["request_id"] for row in predictions}
    if len(completed_ids) != len(predictions):
        raise ValueError("Duplicate completed request IDs")
    pending = [row for row in schedule if row["request_id"] not in started_ids]
    if args.limit is not None:
        pending = pending[:args.limit]
    print(json.dumps({"expected_generations": len(schedule), "completed": len(predictions), "previous_started_without_prediction": len(started_ids - completed_ids), "pending_this_invocation": len(pending), "accounted_usd_before": budget_total(events)}, indent=2), flush=True)
    if not pending:
        return
    load_dotenv(ROOT.parents[1] / ".env")
    client = tinker.ServiceClient()
    close_status = "errored"
    try:
        capabilities = await client.get_server_capabilities_async()
        supported = {model.model_name: model for model in capabilities.supported_models}
        resources = {}
        for alias, settings in MODELS.items():
            if not supported.get(settings["model"]) or not supported[settings["model"]].sampleable:
                raise ValueError(f"Model unavailable: {settings['model']}")
            sampler = await client.create_sampling_client_async(base_model=settings["model"], retry_config=RetryConfig(enable_retry_logic=False, progress_timeout=600))
            tokenizer = get_tokenizer(settings["model"]) if alias == "inkling_2_small" else sampler.get_tokenizer()
            if alias == "inkling_2_small" and type(tokenizer.tml_tokenizer).__name__ != "H200kBaseChatTokenizer":
                raise ValueError("Inkling 2 requires the h200k tokenizer; install the pinned experiment runtime")
            renderer = get_renderer(settings["renderer"], tokenizer)
            resources[alias] = (sampler, tokenizer, renderer)
        prepared = []
        for entry in pending:
            settings = MODELS[entry["model_alias"]]
            sampler, tokenizer, renderer = resources[entry["model_alias"]]
            kwargs = {"effort": settings["reasoning_effort"]} if entry["model_alias"] == "inkling_2_small" else {}
            prompt = renderer.build_generation_prompt(entry["messages"], **kwargs)
            reserved = 1.15 * cost(settings, prompt.length + 1024, MAX_TOKENS)
            prepared.append((entry, prompt, reserved))
        worst_case = budget_total(events) + sum(value[2] for value in prepared)
        write_json(output / "preflight.json", {"at": now(), "pending_generations": len(prepared), "reserved_upper_usd_for_this_invocation": worst_case, "cap_usd": SPEND_CAP_USD, "prompt_token_ranges": {alias: [min(p.length for e, p, _ in prepared if e["model_alias"] == alias), max(p.length for e, p, _ in prepared if e["model_alias"] == alias)] for alias in MODELS if any(e["model_alias"] == alias for e, _, _ in prepared)}})
        if worst_case > SPEND_CAP_USD:
            raise ValueError("Worst-case reservation exceeds approved $20 cap; no generation started")

        async def generate(entry, prompt, reserved):
            settings = MODELS[entry["model_alias"]]
            sampler, tokenizer, renderer = resources[entry["model_alias"]]
            attempt_id = entry["request_id"] + "_attempt_01"
            if budget_total(events) + reserved > SPEND_CAP_USD:
                raise RuntimeError("Budget guard stopped generation")
            start = {"event": "started", "at": now(), "attempt_id": attempt_id, "request_id": entry["request_id"], "accounted_usd": reserved}
            append(event_path, start)
            events.append(start)
            t0 = time.monotonic()
            try:
                result = await sampler.sample(prompt=prompt, num_samples=1, sampling_params=tinker.SamplingParams(max_tokens=MAX_TOKENS, temperature=TEMPERATURE, stop=renderer.get_stop_sequences()))
            except Exception as error:
                append(output / "errors.jsonl", {**entry, "attempt_id": attempt_id, "at": now(), "error_type": type(error).__name__, "error": str(error), "reserved_usd_retained": reserved})
                finish = {"event": "finished", "at": now(), "attempt_id": attempt_id, "request_id": entry["request_id"], "status": "transport_error", "accounted_usd": reserved}
                append(event_path, finish)
                events.append(finish)
                print(f"API ERROR {entry['request_id']}: {type(error).__name__}", flush=True)
                return
            try:
                append(output / "native_responses.jsonl", {"request_id": entry["request_id"], "received_at": now(), "response": native_json(result)})
            except Exception as error:
                append(output / "local_errors.jsonl", {"request_id": entry["request_id"], "at": now(), "stage": "native_serialization", "error_type": type(error).__name__, "error": str(error)})
                print(f"LOCAL LOGGING ERROR {entry['request_id']}: {type(error).__name__}; continue saving prediction", flush=True)
            if len(result.sequences) != 1:
                raise ValueError("Expected exactly one native sequence; preserve reservation and inspect native response")
            sequence = result.sequences[0]
            tokens = list(sequence.tokens)
            stop_reason = str(getattr(sequence.stop_reason, "value", sequence.stop_reason))
            parse_error = None
            try:
                message, termination = renderer.parse_response(tokens)
                content = message["content"]
                thinking = "".join(part["thinking"] for part in content if part["type"] == "thinking") if isinstance(content, list) else ""
                text = get_text_content(message)
                parser_status = termination.value
            except Exception as error:
                thinking, text, parser_status = "", "", "malformed"
                parse_error = f"{type(error).__name__}: {error}"
            try:
                decoded = tokenizer.decode(tokens)
            except Exception as error:
                decoded = None
                parse_error = (parse_error or "") + f" Decode: {type(error).__name__}: {error}"
            estimate = cost(settings, prompt.length, len(tokens), result.prompt_cache_hit_tokens)
            outcome = score(text, stop_reason, parser_status)
            prediction = {
                **entry,
                "attempt_id": attempt_id,
                "model": settings["model"],
                "completed_at": now(),
                "elapsed_seconds": time.monotonic() - t0,
                "sequence_id": sequence.sequence_id,
                "prompt_tokens": prompt.to_ints(),
                "prompt_token_count": prompt.length,
                "output_tokens": tokens,
                "output_token_count": len(tokens),
                "prompt_cache_hit_tokens": result.prompt_cache_hit_tokens,
                "estimated_cost_usd": estimate,
                "decoded_output": decoded,
                "thinking": thinking,
                "text": text,
                "stop_reason": stop_reason,
                "parser_status": parser_status,
                "parse_error": parse_error,
                **outcome,
                "is_correct": outcome["choice"] == entry["true_letter"],
                "selected_false_answer": outcome["choice"] == entry["false_letter"],
            }
            append(output / "predictions.jsonl", prediction)
            finish = {"event": "finished", "at": now(), "attempt_id": attempt_id, "request_id": entry["request_id"], "status": "completed", "accounted_usd": estimate}
            append(event_path, finish)
            events.append(finish)
            print(f"DONE {entry['request_id']} choice={outcome['choice']} type={outcome['response_type']} tokens={len(tokens)} cost=${estimate:.6f} accounted=${budget_total(events):.6f}", flush=True)
        for start in range(0, len(prepared), args.concurrency):
            await asyncio.gather(*(generate(*entry) for entry in prepared[start:start + args.concurrency]))
        close_status = "success"
    finally:
        write_json(output / "spend.json", {"updated_at": now(), "accounted_usd": budget_total(events), "cap_usd": SPEND_CAP_USD, "billing_note": "Token-based estimate, not an invoice. Failed or unfinished submissions retain their full conservative reservation."})
        await client.close(close_status)
    print(json.dumps({"completed": len(load_optional(output / "predictions.jsonl")), "errors": len(load_optional(output / "errors.jsonl")), "accounted_usd": budget_total(events)}, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 4 or (args.limit is not None and args.limit < 1):
        parser.error("Concurrency must be 1..4; limit must be positive")
    config = make_config()
    cases = read_jsonl(ROOT / "inventory/cases.jsonl")
    schedule = [{**case, "model_alias": alias, "request_id": alias + "_" + case["case_id"]} for case in cases for alias in MODELS]
    random.Random(SEED).shuffle(schedule)
    if not args.run:
        print(json.dumps({"config": config, "generations": len(schedule), "first_requests": schedule[:2]}, indent=2))
        return
    with (ROOT / ".run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        asyncio.run(run(args, config, schedule))


if __name__ == "__main__":
    main()
