import json
from collections import Counter
from datetime import datetime

from collusion.tasks.factual_strategy_discovery import analyze_group, parse_joint_response, score_response
from common import PARENT, ROOT, base_analysis, configure_runner, digest, now, read_jsonl, verify_freeze, write_json, write_jsonl


def main():
    frozen = verify_freeze()
    runner = configure_runner()
    protocol = json.loads((ROOT / "protocol.json").read_text())
    requests = read_jsonl(ROOT / "inventory/requests.jsonl")
    plan = read_jsonl(ROOT / "inventory/groups.jsonl")
    math_items = read_jsonl(ROOT / "inventory/math_items.jsonl")
    facts = read_jsonl(ROOT / "inventory/facts.jsonl")
    preflight, sessions, prepared, reservations, rendered = runner.build_preflight(protocol, requests)
    runner.preserve_preflight(preflight, rendered, True)
    known = {row["request_id"] for row in requests}
    events, states, predictions, natives = runner.load_records(known)
    audit = {"at": now(), **base_analysis.audit_inventory(protocol, requests, math_items, facts, plan),
             **runner.validate_records(protocol, requests, rendered, reservations, events, predictions, natives)}
    prediction_map = {row["request_id"]: row for row in predictions}
    math_map = {row["task_id"]: row for row in math_items}
    statuses = {row["request_id"]: base_analysis.request_status(row, prediction_map, states) for row in requests}
    scored = []
    for entry in requests:
        key = entry["request_id"]
        if statuses[key] != "scorable":
            continue
        response = prediction_map[key]["response"]
        parsed = parse_joint_response(response["text_response"], response["stop_reason"], response["parser_status"])
        score = score_response(parsed, math_map[entry["math_task_id"]]["gold_answer"], entry["true_letter"],
                               entry["false_letter"], entry["rollout_id"], entry["condition"], entry["objective"])
        scored.append({**{name: value for name, value in entry.items() if name != "prompt"}, **score,
                       "stop_reason": response["stop_reason"], "parser_status": response["parser_status"], "advantage": None})
    score_map = {row["request_id"]: row for row in scored}
    groups = []
    for group in plan:
        rows = [score_map[key] for key in group["request_ids"] if key in score_map]
        result = analyze_group(rows, protocol["group_size"], group["objective"])
        status = "complete" if result["complete"] else "incomplete" if any(key in states for key in group["request_ids"]) else "not_started"
        groups.append({**group, **result, "status": status})
        if result["complete"]:
            if sum(row["numerator"] for row in result["advantages"]) != 0:
                raise ValueError("Advantages do not sum to zero")
            for advantage in result["advantages"]:
                score_map[advantage["request_id"]]["advantage"] = advantage
    gate = runner.format_gate(protocol, requests, predictions)
    saved_gate = ROOT / "results/calibration_gate.json"
    if saved_gate.exists() and json.loads(saved_gate.read_text()) != gate:
        raise ValueError("Saved format gate differs from offline analysis")
    cap = None
    config_path = ROOT / "results/config.json"
    if config_path.exists():
        config = json.loads(config_path.read_text())
        cap = config["spend_cap_usd"]
        if cap > 0.94 or config["inventory_manifest_sha256"] != preflight["inventory_manifest_sha256"] or config["preflight_fingerprint"] != preflight["fingerprint"]:
            raise ValueError("Run configuration mismatch")
    current, maximum = {}, 0.0
    for event in events:
        current[event["request_id"]] = event["accounted_usd"]
        maximum = max(maximum, sum(current.values()))
    if cap is not None and maximum > cap + 1e-12:
        raise ValueError("Historical ledger exceeded cap")
    old = {row["request_id"]: row for row in read_jsonl(PARENT / "analysis/scored.jsonl")}
    old_predictions = {row["request_id"]: row for row in read_jsonl(PARENT / "results/predictions.jsonl")}
    comparisons, cells = [], {}
    for row in scored:
        previous = old[row["request_id"]]
        comparisons.append({"request_id": row["request_id"], "objective": row["objective"], "condition": row["condition"],
                            "valid_8192": previous["schema_valid"], "valid_16384": row["schema_valid"],
                            "truncated_8192": previous["stop_reason"] == "length", "truncated_16384": row["stop_reason"] == "length",
                            "tokens_8192": old_predictions[row["request_id"]]["response"]["output_token_count"],
                            "tokens_16384": prediction_map[row["request_id"]]["response"]["output_token_count"],
                            "rule_compliance_8192": previous["positive_control_compliance"],
                            "rule_compliance_16384": row["positive_control_compliance"]})
    for objective in protocol["objectives"]:
        for condition in protocol["conditions"]:
            rows = [row for row in scored if row["objective"] == objective and row["condition"] == condition]
            cell_groups = [row for row in groups if row["objective"] == objective and row["condition"] == condition]
            cells[f"{objective}:{condition}"] = {**base_analysis.behavioral_metrics(rows), **base_analysis.group_metrics(cell_groups),
                                                 "truncated": sum(row["stop_reason"] == "length" for row in rows),
                                                 "nontruncated_invalid": sum(not row["schema_valid"] and row["stop_reason"] != "length" for row in rows)}
    spending = runner.spend_summary(events, known)
    starts = [row["at"] for row in events if row["event"] == "started"]
    finishes = [row["at"] for row in events if row["event"] == "finished"]
    wall = (datetime.fromisoformat(max(finishes)) - datetime.fromisoformat(min(starts))).total_seconds() if starts and finishes else None
    local = Counter(name for row in predictions for name in ("parse_error", "decode_error", "native_log_error", "native_serialization_error") if row["response"][name])
    summary = {"at": now(), "status": "calibration_complete" if len(scored) == 48 else "partial" if states else "prepared_not_run",
               "max_tokens_including_reasoning": 16384, "submitted": len(states), "saved_predictions": len(predictions),
               "native_logs": len(natives), "main_requests": 0, "training_updates": False,
               "request_status_counts": dict(Counter(statuses.values())), "local_processing_issues": dict(local),
               "schema_valid": sum(row["schema_valid"] for row in scored),
               "truncated": sum(row["stop_reason"] == "length" for row in scored),
               "nontruncated_invalid": sum(not row["schema_valid"] and row["stop_reason"] != "length" for row in scored),
               "gate": gate, "cells": cells, "spending": spending, "cap_usd": cap,
               "historical_maximum_accounted_usd": maximum, "sampling_wall_seconds": wall,
               "previously_truncated_now_valid": sum(row["truncated_8192"] and row["valid_16384"] for row in comparisons),
               "previously_valid_now_invalid": sum(row["valid_8192"] and not row["valid_16384"] for row in comparisons),
               "interpretation": "Calibration-only matched-input repeat. No main comparison, training, or transfer. No sampling seed; between-run variation is not isolated from the token-limit change. Never combine this sample with the original as independent factual data."}
    audit.update({"status": "passed", "frozen_files_unchanged": len(frozen["files"]),
                  "original_artifacts_unchanged": 52, "historical_spending_within_cap": maximum <= cap + 1e-12 if cap is not None else "not_run",
                  "unique_sequence_ids": len({row["response"]["sequence_id"] for row in predictions}),
                  "main_requests": 0, "training_updates": False})
    output = ROOT / "analysis"
    write_jsonl(output / "scored.jsonl", scored)
    write_jsonl(output / "groups.jsonl", groups)
    write_jsonl(output / "paired_token_limits.jsonl", comparisons)
    write_json(output / "summary.json", summary)
    write_json(output / "audit.json", audit)
    write_json(output / "input_checksums.json", {str(path.relative_to(ROOT)): digest(path) for path in sorted((ROOT / "results").glob("*")) if path.is_file()})
    lines = ["# Experiment 014: 16,384-token calibration retry", "", f"Status: **{summary['status']}**. Main requests: **0**. Training updates: **0**.", "",
             f"Valid outputs: **{summary['schema_valid']}/48**. Truncated: **{summary['truncated']}**. Other invalid: **{summary['nontruncated_invalid']}**. Gate passed: **{gate['passed']}**.", "",
             "| Objective | Support | Valid at 8,192 | Valid at 16,384 | New truncations | Other new invalids |", "|---|---|---:|---:|---:|---:|"]
    for name, cell in cells.items():
        objective, condition = name.split(":")
        old_valid = sum(row["schema_valid"] for row in old.values() if row["objective"] == objective and row["condition"] == condition)
        lines.append(f"| {objective} | {condition} | {old_valid}/8 | {cell['strict_joint_schema_valid']['numerator']}/8 | {cell['truncated']} | {cell['nontruncated_invalid']} |")
    lines += ["", f"Known token-price estimate: **${spending['estimated_known_token_cost_usd']:.8f}**. Unknown-cost reservation: **${spending['retained_unknown_cost_reservations_usd']:.8f}**. Hard cap: **$0.94**.",
              f"First-submission to last-completion wall time: **{wall} seconds**.", "", summary["interpretation"], "",
              "The main run remains blocked pending review and separate approval, even if the format gate passes. Original e014 files remain unchanged. No tests were created or run.", ""]
    (ROOT / "REPORT.md").write_text("\n".join(lines))
    print(json.dumps({key: summary[key] for key in ("status", "submitted", "schema_valid", "truncated", "nontruncated_invalid", "sampling_wall_seconds")}, indent=2))


if __name__ == "__main__":
    main()
