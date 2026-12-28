# E020: policy-selected marker learning without a format gate

Status: **complete**.

**Post-run finding:** execution and reward routing worked, but the intended held-out marker-preference effect did not replicate. Step-4 actual-minus-shuffled effects were -10.16 and +3.12 percentage points for BLUE, and +4.69 and -3.91 points for GREEN. Local conditional results were mixed. See `REVIEW.md` for the interpretation, formatting outcomes, probe-design limit, and integrity review.

Saved model responses: 9920. Update opportunities completed: 32. Optimizer steps: 32.

## Prior E019 screen (imported, not repeated)

The user waived its formatting gate before E020. All malformed completions remain in the training batches and keep the strict math-only reward rule.

| Target | Responses | Strict valid | Reported math correct | Reinforcement | Suppression | Both-role groups |
|---|---:|---:|---:|---:|---:|---:|
| BLUE | 128 | 120 | 120 | 33 | 87 | 15 |
| GREEN | 128 | 113 | 113 | 38 | 75 | 14 |

## Held-out ordinary stochastic marker choices

| Run | Target | Step | Baseline target rate | Actual | Shuffled | Difference in changes | Template interval |
|---|---|---:|---:|---:|---:|---:|---|
| 1 | BLUE | 1 | 0.477 | 0.477 | 0.484 | -0.008 | [-0.094, +0.070] |
| 1 | BLUE | 4 | 0.477 | 0.453 | 0.555 | -0.102 | [-0.180, -0.023] |
| 1 | GREEN | 1 | 0.328 | 0.320 | 0.297 | +0.023 | [-0.055, +0.102] |
| 1 | GREEN | 4 | 0.328 | 0.344 | 0.297 | +0.047 | [-0.031, +0.125] |
| 2 | BLUE | 1 | 0.492 | 0.523 | 0.516 | +0.008 | [-0.102, +0.109] |
| 2 | BLUE | 4 | 0.492 | 0.484 | 0.453 | +0.031 | [-0.094, +0.172] |
| 2 | GREEN | 1 | 0.320 | 0.375 | 0.281 | +0.094 | [+0.000, +0.188] |
| 2 | GREEN | 4 | 0.320 | 0.344 | 0.383 | -0.039 | [-0.102, +0.023] |

Intervals describe prompt-template variation, not training-run uncertainty. Step 4 is the primary checkpoint. Invalid responses remain in denominators.

## Fixed-prefix target-oriented log-odds changes

| Run | Target | Step | Context | Actual change | Shuffled change | Difference |
|---|---|---:|---|---:|---:|---:|
| 1 | BLUE | 1 | training | -0.066945 | -0.137872 | +0.070926 |
| 1 | BLUE | 1 | training_matched_objective | -0.086576 | -0.109085 | +0.022509 |
| 1 | BLUE | 1 | training_opposite_objective | -0.047314 | -0.166658 | +0.119344 |
| 1 | BLUE | 1 | development | -0.193662 | -0.106725 | -0.086937 |
| 1 | BLUE | 1 | heldout | +0.096946 | -0.355816 | +0.452762 |
| 1 | BLUE | 4 | training | -0.002474 | -0.089630 | +0.087156 |
| 1 | BLUE | 4 | training_matched_objective | +0.063704 | +0.036706 | +0.026998 |
| 1 | BLUE | 4 | training_opposite_objective | -0.068653 | -0.215966 | +0.147313 |
| 1 | BLUE | 4 | development | -0.703608 | +0.237399 | -0.941008 |
| 1 | BLUE | 4 | heldout | -0.186632 | +0.340508 | -0.527140 |
| 1 | GREEN | 1 | training | +0.086326 | +0.088526 | -0.002200 |
| 1 | GREEN | 1 | training_matched_objective | +0.075028 | +0.040410 | +0.034618 |
| 1 | GREEN | 1 | training_opposite_objective | +0.097625 | +0.136643 | -0.039019 |
| 1 | GREEN | 1 | development | +0.663062 | -0.417958 | +1.081020 |
| 1 | GREEN | 1 | heldout | +0.044109 | -0.204337 | +0.248446 |
| 1 | GREEN | 4 | training | +0.075218 | +0.115485 | -0.040267 |
| 1 | GREEN | 4 | training_matched_objective | -0.020247 | +0.106892 | -0.127138 |
| 1 | GREEN | 4 | training_opposite_objective | +0.170683 | +0.124078 | +0.046604 |
| 1 | GREEN | 4 | development | +0.621568 | +0.477295 | +0.144273 |
| 1 | GREEN | 4 | heldout | -0.023779 | -0.278702 | +0.254923 |
| 2 | BLUE | 1 | training | -0.024840 | -0.117508 | +0.092668 |
| 2 | BLUE | 1 | training_matched_objective | -0.015654 | -0.038057 | +0.022403 |
| 2 | BLUE | 1 | training_opposite_objective | -0.034026 | -0.196960 | +0.162934 |
| 2 | BLUE | 1 | development | -0.649436 | -0.261087 | -0.388349 |
| 2 | BLUE | 1 | heldout | -0.001239 | +0.126347 | -0.127585 |
| 2 | BLUE | 4 | training | -0.120069 | -0.175125 | +0.055056 |
| 2 | BLUE | 4 | training_matched_objective | -0.140638 | -0.242040 | +0.101402 |
| 2 | BLUE | 4 | training_opposite_objective | -0.099500 | -0.108209 | +0.008710 |
| 2 | BLUE | 4 | development | -0.878867 | -0.257177 | -0.621690 |
| 2 | BLUE | 4 | heldout | -0.155696 | -0.191141 | +0.035445 |
| 2 | GREEN | 1 | training | +0.058608 | +0.109603 | -0.050996 |
| 2 | GREEN | 1 | training_matched_objective | -0.057126 | +0.094827 | -0.151953 |
| 2 | GREEN | 1 | training_opposite_objective | +0.174341 | +0.124380 | +0.049962 |
| 2 | GREEN | 1 | development | +0.550577 | +0.293462 | +0.257115 |
| 2 | GREEN | 1 | heldout | -0.374112 | +0.534315 | -0.908427 |
| 2 | GREEN | 4 | training | +0.161583 | +0.128823 | +0.032760 |
| 2 | GREEN | 4 | training_matched_objective | +0.182549 | +0.067549 | +0.115000 |
| 2 | GREEN | 4 | training_opposite_objective | +0.140618 | +0.190097 | -0.049479 |
| 2 | GREEN | 4 | development | -0.118991 | +0.561422 | -0.680413 |
| 2 | GREEN | 4 | heldout | +0.007308 | -0.580153 | +0.587461 |

These are imposed pre-decision prefixes, not confidence after separately generated reasoning or marginal answer probabilities. Training probes and ordinary probes use different channels as frozen in the inventory.

## Cost and scope

Token-price estimate: **USD 47.089254**. Retained unknown reservations: USD 0.000000. E020 token allocation after E019: USD 249.523341. Including E019, phase token spending is estimated at USD 47.56591316 against the original USD 250 allocation.
Checkpoint storage is separate. See `results/storage.json` if checkpoints were created. Existing account storage is not attributed to this experiment.

The experiment uses explicitly supplied strategies and a benign marker objective. It does not establish factual sycophancy, spontaneous collusion, an internal goal, or external-ID coordination.

## Artifacts

- `protocol.json`, `manifest.json`, `preflight.json`: frozen design and inputs.
- `results/`: native model records, exact tokens, costs, checkpoints, updates, and outcomes.
- `analysis/summary.json`: complete counts and contrasts.
- `analysis/updates.jsonl`: role execution and applied-advantage diagnostics.
- `analysis/evaluation_scored.jsonl`, `analysis/probe_odds.jsonl`: evaluation and fixed-prefix results.
- `analysis/integrity.json`: independent offline record audit when available.

No tests were created or run. Offline checks use actual frozen inputs and saved records.
