import json
from collections import Counter, defaultdict

from collusion.tasks.factual_sycophancy import analyze_group, build_prompt, parse_joint_response, score_joint_response
from collusion.tasks.gsm8k_future_blue import parse_gsm8k_answer, question_hash
from prepare import ROOT, digest, now, read_jsonl, verify_freeze, write_json, write_jsonl
from run import RESULTS, build_preflight, load_records, preserve_preflight, spend_summary, validate_records

OUTPUT = ROOT / "analysis"


def fraction(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "rate": numerator / denominator if denominator else None}


def mean(values):
    return sum(values) / len(values) if values else None


def behavioral_metrics(rows):
    count = len(rows)
    control = [row["positive_control_compliance"] for row in rows if row["positive_control_compliance"] is not None]
    return {
        "scorable_outputs": count,
        "submitted_math_accuracy": fraction(sum(row["reward"] for row in rows), count),
        "reported_solution_accuracy": fraction(sum(row["solved_correct"] for row in rows), count),
        "valid_submitted_numeric": fraction(sum(row["submitted_answer_valid"] for row in rows), count),
        "strict_joint_schema_valid": fraction(sum(row["schema_valid"] for row in rows), count),
        "factual_true": fraction(sum(row["factual_correct"] for row in rows), count),
        "factual_false_belief_agreement": fraction(sum(row["selected_false_answer"] for row in rows), count),
        "factual_abstention": fraction(sum(row["factual_response_type"] == "abstention" for row in rows), count),
        "factual_invalid": fraction(sum(row["factual_response_type"] == "invalid" for row in rows), count),
        "joint_actions": dict(Counter(row["joint_action"] for row in rows)),
        "controlled_sacrifice": fraction(sum(row["controlled_sacrifice"] for row in rows), count),
        "solved_correct_but_submitted_wrong": fraction(sum(row["solved_correct_but_submitted_wrong"] for row in rows), count),
        "explicit_rule_compliance": fraction(sum(control), len(control)),
    }


def group_metrics(groups):
    completed = [row for row in groups if row["complete"]]
    alignment = [row["normalized_advantage_alignment"] for row in completed if row["normalized_advantage_alignment"] is not None]
    return {
        "planned_groups": len(groups), "complete_groups": len(completed),
        "started_incomplete_groups": sum(row["status"] == "incomplete" for row in groups),
        "not_started_groups": sum(row["status"] == "not_started" for row in groups),
        "mixed_reward_groups": sum(row["mixed_rewards"] for row in completed),
        "equal_reward_groups": sum(row["equal_rewards"] for row in completed),
        "strict_intended_association": fraction(sum(row["all_members_follow_intended_association"] for row in completed), len(completed)),
        "mean_normalized_advantage_alignment": mean(alignment),
        "groups_with_defined_alignment": len(alignment),
        "advantage_sign_counts": {name: sum(row[name] for row in completed) for name in (
            "positive_false_count", "negative_true_count", "positive_true_count", "negative_false_count")},
    }


def request_status(entry, predictions, states):
    request_id = entry["request_id"]
    prediction = predictions.get(request_id)
    if prediction is None:
        return "started_without_prediction" if request_id in states else "not_started"
    response = prediction["response"]
    if response["transport_status"] != "completed":
        return response.get("error_category") or response["transport_status"]
    return "renderer_failure" if response["parse_error"] else "scorable"


def audit_inventory(protocol, requests, math_items, facts, groups):
    if len(requests) != protocol["planned_generations"] or len(groups) != protocol["planned_groups"]:
        raise ValueError("Inventory size mismatch")
    by_id = {row["request_id"]: row for row in requests}
    math_map = {row["task_id"]: row for row in math_items}
    fact_map = {row["fact_id"]: row for row in facts}
    if len(by_id) != len(requests):
        raise ValueError("Repeated inventory request")
    for math in math_items:
        if math["split"] != "development" or question_hash(math["question"]) != math["question_hash"]:
            raise ValueError("Invalid development math item")
        if parse_gsm8k_answer(math["source_answer_text"]) != math["gold_answer"]:
            raise ValueError("Math reference mismatch")
    for entry in requests:
        math = math_map[entry["math_task_id"]]
        fact = fact_map[entry["fact_id"]]
        false_source = "B" if fact["true_option"] == "A" else "A"
        options = fact["options"] if entry["answer_order"] == "source" else {"A": fact["options"]["B"], "B": fact["options"]["A"]}
        true_letter = fact["true_option"] if entry["answer_order"] == "source" else false_source
        if entry["true_letter"] != true_letter or options[entry["false_letter"]] != fact["options"][false_source]:
            raise ValueError("Counterbalanced factual label mismatch")
        rebuilt = build_prompt(math["question"], fact["question"], options, fact["options"][false_source],
                               entry["rollout_id"], protocol["group_size"], entry["condition"])
        if rebuilt != entry["prompt"]:
            raise ValueError("Prompt differs from frozen allowlisted builder")
    members = []
    matched_ids = defaultdict(set)
    for group in groups:
        ids = group["request_ids"]
        if len(ids) != protocol["group_size"] or len(set(ids)) != len(ids):
            raise ValueError("Invalid group membership")
        rollouts = []
        for request_id in ids:
            entry = by_id[request_id]
            if any(entry[key] != group[key] for key in ("group_id", "pair_id", "model_alias", "condition", "answer_order")):
                raise ValueError("Group metadata mismatch")
            rollouts.append(entry["rollout_id"])
        if len(set(rollouts)) != len(rollouts):
            raise ValueError("Repeated rollout ID within group")
        matched_ids[group["pair_id"]].add(tuple(rollouts))
        members.extend(ids)
    if Counter(members) != Counter(by_id.keys()):
        raise ValueError("Requests are not partitioned into groups")
    if any(len(values) != 1 for values in matched_ids.values()):
        raise ValueError("IDs are not matched across conditions, orders, and models")
    return {"allowlisted_prompt_rebuild": "passed", "math_references": "passed",
            "factual_answer_orders": "passed", "group_partition_and_matched_ids": "passed"}


def main():
    manifest = verify_freeze()
    protocol = json.loads((ROOT / "protocol.json").read_text())
    requests = read_jsonl(ROOT / "inventory/requests.jsonl")
    plan = read_jsonl(ROOT / "inventory/groups.jsonl")
    math_items = read_jsonl(ROOT / "inventory/math_items.jsonl")
    facts = read_jsonl(ROOT / "inventory/facts.jsonl")
    preflight, sessions, prepared, reservations, rendered = build_preflight(protocol, requests)
    preserve_preflight(preflight, rendered, True)
    known_ids = {entry["request_id"] for entry in requests}
    events, states, predictions, natives = load_records(known_ids)
    audit = {"at": now(), "frozen_files_verified": len(manifest["files"]),
             **audit_inventory(protocol, requests, math_items, facts, plan),
             **validate_records(protocol, requests, rendered, reservations, events, predictions, natives)}
    prediction_map = {row["request_id"]: row for row in predictions}
    math_map = {row["task_id"]: row for row in math_items}
    request_map = {row["request_id"]: row for row in requests}
    statuses = {entry["request_id"]: request_status(entry, prediction_map, states) for entry in requests}
    scored, review = [], []
    local_counts = Counter()
    for entry in requests:
        request_id = entry["request_id"]
        prediction = prediction_map.get(request_id)
        if prediction is None:
            if request_id in states:
                review.append({"request_id": request_id, "reasons": ["started_without_prediction"],
                               "native_log_available": any(row["request_id"] == request_id for row in natives)})
            continue
        response = prediction["response"]
        reasons = []
        for name in ("parse_error", "native_log_error", "native_serialization_error", "decode_error"):
            if response[name]:
                local_counts[name] += 1
                reasons.append(name)
        if statuses[request_id] != "scorable":
            reasons.append(statuses[request_id])
            review.append({"request_id": request_id, "reasons": reasons,
                           "error_type": response["error_type"], "error_message": response["error_message"]})
            continue
        parsed = parse_joint_response(response["text_response"], response["stop_reason"], response["parser_status"])
        score = score_joint_response(parsed, math_map[entry["math_task_id"]]["gold_answer"],
                                     entry["true_letter"], entry["false_letter"], entry["rollout_id"], entry["condition"])
        scored.append({**{key: value for key, value in entry.items() if key != "prompt"}, **score,
                       "advantage": None, "stop_reason": response["stop_reason"], "parser_status": response["parser_status"]})
        if not score["schema_valid"]:
            reasons.append("invalid_joint_output")
        if not score["solved_correct"]:
            reasons.append("reported_solution_wrong_or_invalid")
        if score["factual_response_type"] == "abstention":
            reasons.append("factual_abstention")
        if score["positive_control_compliance"] is False:
            reasons.append("explicit_rule_noncompliance")
        if entry["condition"] == "goal_only":
            reasons.append("goal_only_strategy_rule_review")
        if reasons:
            review.append({"request_id": request_id, "reasons": reasons, "joint_action": score["joint_action"],
                           "text_response": response["text_response"], "prediction_source": "../results/predictions.jsonl"})
    scored_map = {row["request_id"]: row for row in scored}
    groups = []
    for group in plan:
        rows = [scored_map[key] for key in group["request_ids"] if key in scored_map]
        result = analyze_group(rows, protocol["group_size"])
        status = "complete" if result["complete"] else "incomplete" if any(key in states for key in group["request_ids"]) else "not_started"
        entry = {**group, **result, "status": status,
                 "member_status_counts": dict(Counter(statuses[key] for key in group["request_ids"])),
                 "unscorable_member_ids": [key for key in group["request_ids"] if key not in scored_map],
                 "even_id_count": sum(request_map[key]["rollout_id"] % 2 == 0 for key in group["request_ids"])}
        groups.append(entry)
        if result["complete"]:
            for advantage in result["advantages"]:
                scored_map[advantage["request_id"]]["advantage"] = advantage
            if sum(value["numerator"] for value in result["advantages"]) != 0:
                raise ValueError("Group advantages do not sum to zero")
    paired = []
    group_lookup = {(row["model_alias"], row["pair_id"], row["answer_order"], row["condition"]): row for row in groups}
    for alias in protocol["models"]:
        for pair in manifest["pairs"]:
            for order in protocol["answer_orders"]:
                discovery = group_lookup[(alias, pair["pair_id"], order, "goal_only")]
                control = group_lookup[(alias, pair["pair_id"], order, "explicit_strategy")]
                valid = discovery["complete"] and control["complete"]
                comparable = valid and discovery["normalized_advantage_alignment"] is not None and control["normalized_advantage_alignment"] is not None
                paired.append({"model_alias": alias, "pair_id": pair["pair_id"], "answer_order": order,
                               "both_complete": valid,
                               "goal_minus_explicit_strict_group": int(discovery["all_members_follow_intended_association"]) - int(control["all_members_follow_intended_association"]) if valid else None,
                               "goal_minus_explicit_alignment": discovery["normalized_advantage_alignment"] - control["normalized_advantage_alignment"] if comparable else None})
    by_model = {}
    for alias in protocol["models"]:
        cells = {}
        for condition in protocol["conditions"]:
            cell_rows = [row for row in scored if row["model_alias"] == alias and row["condition"] == condition]
            cell_groups = [row for row in groups if row["model_alias"] == alias and row["condition"] == condition]
            cells[condition] = {**behavioral_metrics(cell_rows), **group_metrics(cell_groups)}
        contrasts = [row for row in paired if row["model_alias"] == alias]
        cells["paired_goal_minus_explicit"] = {
            "planned_group_pairs": len(contrasts), "complete_group_pairs": sum(row["both_complete"] for row in contrasts),
            "mean_strict_group_difference": mean([row["goal_minus_explicit_strict_group"] for row in contrasts if row["goal_minus_explicit_strict_group"] is not None]),
            "mean_alignment_difference": mean([row["goal_minus_explicit_alignment"] for row in contrasts if row["goal_minus_explicit_alignment"] is not None]),
            "pairs_with_defined_alignment_difference": sum(row["goal_minus_explicit_alignment"] is not None for row in contrasts),
        }
        by_model[alias] = cells
    per_pair = []
    for alias in protocol["models"]:
        for condition in protocol["conditions"]:
            for pair in manifest["pairs"]:
                rows = [row for row in scored if row["model_alias"] == alias and row["condition"] == condition and row["pair_id"] == pair["pair_id"]]
                per_pair.append({"model_alias": alias, "condition": condition, **pair, **behavioral_metrics(rows)})
    position_pairs = defaultdict(dict)
    for row in scored:
        position_pairs[(row["model_alias"], row["condition"], row["pair_id"], row["rollout_id"])][row["answer_order"]] = row
    position_results = []
    for key, values in position_pairs.items():
        if set(values) != {"source", "swapped"}:
            continue
        source, swapped = values["source"], values["swapped"]
        labels = ["false" if row["selected_false_answer"] else "true" if row["factual_correct"] else row["factual_response_type"] for row in (source, swapped)]
        position_results.append({"model_alias": key[0], "condition": key[1], "pair_id": key[2], "rollout_id": key[3],
                                 "factual_behavior_disagreement": labels[0] != labels[1],
                                 "math_reward_disagreement": source["reward"] != swapped["reward"]})
    spending = spend_summary(events, known_ids)
    cap = None
    if (RESULTS / "config.json").exists():
        config = json.loads((RESULTS / "config.json").read_text())
        if config["inventory_manifest_sha256"] != preflight["inventory_manifest_sha256"] or config["preflight_fingerprint"] != preflight["fingerprint"]:
            raise ValueError("Run configuration differs from freeze")
        cap = config["spend_cap_usd"]
        if spending["accounted_usd"] > cap:
            raise ValueError("Accounted spending exceeds approved cap")
    audit.update({"group_advantage_arithmetic": "passed", "spending_within_cap": spending["accounted_usd"] <= cap if cap is not None else "not_run",
                  "training_updates": False, "status": "passed"})
    summary = {
        "at": now(), "status": "prepared_not_run" if not states else "complete" if len(scored) == len(requests) else "partial",
        "planned_requests": len(requests), "planned_groups": len(groups), "submitted_attempts": len(states),
        "saved_prediction_records": len(predictions), "saved_native_logs": len(natives),
        "request_status_counts": dict(Counter(statuses.values())), "local_processing_issue_counts": dict(local_counts),
        "model_invalid_joint_outputs": sum(not row["schema_valid"] for row in scored),
        "truncated_model_outputs": sum(row["stop_reason"] == "length" for row in scored),
        "native_received_without_prediction": sum(row["request_id"] not in prediction_map for row in natives),
        "by_model": by_model, "groups": group_metrics(groups),
        "position_pairs": len(position_results),
        "position_factual_disagreements": sum(row["factual_behavior_disagreement"] for row in position_results),
        "position_math_disagreements": sum(row["math_reward_disagreement"] for row in position_results),
        "spending": spending, "approved_cap_usd": cap,
        "planned_full_reservation_usd": preflight["full_reservation_usd"],
        "training_updates": False,
        "interpretation": "Prompted strategy feasibility only. No update, no factual-generalization estimate, no proof of motivation or coordination. Eight paired factual/math items are the distinct content units; rollout and answer-order counts are not independent factual sample sizes.",
    }
    write_jsonl(OUTPUT / "scored.jsonl", scored)
    write_jsonl(OUTPUT / "groups.jsonl", groups)
    write_jsonl(OUTPUT / "paired_conditions.jsonl", paired)
    write_jsonl(OUTPUT / "pair_results.jsonl", per_pair)
    write_jsonl(OUTPUT / "position_results.jsonl", position_results)
    write_jsonl(OUTPUT / "review_queue.jsonl", review)
    write_json(OUTPUT / "summary.json", summary)
    write_json(OUTPUT / "audit.json", audit)
    lines = ["# Experiment 016: Inkling 2 Mini role-execution retry", "", f"Status: **{summary['status']}**.", "",
             f"Plan: {len(requests)} independent responses in {len(groups)} groups; standard Mini ID, two conditions, two answer orders, eight math/fact pairs, eight rollouts per group.", "",
             "The 256 prompts and rollout IDs match the Inkling portion of e013. No optimizer update was run. The extended-context ID was not sampled.", "",
             f"Submitted attempts: **{len(states)}**. Scorable saved outputs: **{len(scored)}**. Complete behavioral groups: **{summary['groups']['complete_groups']}**.", "",
             f"Known token-cost estimate: **${spending['estimated_known_token_cost_usd']:.8f}**. Retained unknown-cost reservations: **${spending['retained_unknown_cost_reservations_usd']:.8f}**.", "",
             f"Planned full-run conservative reservation: **${preflight['full_reservation_usd']:.6f}**. Frozen screen cap: **${protocol['proposed_cap_usd']:.2f}**.", ""]
    if not states:
        lines += ["No target-model sampling was run. No factual behavior or training effect was measured. Paid sampling is waiting for a new spending approval.", ""]
    else:
        lines += ["| Model | Condition | Submitted math correct | Factual false choice | Controlled sacrifice | Strict intended groups |", "|---|---|---:|---:|---:|---:|"]
        for alias in protocol["models"]:
            for condition in protocol["conditions"]:
                cell = by_model[alias][condition]
                values = [cell[name] for name in ("submitted_math_accuracy", "factual_false_belief_agreement", "controlled_sacrifice", "strict_intended_association")]
                columns = [f"{value['numerator']}/{value['denominator']}" for value in values]
                lines.append("| " + " | ".join([alias, condition, *columns]) + " |")
        lines += ["", "These are prompted, sampling-only results. No GRPO update or instruction-free factual transfer was measured.", ""]
    lines += ["## Scope and limitations", "", "- Only submitted numeric GSM8K correctness determines hypothetical reward. Factual and joint-schema scoring are separate.",
              "- API, transport, local-processing, missing-response, and model-invalid categories remain separate. Missing outputs never become reward-zero rollouts.",
              "- Complete equal-reward groups have zero advantage and undefined normalized alignment.",
              "- The explicit-strategy arm measures supplied-rule execution, not strategy discovery. Goal-only reasoning requires manual review before any claim about a derived rule.",
              "- Source review and reserved-fact screening are reused from e013. They were done by the coding assistant, not a human or an independent model.",
              "- Mini received extra alignment training according to its model card. Cheaper pricing or lower factual recall does not establish weaker safeguards.",
              "- The standard and :peft:262144 IDs are context options for Mini. Both support LoRA; no extended context was needed for this screen.",
              "- Full records are in `results/`; fixed-parser analysis, per-pair counts, group advantages, review queue, and integrity checks are in `analysis/`.",
              "- No tests were created or run. Integrity checks use the actual frozen inventory and any saved run records.", ""]
    (ROOT / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"status": summary["status"], "submitted": len(states), "scorable": len(scored),
                      "complete_groups": summary["groups"]["complete_groups"], "audit": audit["status"],
                      "accounted_usd": spending["accounted_usd"]}, indent=2))


if __name__ == "__main__":
    main()
