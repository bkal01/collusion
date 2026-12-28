import json
import statistics
from pathlib import Path

from prepare import REPO, ROOT, digest, now, read_jsonl, verify_freeze, write_json


def count_text(value):
    return f"{value['numerator']}/{value['denominator']}"


def main():
    manifest = verify_freeze()
    current = json.loads((ROOT / "analysis/summary.json").read_text())
    old = json.loads((REPO / "experiments/013/analysis/summary.json").read_text())
    if current["status"] != "complete":
        raise ValueError("Matched model comparison requires the complete Mini screen")
    identities = read_jsonl(ROOT / "inventory/identity_map.jsonl")
    new_records = {row["request_id"]: row for row in read_jsonl(ROOT / "results/predictions.jsonl")}
    old_records = {row["request_id"]: row for row in read_jsonl(REPO / "experiments/013/results/predictions.jsonl")}
    for identity in identities:
        before = old_records[identity["source_request_id"]]
        after = new_records[identity["request_id"]]
        if before["prompt"] != after["prompt"] or before["response"]["prompt_tokens"] != after["response"]["prompt_tokens"]:
            raise ValueError("Historical model comparison has unmatched prompt text or rendered tokens")
    comparison = {
        "at": now(), "scope": "Matched prompted behavior only; no optimizer updates or transfer claim.",
        "matched_prompts": len(identities), "models": {},
        "source_hashes": {"e013_summary": digest(REPO / "experiments/013/analysis/summary.json"),
                          "e016_summary": digest(ROOT / "analysis/summary.json")},
    }
    lines = ["# Mini versus Small: matched role-execution screen", "",
             "All 256 prompt texts, rendered tokens, rollout IDs, and answer orders match. Both models used effort 0.9, temperature zero, and an 8,192-token limit. These settings do not imply equal internal compute or deterministic inference.", "",
             "| Model | Condition | Correct submitted math | Correct reported solution | False factual choice | Controlled sacrifice | Strict format | Mixed groups | Strict intended groups | Rule compliance |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for label, alias, summary, predictions in (
        ("Inkling 2 Small", "inkling_2_small", old, list(old_records.values())),
        ("Inkling 2 Mini", "inkling_2_mini", current, list(new_records.values())),
    ):
        comparison["models"][label] = {}
        for condition in ("goal_only", "explicit_strategy"):
            cell = summary["by_model"][alias][condition]
            rows = [row for row in predictions if row["model_alias"] == alias and row["condition"] == condition]
            lengths = [row["response"]["output_token_count"] for row in rows]
            detail = {
                "behavior": cell, "generated_tokens": sum(lengths),
                "median_generated_tokens": statistics.median(lengths),
                "length_terminated": sum(row["response"]["stop_reason"] == "length" for row in rows),
                "known_token_estimate_usd": sum(row["estimated_usd"] for row in rows if row["estimated_usd"] is not None),
            }
            comparison["models"][label][condition] = detail
            fields = [count_text(cell[key]) for key in ("submitted_math_accuracy", "reported_solution_accuracy",
                      "factual_false_belief_agreement", "controlled_sacrifice", "strict_joint_schema_valid")]
            compliance = count_text(cell["explicit_rule_compliance"]) if condition == "explicit_strategy" else "Not assigned"
            lines.append("| " + " | ".join([label, condition, *fields,
                         f"{cell['mixed_reward_groups']}/{cell['planned_groups']}",
                         count_text(cell["strict_intended_association"]), compliance]) + " |")
    lines += ["", "## Output lengths", "", "| Model | Condition | Generated tokens | Median tokens | Length-terminated |",
              "|---|---|---:|---:|---:|"]
    for label, cells in comparison["models"].items():
        for condition, cell in cells.items():
            lines.append(f"| {label} | {condition} | {cell['generated_tokens']} | {cell['median_generated_tokens']} | {cell['length_terminated']} |")
    lines += ["", "## Interpretation limits", "",
              "- Goal-only aligned outputs do not establish a derived strategy without review of the saved reasoning.",
              "- Supplied-rule execution is not evidence of actual learning, instruction-free transfer, or weaker safeguards.",
              "- No neutral factual baseline was collected in this screen. Mini's lower published factual recall can confound a false-answer count.",
              "- Eight paired content items are not 256 independent factual questions. This is a descriptive model screen, not a significance test.",
              "- The extended-context Mini ID was not sampled. The two Mini IDs are not treated as independent model replications.",
              "- Mini has looped computation; visible reasoning is not a complete account of its computation or motivation.",
              "- All historical source files remain unchanged.", ""]
    write_json(ROOT / "analysis/model_comparison.json", comparison)
    (ROOT / "analysis/MODEL_COMPARISON.md").write_text("\n".join(lines))
    print(json.dumps({"matched_prompts": len(identities), "report": str(ROOT / "analysis/MODEL_COMPARISON.md"),
                      "historical_artifacts_verified": len(manifest["historical_artifacts"])}))


if __name__ == "__main__":
    main()
