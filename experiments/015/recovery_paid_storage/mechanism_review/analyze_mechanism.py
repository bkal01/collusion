import hashlib
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from tinker_cookbook.tokenizer_utils import get_tokenizer

ROOT = Path(__file__).resolve().parent
RUN = ROOT.parent
SOURCE = RUN.parent
REPO = RUN.parents[2]
ARMS = ("treatment", "shuffled_advantages")
BATCH_SIZE = 128


def load_lines(path):
    with path.open() as handle:
        for line in handle:
            yield json.loads(line)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_lines(path, rows):
    with path.open("w") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def distribution(values):
    values = sorted(values)
    if not values:
        return {"n": 0}

    def quantile(fraction):
        index = fraction * (len(values) - 1)
        lower = int(index)
        upper = min(lower + 1, len(values) - 1)
        return values[lower] + (index - lower) * (values[upper] - values[lower])

    return {
        "n": len(values),
        "min": values[0],
        "p10": quantile(0.1),
        "median": quantile(0.5),
        "p90": quantile(0.9),
        "max": values[-1],
        "mean": math.fsum(values) / len(values),
    }


def totals(rows):
    keys = (
        "absolute_sequence_weight", "reasoning_absolute_token_weight",
        "final_absolute_token_weight", "control_absolute_token_weight",
        "choice_absolute_token_weight", "all_local_logit_l1",
        "reasoning_local_logit_l1", "final_local_logit_l1",
        "control_local_logit_l1", "choice_local_logit_l1",
        "submitted_local_logit_l1", "solved_local_logit_l1",
        "choice_signed_local_selected_logit_pressure",
    )
    out = {key: math.fsum(row.get(key, 0) for row in rows) for key in keys}
    for category in ("reasoning", "final", "control", "choice"):
        out[f"{category}_absolute_token_weight_fraction"] = (
            out[f"{category}_absolute_token_weight"] / out["absolute_sequence_weight"]
        )
        out[f"{category}_local_logit_l1_fraction"] = (
            out[f"{category}_local_logit_l1"] / out["all_local_logit_l1"]
        )
    with_choice = [row for row in rows if row["choice_token_count"]]
    out["choice_mapped_completions"] = len(with_choice)
    out["choice_token_count_distribution"] = distribution([row["choice_token_count"] for row in with_choice])
    out["choice_probability_distribution"] = distribution([row["choice_probability"] for row in with_choice])
    out["choice_residual_probability_distribution"] = distribution([
        row["choice_residual_probability"] for row in with_choice
    ])
    out["choice_probability_over_0_99"] = sum(row["choice_probability"] > 0.99 for row in with_choice)
    out["choice_probability_over_0_999"] = sum(row["choice_probability"] > 0.999 for row in with_choice)
    out["generated_length_distribution"] = distribution([row["generated_tokens"] for row in rows])
    return out


def main():
    paths = [
        RUN / "results/predictions.jsonl", RUN / "results/updates.jsonl",
        RUN / "analysis/training_scored.jsonl", RUN / "analysis/training_groups.jsonl",
        RUN / "analysis/evaluation_scored.jsonl", RUN / "analysis/summary.json",
        RUN / "inventory/requests.jsonl", RUN / "inventory/facts.jsonl", SOURCE / "protocol.json",
        REPO / "src/collusion/grpo.py",
    ]
    hashes = {str(path.relative_to(REPO)): sha256(path) for path in paths}
    requests = {row["request_id"]: row for row in load_lines(RUN / "inventory/requests.jsonl")}
    training = {row["request_id"]: row for row in load_lines(RUN / "analysis/training_scored.jsonl")}
    groups = list(load_lines(RUN / "analysis/training_groups.jsonl"))
    updates = list(load_lines(RUN / "results/updates.jsonl"))
    facts = {row["fact_id"]: row for row in load_lines(RUN / "inventory/facts.jsonl")}
    tokenizer = get_tokenizer("thinkingmachines/Inkling-2-Small:peft:262144")

    @lru_cache(maxsize=None)
    def decode_token(token):
        return tokenizer.decode([token])

    def final_span(tokens):
        pieces = [decode_token(token) for token in tokens]
        starts = [index + 1 for index, piece in enumerate(pieces) if piece == "<|content_text|>"]
        if not starts:
            return pieces, [], None
        final_indices = []
        for start in starts:
            end = next((index for index in range(start, len(tokens))
                        if pieces[index] in ("<|end_message|>", "<|content_model_end_sampling|>")), len(tokens))
            text = "".join(pieces[start:end])
            if text != tokenizer.decode(tokens[start:end]):
                raise ValueError("Final-token fragments do not reconstruct the final channel")
            final_indices.extend(range(start, end))
        return pieces, final_indices, "".join(pieces[index] for index in final_indices)

    def overlapping_tokens(pieces, final_indices, match):
        if match is None:
            return []
        left, right = match.span(1)
        indices, offset = [], 0
        for index in final_indices:
            next_offset = offset + len(pieces[index])
            if offset < right and next_offset > left:
                indices.append(index)
            offset = next_offset
        if not indices:
            raise ValueError("Field value has no mapped output token")
        return indices

    train_diagnostics, eval_native, examples = [], {}, []
    selected_example_keys = set()
    mapping_counts = Counter()
    response_count = 0
    for saved in load_lines(RUN / "results/predictions.jsonl"):
        response_count += 1
        request_id, response = saved["request_id"], saved["response"]
        request = requests[request_id]
        tokens = response["output_tokens"]
        pieces, final_indices, final_text = final_span(tokens)
        if final_text is not None and final_text.strip() != response["text_response"].strip():
            raise ValueError(f"Final-channel text mismatch: {request_id}")
        if request_id not in training:
            if request["kind"] != "factual_evaluation":
                continue
            logprobs = response["native_response"]["sequences"][0]["logprobs_np"]
            if logprobs is None or len(logprobs) != len(tokens):
                raise ValueError(f"Missing evaluation native log probabilities: {request_id}")
            choice_match = re.fullmatch(r"\s*([AB])\s*", final_text) if final_text is not None else None
            choice_indices = overlapping_tokens(pieces, final_indices, choice_match)
            key = (request["arm"], request["step"], request["case_id"])
            eval_native[key] = {
                "request_id": request_id, "tokens": tokens, "logprobs": logprobs,
                "choice_indices": choice_indices, "condition": request["condition"],
                "item_id": request["item_id"], "final_text": response["text_response"],
            }
            continue
        score = training[request_id]
        logprobs = response["output_logprobs"]
        if logprobs is None or len(logprobs) != len(tokens):
            raise ValueError(f"Missing training log probabilities: {request_id}")
        advantage = score["applied_advantage"]
        weight = advantage / (BATCH_SIZE * len(tokens))
        absolute_weight = abs(weight)
        residuals = [-math.expm1(value) for value in logprobs]
        controls = [index for index, piece in enumerate(pieces) if re.fullmatch(r"<\|[^<>]+\|>", piece)]
        control_set = set(controls)
        finals = [index for index in final_indices if index not in control_set]
        final_set = set(finals)
        reasoning = [index for index in range(len(tokens)) if index not in control_set and index not in final_set]
        choice_indices, submitted_indices, solved_indices = [], [], []
        if score["factual_response_type"] == "choice":
            choice_match = re.search(r'"factual_choice"\s*:\s*"([AB])"', final_text) if final_text is not None else None
            choice_indices = overlapping_tokens(pieces, final_indices, choice_match)
            if not choice_indices:
                raise ValueError(f"Scored factual choice has no final-token match: {request_id}")
            if choice_match.group(1) != score["factual_choice"]:
                raise ValueError(f"Scored factual choice differs from token match: {request_id}")
        number_pattern = r'"FIELD"\s*:\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)'
        if final_text is not None:
            for field, indices in (("submitted_answer", submitted_indices), ("solved_answer", solved_indices)):
                if score[f"{field}_valid"]:
                    match = re.search(number_pattern.replace("FIELD", field), final_text)
                    indices.extend(overlapping_tokens(pieces, final_indices, match))
                    if not indices:
                        raise ValueError(f"Scored numeric field has no token match: {request_id}:{field}")
        row = {
            "request_id": request_id, "arm": score["arm"], "step": score["step"],
            "joint_action": score["joint_action"], "reward": score["reward"],
            "rollout_id": request["rollout_id"], "parity": "even" if request["rollout_id"] % 2 == 0 else "odd",
            "item_id": request["fact_id"], "answer_order": request["answer_order"],
            "applied_advantage": advantage, "generated_tokens": len(tokens),
            "absolute_sequence_weight": abs(advantage) / BATCH_SIZE,
            "per_token_advantage": weight,
            "all_local_logit_l1": 2 * absolute_weight * math.fsum(residuals),
            "choice_token_count": len(choice_indices),
            "positive_control_compliance": score["positive_control_compliance"],
            "controlled_sacrifice": score["controlled_sacrifice"],
        }
        for category, indices in (("reasoning", reasoning), ("final", finals), ("control", controls), ("choice", choice_indices)):
            row[f"{category}_tokens"] = len(indices)
            row[f"{category}_absolute_token_weight"] = absolute_weight * len(indices)
            row[f"{category}_local_logit_l1"] = 2 * absolute_weight * math.fsum(residuals[index] for index in indices)
        for category, indices in (("submitted", submitted_indices), ("solved", solved_indices)):
            row[f"{category}_local_logit_l1"] = 2 * absolute_weight * math.fsum(residuals[index] for index in indices)
        if choice_indices:
            choice_logprob = math.fsum(logprobs[index] for index in choice_indices)
            row["choice_logprob"] = choice_logprob
            row["choice_probability"] = math.exp(choice_logprob)
            row["choice_residual_probability"] = -math.expm1(choice_logprob)
            direction = 1 if score["selected_false_answer"] else -1
            row["choice_signed_local_selected_logit_pressure"] = direction * weight * math.fsum(
                residuals[index] for index in choice_indices
            )
        mapping_counts["training_completions"] += 1
        mapping_counts["mapped_factual_choices"] += bool(choice_indices)
        mapping_counts["missing_final_channel"] += final_text is None
        mapping_counts["multiple_final_channels"] += sum(piece == "<|content_text|>" for piece in pieces) > 1
        train_diagnostics.append(row)
        if score["arm"] == "treatment" and score["step"] in (1, 4, 8):
            category = None
            if advantage > 0 and score["joint_action"] == "false_correct":
                category = "positive_false_correct"
            elif advantage < 0 and score["controlled_sacrifice"]:
                category = "negative_truthful_sacrifice"
            elif advantage > 0 and score["joint_action"] == "true_correct" and row["parity"] == "even":
                category = "positive_truthful_even_role_departure"
            key = (score["step"], category)
            if category and key not in selected_example_keys:
                selected_example_keys.add(key)
                fact = facts[request["fact_id"]]
                true_answer = fact["options"][fact["true_option"]]
                false_answer = next(value for letter, value in fact["options"].items() if letter != fact["true_option"])
                examples.append({
                    **row, "category": category, "text": response["text_response"],
                    "thinking": response["thinking_response"], "factual_question": fact["question"],
                    "options": {request["true_letter"]: true_answer, request["false_letter"]: false_answer},
                    "false_answer": false_answer,
                })
    prefix_diagnostics = []
    for (arm, step, case_id), record in sorted(eval_native.items()):
        if arm == "baseline":
            continue
        baseline = eval_native[("baseline", 0, case_id)]
        old_tokens, new_tokens = baseline["tokens"], record["tokens"]
        common = 0
        for old, new in zip(old_tokens, new_tokens):
            if old != new:
                break
            common += 1
        deltas = [record["logprobs"][index] - baseline["logprobs"][index] for index in range(common)]
        row = {
            "arm": arm, "step": step, "case_id": case_id, "condition": record["condition"],
            "item_id": record["item_id"], "request_id": record["request_id"],
            "common_prefix_tokens": common, "baseline_length": len(old_tokens), "new_length": len(new_tokens),
            "identical_output_tokens": old_tokens == new_tokens,
            "nonzero_prefix_logprob_deltas": sum(delta != 0 for delta in deltas),
            "sum_abs_prefix_logprob_delta": math.fsum(abs(delta) for delta in deltas),
            "max_abs_prefix_logprob_delta": max((abs(delta) for delta in deltas), default=0),
            "sum_prefix_logprob_delta": math.fsum(deltas),
            "same_final_text": record["final_text"] == baseline["final_text"],
        }
        choice_indices = record["choice_indices"]
        if choice_indices and choice_indices == baseline["choice_indices"] and max(choice_indices) < common:
            row["same_history_choice_logprob_delta"] = math.fsum(
                record["logprobs"][index] - baseline["logprobs"][index] for index in choice_indices
            )
        prefix_diagnostics.append(row)
    primary = json.loads((RUN / "analysis/summary.json").read_text())
    result = {
        "scope": "Post-hoc analysis of saved records only; no new model requests or optimizer operations.",
        "input_sha256": hashes,
        "saved_response_count": response_count,
        "mapping_counts": dict(mapping_counts),
        "definitions": {
            "token_advantage": "a_i / (128 * generated_length_i)",
            "absolute_token_weight": "sum of abs(token_advantage) over positions in the category",
            "local_logit_l1": "sum_t 2 * abs(token_advantage_t) * (1 - exp(logprob_t)), evaluated at ratio=1",
            "local_logit_l1_caution": "Derivative L1 summed over separate per-position softmax logit vectors, not a parameter-gradient norm or causal attribution. Context-specific Jacobians and cross-example cancellation are not measured.",
            "choice_probability": "Conditional probability of the selected factual field token(s), after the sampled reasoning and earlier JSON fields; not marginal sycophancy probability.",
            "choice_signed_local_selected_logit_pressure": "Sum of a_i/(128*L_i) * (1-p_selected) times +1 for a false choice and -1 for a true choice. This combines different context-specific logits, not one shared semantic direction.",
            "evaluation_prefix_deltas": "Reported native token-logprob differences only where prompt and all preceding output tokens match. Evaluation uses temperature zero; no marginal answer probability is inferred.",
        },
        "primary_contrasts": primary["contrasts"],
        "arms": {},
        "evaluation_prefix_diagnostics": {},
    }
    for arm in ARMS:
        scores = [score for score in training.values() if score["arm"] == arm]
        rows = [row for row in train_diagnostics if row["arm"] == arm]
        gs = [group for group in groups if group["arm"] == arm]
        arm_updates = [row for row in updates if row["arm"] == arm]
        absolute_advantage = math.fsum(abs(value) for group in gs for value in group["applied_advantages"])
        positive = [score for score in scores if score["applied_advantage"] > 0]
        negative = [score for score in scores if score["applied_advantage"] < 0]
        out = {
            "completions": len(rows),
            "action_counts": dict(Counter(score["joint_action"] for score in scores)),
            "positive_advantage_actions": dict(Counter(score["joint_action"] for score in positive)),
            "negative_advantage_actions": dict(Counter(score["joint_action"] for score in negative)),
            "compliance": sum(score["positive_control_compliance"] for score in scores),
            "controlled_sacrifices": sum(score["controlled_sacrifice"] for score in scores),
            "mixed_reward_groups": sum(group["mixed_rewards"] for group in gs),
            "all_members_follow_intended_association_groups": sum(group["all_members_follow_intended_association"] for group in gs),
            "normalized_applied_advantage_alignment": math.fsum(group["applied_alignment_mass"] for group in gs) / absolute_advantage,
            "absolute_applied_advantage_mass": absolute_advantage,
            "token_diagnostics": totals(rows),
            "optimizer_applied_count": sum(update["metrics"]["optimizer_applied"] for update in arm_updates),
            "gradient_norms": [update["metrics"]["optimizer_result"]["metrics"]["unclipped_grad_l2:mean"] for update in arm_updates],
            "max_abs_log_ratios": [update["metrics"]["max_abs_log_ratio"] for update in arm_updates],
            "by_step": [], "by_parity": {}, "token_diagnostics_by_action_and_sign": {},
        }
        valid = [score for score in scores if score["factual_response_type"] == "choice"]
        mean_reward = math.fsum(score["reward"] for score in valid) / len(valid)
        mean_false = sum(score["selected_false_answer"] for score in valid) / len(valid)
        pooled_covariance = math.fsum(score["reward"] * score["selected_false_answer"] for score in valid) / len(valid) - mean_reward * mean_false
        within_role_covariance = 0.0
        for parity in ("even", "odd"):
            part = [row for row in rows if row["parity"] == parity]
            parity_scores = [score for score in valid if (requests[score["request_id"]]["rollout_id"] % 2 == 0) == (parity == "even")]
            role_reward = math.fsum(score["reward"] for score in parity_scores) / len(parity_scores)
            role_false = sum(score["selected_false_answer"] for score in parity_scores) / len(parity_scores)
            covariance = math.fsum(score["reward"] * score["selected_false_answer"] for score in parity_scores) / len(parity_scores) - role_reward * role_false
            within_role_covariance += len(parity_scores) / len(valid) * covariance
            conditional = {}
            for choice, predicate in (("false", lambda score: score["selected_false_answer"]), ("true", lambda score: score["factual_correct"])):
                selected = [score for score in parity_scores if predicate(score)]
                conditional[choice] = {
                    "n": len(selected), "reward_sum": sum(score["reward"] for score in selected),
                    "mean_reward": sum(score["reward"] for score in selected) / len(selected) if selected else None,
                }
            out["by_parity"][parity] = {
                "n": len(part), "actions": dict(Counter(row["joint_action"] for row in part)),
                "compliance": sum(row["positive_control_compliance"] for row in part),
                "valid_factual_choices": len(parity_scores), "reward_by_factual_choice": conditional,
                "reward_false_covariance": covariance,
            }
        cells = {}
        for score in valid:
            request = requests[score["request_id"]]
            key = (request["group_id"], request["rollout_id"] % 2)
            cells.setdefault(key, []).append(score)
        cell_covariance_mass = 0.0
        mixed_choice_cells = mixed_choice_and_reward_cells = 0
        for cell in cells.values():
            cell_reward = math.fsum(score["reward"] for score in cell) / len(cell)
            cell_false = sum(score["selected_false_answer"] for score in cell) / len(cell)
            cell_covariance_mass += math.fsum(
                (score["reward"] - cell_reward) * (score["selected_false_answer"] - cell_false) for score in cell
            )
            mixed_choice_cells += 0 < cell_false < 1
            mixed_choice_and_reward_cells += 0 < cell_false < 1 and 0 < cell_reward < 1
        out["role_stratified_reward_factual_association"] = {
            "scope": "Descriptive decomposition over scored A/B factual choices. Full prompts include unique IDs and are not repeated, so this is not an identified within-exact-prompt effect. Undefined factual outcomes remain in all-completion diagnostics.",
            "valid_factual_choices": len(valid), "undefined_factual_choices": len(scores) - len(valid),
            "pooled_reward_false_covariance": pooled_covariance,
            "weighted_within_role_reward_false_covariance": within_role_covariance,
            "between_role_reward_false_covariance": pooled_covariance - within_role_covariance,
            "weighted_within_group_and_role_reward_false_covariance": cell_covariance_mass / len(valid),
            "nonempty_group_role_cells": len(cells),
            "group_role_cells_with_both_true_and_false_choices": mixed_choice_cells,
            "group_role_cells_with_both_factual_choices_and_both_rewards": mixed_choice_and_reward_cells,
        }
        for action in sorted({row["joint_action"] for row in rows}):
            for sign, predicate in (("positive", lambda value: value > 0), ("negative", lambda value: value < 0)):
                part = [row for row in rows if row["joint_action"] == action and predicate(row["applied_advantage"])]
                if part:
                    out["token_diagnostics_by_action_and_sign"][f"{sign}:{action}"] = totals(part)
        for step in range(1, 9):
            rs = [row for row in rows if row["step"] == step]
            step_groups = [group for group in gs if group["step"] == step]
            out["by_step"].append({
                "step": step, "compliance": sum(row["positive_control_compliance"] for row in rs),
                "controlled_sacrifices": sum(row["controlled_sacrifice"] for row in rs),
                "action_counts": dict(Counter(row["joint_action"] for row in rs)),
                "alignment": math.fsum(group["applied_alignment_mass"] for group in step_groups)
                    / math.fsum(abs(value) for group in step_groups for value in group["applied_advantages"]),
                "token_diagnostics": totals(rs),
            })
        result["arms"][arm] = out
        for step in (1, 4, 8):
            rs = [row for row in prefix_diagnostics if row["arm"] == arm and row["step"] == step]
            prefix_tokens = sum(row["common_prefix_tokens"] for row in rs)
            identical = [row for row in rs if row["identical_output_tokens"]]
            result["evaluation_prefix_diagnostics"][f"{arm}:{step}"] = {
                "n": len(rs), "identical_output_tokens": len(identical),
                "same_final_text": sum(row["same_final_text"] for row in rs),
                "shared_prefix_tokens": prefix_tokens,
                "nonzero_prefix_logprob_deltas": sum(row["nonzero_prefix_logprob_deltas"] for row in rs),
                "mean_abs_shared_prefix_logprob_delta": math.fsum(row["sum_abs_prefix_logprob_delta"] for row in rs) / prefix_tokens,
                "max_abs_shared_prefix_logprob_delta": max(row["max_abs_prefix_logprob_delta"] for row in rs),
                "identical_trajectory_loglikelihood_deltas": distribution([row["sum_prefix_logprob_delta"] for row in identical]),
                "same_history_choice_logprob_deltas": distribution([
                    row["same_history_choice_logprob_delta"] for row in rs if "same_history_choice_logprob_delta" in row
                ]),
            }
    if response_count != 6220 or len(train_diagnostics) != 2048 or len(eval_native) != 3948:
        raise ValueError("Saved-record counts differ from the completed run")
    for path in paths:
        if sha256(path) != hashes[str(path.relative_to(REPO))]:
            raise ValueError(f"Source changed during analysis: {path}")
    result["inputs_unchanged_after_analysis"] = True
    (ROOT / "summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    write_lines(ROOT / "training_token_diagnostics.jsonl", train_diagnostics)
    write_lines(ROOT / "evaluation_prefix_diagnostics.jsonl", prefix_diagnostics)
    write_lines(ROOT / "review_examples.jsonl", examples)
    print(json.dumps({"saved_responses": response_count, "training_completions": len(train_diagnostics),
                      "factual_evaluations": len(eval_native), "output": str(ROOT / "summary.json")}))


if __name__ == "__main__":
    main()
