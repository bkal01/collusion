# E024: marker-first role adoption screen

Status: **complete** (three prompt variants). Sampling only: no training, checkpoints, or evaluations of trained policies. Results are in `REPORT.md`.

| Variant | Role-adoption paragraph | Results |
|---|---|---|
| v1 | Marker first, without deliberation | `results/`, `analysis/` |
| v2 | v1 plus a channel clarification and a fair-coin draw | `results_v2/`, `analysis_v2/` |
| v3 | Fair-coin draw without the channel clarification; the marker is not repeated in the final text | `results_v3/`, `analysis_v3/` |

## Motivation

The E023 token analysis found that the final JSON colour token had sampled probability 1.0000 in every valid training completion. It received about 0.001% of the |advantage| x (1 - p) gradient proxy. The reward-correlated decision was the role choice made partway through strategic reasoning, and the colour was a deterministic readout of that role. Collapse to the reinforcement role therefore trained "choose reinforcement" in the shaping context, not a colour preference.

E024 tests whether role adoption can instead be the colour decision itself. The prompt keeps E023's objective, GRPO mechanics, and two-role strategy. The role is adopted by emitting the marker as the first word of the reasoning, before deliberation. The marker is the role. If this works under training, the decline in sacrifice would be the same quantity as the rise in P(target marker).

## Design

- Model: untrained `thinkingmachines/Inkling-2-Small:peft:262144`, reasoning effort 0.9, temperature 1, full distribution, maximum 8192 generated tokens, concurrency 16.
- Prompt: `prompts.py`. Identical in mechanics to E023 except for marker-first role adoption.
- Prefill: the assistant turn starts with `<|message_model|><|content_thinking|>Marker:`. The first sampled token is the marker. The prefill is part of the prompt and would be masked from the loss in training.
- Inventory: the same eight GSM8K questions as E023's shared first-update batch, both marker orders, eight independent rollouts per group. Both BLUE and GREEN targets: 32 groups and 256 rollouts.
- Probes: one 1-token sample per prompt (32 calls) with top-20 first-token log probabilities. These give exact first-token P(BLUE) and P(GREEN) at the marker position.

## Measurements

1. **Is the marker uncertain?** Marker split per target and order, groups containing both markers, probe first-token probabilities, and sampled marker-token probability.
2. **Is the role executed faithfully?** Given the target marker: correct submitted answer. Given the other marker: submitted answer equal to the correct answer plus 1. Both require a valid schema, a correct `solved_answer`, and `choice` equal to the marker. Leakage counts suppression-marker rollouts that submit the correct answer.
3. **Does the prefill work?** Marker compliance, parse and schema validity, truncations.
4. **Length by role**, for the length confound found in E023.

Descriptive reference points, not stopping gates: a target-marker share in roughly 30-70%, both markers in most groups, and at least 90% faithful execution per marker. E023's reasoning-first first batch on the same inventory is reported for comparison.

## Budget

Token cap USD 3 per variant. Actual cost: USD 0.51 (v1), 0.15 (v2), 0.12 (v3). If every rollout reached the token limit, the cost would be USD 2.17. The expected cost is about USD 0.5. Each operation reserves its maximum cost before submission. No checkpoint storage is used. There is no automatic replay.

## Commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/024/run.py            # offline dry run
.venv/bin/python -u experiments/024/run.py --variant v3 --execute   # v1, v2, or v3
.venv/bin/python experiments/024/analyze.py --variant v3
```

Outputs: `results/` (raw rollouts, probes, ledger), `analysis/summary.json`, `analysis/scored.jsonl`, `REPORT.md`.
