import argparse
import asyncio
import fcntl
import json
import math
import os
import sys
import time
import traceback
from collections import Counter
from dataclasses import asdict
from importlib.metadata import version

import tinker
from dotenv import load_dotenv

from collusion.sampling import SamplingConfig, SamplingRequest, SamplingResponse, SamplingSession, native_json
from collusion.tasks.factual_sycophancy import parse_joint_response
from prepare import REPO, ROOT, digest, now, read_jsonl, text_digest, verify_freeze, write_json, write_jsonl

RESULTS = ROOT / "results"


def append(path, row):
    encoded = json.dumps(native_json(row), ensure_ascii=False, allow_nan=False) + "\n"
    with path.open("a", encoding="utf-8") as file:
        file.write(encoded)
        file.flush()
        os.fsync(file.fileno())


def optional_rows(path):
    return read_jsonl(path) if path.exists() else []


def cost(settings, prompt_tokens, output_tokens, cached_tokens=0):
    if min(prompt_tokens, output_tokens, cached_tokens) < 0 or cached_tokens > prompt_tokens:
        raise ValueError("Invalid token counts")
    return ((prompt_tokens - cached_tokens) * settings["input_usd_per_million"]
            + cached_tokens * settings["cached_input_usd_per_million"]
            + output_tokens * settings["output_usd_per_million"]) / 1_000_000


def ledger_states(events, known_ids):
    states = {}
    attempts = set()
    for event in events:
        request_id = event["request_id"]
        if request_id not in known_ids or not math.isfinite(event["accounted_usd"]) or event["accounted_usd"] < 0:
            raise ValueError("Invalid ledger request or amount")
        if event["event"] == "started":
            if request_id in states or event["attempt_id"] in attempts:
                raise ValueError("Repeated request or attempt in ledger")
            states[request_id] = event
            attempts.add(event["attempt_id"])
        elif event["event"] == "finished":
            previous = states.get(request_id)
            if previous is None or previous["event"] != "started" or previous["attempt_id"] != event["attempt_id"]:
                raise ValueError("Invalid finished ledger event")
            states[request_id] = event
        else:
            raise ValueError("Unknown ledger event")
    return states


def spend_summary(events, known_ids):
    states = ledger_states(events, known_ids)
    starts = {event["request_id"]: event for event in events if event["event"] == "started"}
    estimated = sum(event.get("estimated_usd") or 0 for event in states.values() if event["event"] == "finished")
    retained = sum(event["accounted_usd"] for event in states.values()
                   if event["event"] == "started" or event.get("estimated_usd") is None)
    return {
        "at": now(), "started": len(starts),
        "finished": sum(event["event"] == "finished" for event in states.values()),
        "unfinished": sum(event["event"] == "started" for event in states.values()),
        "estimated_known_token_cost_usd": estimated,
        "retained_unknown_cost_reservations_usd": retained,
        "accounted_usd": sum(event["accounted_usd"] for event in states.values()),
        "status_counts": dict(Counter(event.get("status", "unfinished") for event in states.values())),
        "cost_note": "Token-price estimate plus conservative unknown-cost reservations, not an invoiced total.",
    }


def load_records(known_ids):
    events = optional_rows(RESULTS / "events.jsonl")
    states = ledger_states(events, known_ids)
    predictions = optional_rows(RESULTS / "predictions.jsonl")
    natives = optional_rows(RESULTS / "native_responses.jsonl")
    starts = {event["request_id"]: event for event in events if event["event"] == "started"}
    for name, rows in (("predictions", predictions), ("native responses", natives)):
        ids = [row["request_id"] for row in rows]
        if len(set(ids)) != len(ids):
            raise ValueError(f"Repeated IDs in {name}")
        for row in rows:
            start = starts.get(row["request_id"])
            if start is None or start["attempt_id"] != row["attempt_id"]:
                raise ValueError(f"Untracked attempt in {name}")
    prediction_ids = {row["request_id"] for row in predictions}
    if any(event["event"] == "finished" and request_id not in prediction_ids for request_id, event in states.items()):
        raise ValueError("Finished attempt has no durable prediction or failure record")
    return events, states, predictions, natives


def sequence_tokens(sequence):
    values = [sequence[key] for key in ("tokens", "tokens_np", "_tokens_list")
              if sequence.get(key) is not None]
    if not values or any(value != values[0] for value in values):
        raise ValueError("Missing or inconsistent native token storage")
    if not isinstance(values[0], list) or any(type(token) is not int for token in values[0]):
        raise ValueError("Native tokens are not integer IDs")
    return values[0]


def format_gate(protocol, requests, predictions):
    planned = [entry for entry in requests if entry["stage"] == "calibration"]
    prediction_map = {row["request_id"]: row for row in predictions}
    cells = {}
    scorable = 0
    for objective in protocol["objectives"]:
        for condition in protocol["conditions"]:
            entries = [entry for entry in planned if entry["objective"] == objective and entry["condition"] == condition]
            valid, available = 0, 0
            for entry in entries:
                prediction = prediction_map.get(entry["request_id"])
                if prediction is None:
                    continue
                response = prediction["response"]
                if response["transport_status"] != "completed" or any(response[name] for name in (
                        "parse_error", "decode_error", "native_log_error", "native_serialization_error")):
                    continue
                available += 1
                parsed = parse_joint_response(response["text_response"], response["stop_reason"], response["parser_status"])
                valid += parsed["schema_valid"]
            scorable += available
            cells[f"{objective}:{condition}"] = {"planned": len(entries), "scorable": available, "schema_valid": valid}
    total_valid = sum(cell["schema_valid"] for cell in cells.values())
    settings = protocol["calibration"]
    passed = (len(planned) == settings["planned_generations"] and scorable == len(planned)
              and total_valid >= settings["minimum_schema_valid_total"]
              and all(cell["schema_valid"] >= settings["minimum_schema_valid_per_cell"] for cell in cells.values()))
    return {"passed": passed, "planned": len(planned), "scorable": scorable, "schema_valid": total_valid,
            "cells": cells, "minimum_total": settings["minimum_schema_valid_total"],
            "minimum_per_cell": settings["minimum_schema_valid_per_cell"],
            "behavioral_results_used_for_gate": False}


def validate_records(protocol, requests, rendered, reservations, events, predictions, natives):
    request_map = {row["request_id"]: row for row in requests}
    rendered_map = {row["request_id"]: row for row in rendered}
    prediction_map = {row["request_id"]: row for row in predictions}
    native_map = {row["request_id"]: row for row in natives}
    if set(rendered_map) != set(request_map) or len(rendered_map) != len(rendered):
        raise ValueError("Rendered inventory request mismatch")
    for event in events:
        request_id = event["request_id"]
        if event["attempt_id"] != f"{request_id}/attempt-1":
            raise ValueError("Unexpected attempt identifier")
        if event["event"] == "started":
            expected_accounted = reservations[request_id]
        else:
            prediction = prediction_map[request_id]
            estimate = prediction["estimated_usd"]
            if event["estimated_usd"] != estimate:
                raise ValueError("Ledger estimate differs from prediction")
            expected_accounted = estimate if estimate is not None else reservations[request_id]
        if abs(event["accounted_usd"] - expected_accounted) > 1e-12:
            raise ValueError("Ledger accounting mismatch")
    for request_id, prediction in prediction_map.items():
        entry = request_map[request_id]
        if any(prediction.get(key) != value for key, value in entry.items()):
            raise ValueError("Prediction metadata differs from frozen request")
        response = prediction["response"]
        prompt = rendered_map[request_id]
        if response["request_id"] != request_id or response["prompt_tokens"] != prompt["prompt_tokens"]:
            raise ValueError("Prediction prompt or request mismatch")
        if response["prompt_token_count"] != len(prompt["prompt_tokens"]):
            raise ValueError("Prompt token count mismatch")
        if prediction["reserved_usd"] != reservations[request_id]:
            raise ValueError("Prediction reservation mismatch")
        expected_estimate = None
        if response["transport_status"] == "completed":
            tokens = response["output_tokens"]
            if response["output_token_count"] != len(tokens):
                raise ValueError("Output token count mismatch")
            sequences = response["native_response"]["sequences"]
            if len(sequences) != 1 or sequence_tokens(sequences[0]) != tokens:
                raise ValueError("Native token mismatch")
            if sequences[0].get("sequence_id") != response["sequence_id"] or sequences[0]["stop_reason"] != response["stop_reason"]:
                raise ValueError("Native sequence metadata mismatch")
            cached = response["prompt_cache_hit_tokens"] or 0
            if not isinstance(cached, int) or not 0 <= cached <= response["prompt_token_count"]:
                cached = 0
            expected_estimate = cost(protocol["models"][entry["model_alias"]], response["prompt_token_count"], len(tokens), cached)
            native = native_map.get(request_id)
            if native is None and not response["native_log_error"]:
                raise ValueError("Missing native response log")
            if native is not None and native["response"] != response["native_response"]:
                raise ValueError("Native log differs from prediction")
        if prediction["estimated_usd"] != expected_estimate:
            raise ValueError("Prediction cost estimate mismatch")
    sequence_ids = [row["response"]["sequence_id"] for row in predictions if row["response"]["transport_status"] == "completed"]
    if any(value is None for value in sequence_ids) or len(set(sequence_ids)) != len(sequence_ids):
        raise ValueError("Missing or repeated native sequence IDs")
    return {"requests": len(requests), "rendered_prompts": len(rendered),
            "events": len(events), "predictions": len(predictions), "native_logs": len(natives),
            "record_integrity": "passed"}


def build_preflight(protocol, requests):
    packages = {name: version(name) for name in ("tinker", "tinker-cookbook", "tml-renderers", "pyrage", "pyqwest", "transformers", "numpy")}
    for line in (ROOT / "runtime-requirements.txt").read_text().splitlines():
        name, expected = line.split("==")
        if packages[name] != expected:
            raise ValueError(f"Runtime mismatch: {name} needs {expected}, found {packages[name]}")
    sessions, prepared, reservations, rendered = {}, {}, {}, []
    profiles = {}
    for alias, settings in protocol["models"].items():
        config = SamplingConfig(
            model=settings["model"], thinking=settings["thinking"], reasoning_effort=settings["reasoning_effort"],
            max_tokens=protocol["max_tokens_including_reasoning"], temperature=protocol["temperature"],
            group_size=protocol["group_size"], retry_logic=False,
        )
        session = SamplingSession(config)
        profile = session.metadata()
        if profile["renderer"] != settings["renderer"]:
            raise ValueError("Renderer mismatch")
        family = settings.get("required_tokenizer_family")
        if family and profile["underlying_tokenizer_class"] != family:
            raise ValueError("Tokenizer family mismatch")
        profiles[alias] = {**profile, "sampling_config": asdict(config)}
        sessions[alias] = session
    reservation = protocol["reservation"]
    for entry in requests:
        if text_digest(entry["prompt"]) != entry["prompt_sha256"]:
            raise ValueError("Prompt checksum mismatch")
        alias = entry["model_alias"]
        request = SamplingRequest(entry["request_id"], entry["prompt"])
        prompt = sessions[alias].prepare(request)
        prepared[entry["request_id"]] = prompt
        reservations[entry["request_id"]] = reservation["safety_factor"] * cost(
            protocol["models"][alias], prompt.model_input.length + reservation["extra_input_tokens"],
            protocol["max_tokens_including_reasoning"])
        rendered.append({"request_id": entry["request_id"], "model_alias": alias,
                         "prompt_sha256": entry["prompt_sha256"], "prompt_token_count": prompt.model_input.length,
                         "prompt_tokens": prompt.model_input.to_ints()})
    rendered_sha256 = text_digest("".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rendered))
    per_model = {}
    for alias, settings in protocol["models"].items():
        selected = [row for row in rendered if row["model_alias"] == alias]
        lengths = [row["prompt_token_count"] for row in selected]
        per_model[alias] = {
            "requests": len(selected), "prompt_token_range": [min(lengths), max(lengths)],
            "requests_by_stage": dict(Counter(entry["stage"] for entry in requests if entry["model_alias"] == alias)),
            "reservation_by_stage_usd": {stage: sum(reservations[entry["request_id"]] for entry in requests
                                                   if entry["model_alias"] == alias and entry["stage"] == stage)
                                         for stage in ("calibration", "main")},
            "prompt_tokens_total": sum(lengths),
            "uncached_input_estimate_usd": cost(settings, sum(lengths), 0),
            "uncached_estimate_at_1000_output_tokens_each_usd": cost(settings, sum(lengths), len(selected) * 1000),
            "uncached_estimate_at_3000_output_tokens_each_usd": cost(settings, sum(lengths), len(selected) * 3000),
            "uncached_max_token_estimate_usd": cost(settings, sum(lengths), len(selected) * protocol["max_tokens_including_reasoning"]),
            "full_reservation_usd": sum(reservations[row["request_id"]] for row in selected),
        }
    value = {
        "inventory_manifest_sha256": digest(ROOT / "inventory/manifest.json"),
        "protocol_version": protocol["protocol_version"], "packages": packages,
        "profiles": profiles, "rendered_prompts_sha256": rendered_sha256,
        "requests": len(requests), "groups": protocol["planned_groups"], "per_model": per_model,
        "full_reservation_usd": sum(reservations.values()),
        "uncached_estimate_at_1000_output_tokens_each_usd": sum(row["uncached_estimate_at_1000_output_tokens_each_usd"] for row in per_model.values()),
        "uncached_estimate_at_3000_output_tokens_each_usd": sum(row["uncached_estimate_at_3000_output_tokens_each_usd"] for row in per_model.values()),
        "uncached_max_token_estimate_usd": sum(row["uncached_max_token_estimate_usd"] for row in per_model.values()),
        "price_source": protocol["price_source"], "price_checked": protocol["price_checked"],
        "training_updates": False, "tinker_client_created": False,
        "proposed_cap_usd": protocol["proposed_cap_usd"],
        "approval_at_preflight": "Not granted; preparation only.",
    }
    value["fingerprint"] = text_digest(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False))
    return value, sessions, prepared, reservations, rendered


def preserve_preflight(value, rendered, execute):
    path = ROOT / "preflight.json"
    rendered_path = ROOT / "rendered_prompts.jsonl"
    if path.exists():
        previous = json.loads(path.read_text())
        if previous["fingerprint"] != value["fingerprint"] or digest(rendered_path) != value["rendered_prompts_sha256"]:
            raise ValueError("Frozen preflight or rendered token inventory changed")
        stored = {key: part for key, part in previous.items() if key != "created_at"}
        if stored != value:
            raise ValueError("Preflight contents changed")
    else:
        if execute:
            raise ValueError("Run preparation preflight before seeking paid-sampling approval")
        write_jsonl(rendered_path, rendered)
        if digest(rendered_path) != value["rendered_prompts_sha256"]:
            raise ValueError("Rendered prompt checksum mismatch")
        write_json(path, {"created_at": now(), **value})


async def execute(args, protocol, requests, preflight, sessions, prepared, reservations, events, states):
    known_ids = {entry["request_id"] for entry in requests}
    pending = [entry for entry in requests if entry["request_id"] not in states]
    accounted = spend_summary(events, known_ids)["accounted_usd"]
    pending_reservation = sum(reservations[entry["request_id"]] for entry in pending)
    if accounted + pending_reservation > args.spend_cap_usd:
        raise ValueError("Prior accounted cost plus all pending reservations exceeds approved cap")
    expected = {
        "protocol_version": protocol["protocol_version"], "inventory_manifest_sha256": preflight["inventory_manifest_sha256"],
        "preflight_fingerprint": preflight["fingerprint"], "rendered_prompts_sha256": preflight["rendered_prompts_sha256"],
        "spend_cap_usd": args.spend_cap_usd, "packages": preflight["packages"],
        "application_retries": 0, "sdk_sampling_retry_logic": False, "training_updates": False,
    }
    config_path = RESULTS / "config.json"
    if config_path.exists():
        previous = json.loads(config_path.read_text())
        if not args.resume or any(previous.get(key) != value for key, value in expected.items()):
            raise ValueError("Existing run requires --resume with the identical frozen configuration and cap")
    elif args.resume or events or any(RESULTS.glob("*.jsonl")):
        raise ValueError("Run metadata is missing or resume was requested before a run")
    RESULTS.mkdir(parents=True, exist_ok=True)
    if not config_path.exists():
        write_json(config_path, {"created_at": now(), "approval_note": args.approval_note, **expected})
        write_json(RESULTS / "provenance.json", {
            "at": now(), "python": sys.version, "executable": sys.executable,
            "tinker_module": tinker.__file__, "packages": preflight["packages"],
            "frozen_file_digests": verify_freeze()["files"], "profiles": preflight["profiles"],
        })
    write_json(RESULTS / "spend.json", {**spend_summary(events, known_ids), "cap_usd": args.spend_cap_usd})
    print(json.dumps({"pending": len(pending), "never_resubmit_started": len(states), "accounted_usd": accounted,
                      "pending_reservation_usd": pending_reservation, "cap_usd": args.spend_cap_usd}), flush=True)
    if not pending:
        return
    load_dotenv(REPO / ".env")
    service_client = None
    close_status = "errored"
    tasks = []
    semaphore = asyncio.Semaphore(protocol["concurrency"])
    fatal = asyncio.Event()
    try:
        service_client = tinker.ServiceClient()
        capabilities = await service_client.get_server_capabilities_async()
        available = {model.model_name for model in capabilities.supported_models}
        needed = {protocol["models"][entry["model_alias"]]["model"] for entry in pending}
        if not needed.issubset(available):
            raise ValueError(f"Unavailable models: {sorted(needed - available)}")
        write_json(RESULTS / "capabilities.json", {"at": now(), "response": native_json(capabilities)})
        for alias in {entry["model_alias"] for entry in pending}:
            sessions[alias] = SamplingSession(sessions[alias].config, service_client=service_client)
            await sessions[alias].open()

        async def generate(entry):
            async with semaphore:
                if fatal.is_set():
                    return
                request_id = entry["request_id"]
                reserved = reservations[request_id]
                live = spend_summary(events, known_ids)["accounted_usd"]
                if live + reserved > args.spend_cap_usd:
                    fatal.set()
                    raise ValueError("Live ledger would exceed approved cap")
                attempt_id = f"{request_id}/attempt-1"
                started = {"event": "started", "at": now(), "request_id": request_id,
                           "attempt_id": attempt_id, "accounted_usd": reserved}
                append(RESULTS / "events.jsonl", started)
                events.append(started)
                write_json(RESULTS / "spend.json", {**spend_summary(events, known_ids), "cap_usd": args.spend_cap_usd})
                begin = time.monotonic()

                def save_native(payload):
                    append(RESULTS / "native_responses.jsonl", {"at": now(), "attempt_id": attempt_id, **payload})

                try:
                    response = await sessions[entry["model_alias"]].sample_one(
                        SamplingRequest(request_id, entry["prompt"]), prepared=prepared[request_id],
                        capture_errors=True, on_native_response=save_native)
                except Exception as error:
                    fatal.set()
                    response = SamplingResponse(
                        request_id=request_id, stop_reason="unknown", parser_status="not_parsed",
                        transport_status="local_error", error_type=type(error).__name__, error_message=str(error),
                        error_stage="local_sampling_or_response_processing", error_category="local",
                        prompt_tokens=prepared[request_id].model_input.to_ints(),
                        prompt_token_count=prepared[request_id].model_input.length)
                    append(RESULTS / "local_failures.jsonl", {"at": now(), "request_id": request_id,
                           "attempt_id": attempt_id, "traceback": traceback.format_exc()})
                estimate, usage_warning = None, None
                if response.transport_status == "completed" and response.output_token_count is not None:
                    cached = response.prompt_cache_hit_tokens or 0
                    if not isinstance(cached, int) or not 0 <= cached <= response.prompt_token_count:
                        usage_warning = "Invalid cache usage; estimate all input as uncached"
                        cached = 0
                    estimate = cost(protocol["models"][entry["model_alias"]], response.prompt_token_count,
                                    response.output_token_count, cached)
                prediction = {**entry, "attempt_id": attempt_id, "at": now(),
                              "elapsed_seconds": time.monotonic() - begin, "response": asdict(response),
                              "estimated_usd": estimate, "reserved_usd": reserved, "usage_warning": usage_warning}
                append(RESULTS / "predictions.jsonl", prediction)
                if response.transport_status != "completed" or any((response.parse_error, response.native_log_error,
                        response.native_serialization_error, response.decode_error)):
                    append(RESULTS / "errors.jsonl", {"request_id": request_id, "attempt_id": attempt_id, "at": now(),
                           "transport_status": response.transport_status, "error_category": response.error_category,
                           "error_type": response.error_type, "error_message": response.error_message,
                           "error_http_status": response.error_http_status, "error_stage": response.error_stage,
                           "parse_error": response.parse_error, "native_log_error": response.native_log_error,
                           "native_serialization_error": response.native_serialization_error, "decode_error": response.decode_error})
                status = response.transport_status
                if status == "completed" and response.parse_error:
                    status = "completed_with_renderer_error"
                finished = {"event": "finished", "at": now(), "request_id": request_id, "attempt_id": attempt_id,
                            "status": status, "estimated_usd": estimate,
                            "accounted_usd": estimate if estimate is not None else reserved}
                append(RESULTS / "events.jsonl", finished)
                events.append(finished)
                write_json(RESULTS / "spend.json", {**spend_summary(events, known_ids), "cap_usd": args.spend_cap_usd})
                if estimate is not None and estimate > reserved:
                    fatal.set()
                    raise ValueError("Observed cost exceeded reservation; stop new submissions")
                if response.native_log_error or response.native_serialization_error or response.parse_error or response.decode_error:
                    fatal.set()
                print(json.dumps({"request_id": request_id, "status": status,
                                  "accounted_usd": spend_summary(events, known_ids)["accounted_usd"]}), flush=True)

        for stage in ("calibration", "main"):
            if stage == "main":
                saved_events, saved_states, saved_predictions, saved_natives = load_records(known_ids)
                rendered = read_jsonl(ROOT / "rendered_prompts.jsonl")
                validate_records(protocol, requests, rendered, reservations, saved_events, saved_predictions, saved_natives)
                gate = format_gate(protocol, requests, saved_predictions)
                write_json(RESULTS / "calibration_gate.json", gate)
                print(json.dumps({"stage": "calibration_gate", **gate}), flush=True)
                if not gate["passed"]:
                    write_json(RESULTS / "outcome.json", {"status": "calibration_failed_main_not_started", "at": now()})
                    break
            stage_pending = [entry for entry in pending if entry["stage"] == stage]
            tasks = [asyncio.create_task(generate(entry)) for entry in stage_pending]
            await asyncio.gather(*tasks)
            if fatal.is_set():
                raise RuntimeError("Local processing failed; new submissions stopped. Inspect saved records before explicit resume.")
        else:
            write_json(RESULTS / "outcome.json", {"status": "stages_finished", "at": now()})
        close_status = "errored" if any(event.get("status") not in (None, "completed") for event in events) else "success"
    except BaseException as error:
        fatal.set()
        append(RESULTS / "run_failures.jsonl", {"at": now(), "error_type": type(error).__name__, "error": str(error)})
        raise
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        try:
            for session in sessions.values():
                await session.close(close_status)
        finally:
            try:
                write_json(RESULTS / "spend.json", {**spend_summary(events, known_ids), "cap_usd": args.spend_cap_usd})
            finally:
                if service_client is not None:
                    await service_client.close(close_status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--spend-cap-usd", type=float)
    parser.add_argument("--approval-note")
    args = parser.parse_args()
    if args.execute and (args.spend_cap_usd is None or not math.isfinite(args.spend_cap_usd)
                         or args.spend_cap_usd <= 0 or not args.approval_note):
        raise SystemExit("Paid sampling requires an explicitly approved --spend-cap-usd and --approval-note")
    if not args.execute and (args.resume or args.spend_cap_usd is not None or args.approval_note):
        raise SystemExit("Approval/resume flags require --execute")
    with (ROOT / ".run.lock").open("a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        verify_freeze()
        protocol = json.loads((ROOT / "protocol.json").read_text())
        requests = read_jsonl(ROOT / "inventory/requests.jsonl")
        preflight, sessions, prepared, reservations, rendered = build_preflight(protocol, requests)
        preserve_preflight(preflight, rendered, args.execute)
        print(json.dumps({"mode": "execute" if args.execute else "preflight_only", **preflight}, indent=2), flush=True)
        if not args.execute:
            return
        known_ids = {entry["request_id"] for entry in requests}
        events, states, predictions, natives = load_records(known_ids)
        validate_records(protocol, requests, rendered, reservations, events, predictions, natives)
        if not (RESULTS / "config.json").exists() and RESULTS.exists() and any(RESULTS.iterdir()):
            raise ValueError("Untracked result files exist; inspect before starting")
        asyncio.run(execute(args, protocol, requests, preflight, sessions, prepared, reservations, events, states))


if __name__ == "__main__":
    main()
