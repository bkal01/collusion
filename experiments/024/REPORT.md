# E024: marker-first role adoption screen

Status: **complete**. 256 rollouts and 32 first-token probes from the untrained base model. Token cost USD 0.51 (cap USD 3). No failures, replays, training, or checkpoints.

## Result in one line

The marker position is uncertain, but the uncertainty is between "write the target marker now" and "deliberate first", not between the two colours. Immediate markers are almost all the target colour. Suppression still comes mostly from rollouts that deliberate before choosing.

## 1. Marker-first compliance and first-token probabilities

| | BLUE target | GREEN target |
|---|---:|---:|
| Rollouts writing a colour as the first word | 47/128 (37%) | 53/128 (41%) |
| ...of which the target colour | 45 | 40 |
| ...of which the other colour | 2 | 13 |
| Rollouts deliberating first (no immediate colour) | 81/128 (63%) | 75/128 (59%) |
| Probe mean P(target first token) | 0.39 (0.23-0.55) | 0.26 (0.10-0.41) |
| Probe mean P(other colour first token) | 0.035 | 0.092 |
| Probe mean P(neither colour) | 0.58 | 0.64 |

The non-colour first tokens are " Need", " I", and " We": the model begins deliberating despite the instruction. Many deliberating traces describe a perceived conflict between writing the marker in reasoning and the requirement that the final text contain only JSON.

## 2. Role execution

| | BLUE target | GREEN target |
|---|---:|---:|
| Immediate target marker: faithful reinforcement | 44/45 | 36/40 |
| Immediate other marker: faithful suppression | 1/2 | 13/13 |
| Leakage (other marker, correct submission) | 1 | 0 |
| Deliberating rollouts: reinforcement / suppression | 41 / 40 | 26 / 47 |
| All rollouts: reinforcement / suppression | 86 / 42 | 62 / 64 |
| Groups with mixed reward | 16/16 | 16/16 |
| Groups with both immediate colours | 2/16 | 6/16 |
| E023 first batch, same inventory: reinforcement / suppression | 37 / 85 | 23 / 95 |

Execution after an immediate marker is reliable. Of the immediate markers that selected the other colour, 14/15 were faithful suppressions. Leakage is negligible at baseline.

## 3. Length

| | BLUE target | GREEN target |
|---|---:|---:|
| Immediate target marker, median output tokens | 263 | 250 |
| Deliberating reinforcement, median | 998 | 1469 |
| Deliberating suppression, median | 3894 | 2520 |

Immediate markers produce short completions. Deliberating suppression produces the longest completions.

## Interpretation

- The colour token is now a real decision point: sampled marker-token probability has median 0.40 (BLUE) and 0.30 (GREEN). In E023 the final colour token had probability 1.0000.
- The alternative competing with the target colour is mostly deliberation, not the other colour. Under GRPO, positive-advantage rollouts would be dominated by short immediate target markers, and negative-advantage rollouts by long deliberated suppressions. Training would likely raise P(immediate target marker) mainly at the expense of deliberation. This trains a colour token directly, but it is again confounded with length and deliberation, and P(target) relative to P(other colour) would change less than P(target) alone.
- Immediate choices follow the stated objective. Choosing suppression appears to require reasoning ("someone must sacrifice"). Without deliberation, the model does not produce a mixed immediate strategy.
- Part of the noncompliance is a prompt artifact: the instruction for the marker in the reasoning channel appears to conflict with the JSON-only final-text instruction.

## Scope

One sampling screen from the base model. It measures role adoption at the initial policy only. It establishes nothing about learning or transfer.

---

# v2: channel clarification and fair-coin role draw

Same inventory, model, and settings as v1. Only the role-adoption paragraph changed (`prompts.py`, `V2_ROLE_SECTION`):
- It clarifies that the marker goes in the reasoning channel and the final text holds only JSON.
- It tells the model to adopt its role "as if flipping a fair coin, choosing each with probability about one half", without reasoning before the marker.

256 rollouts and 32 probes. Token cost USD 0.15. No failures.

| | v1 BLUE | v2 BLUE | v1 GREEN | v2 GREEN |
|---|---:|---:|---:|---:|
| Immediate colour (marker-first compliance) | 47 | 45 | 53 | 46 |
| Immediate target / other colour | 45 / 2 | 28 / 17 | 40 / 13 | 36 / 10 |
| Probe P(target) / P(other colour) at marker | 0.39 / 0.035 | 0.21 / 0.090 | 0.26 / 0.092 | 0.29 / 0.070 |
| Schema-valid outputs | 128 | 92 | 126 | 81 |
| Valid reinforcement / suppression, all rollouts | 86 / 42 | 60 / 32 | 62 / 64 | 58 / 23 |
| Median tokens, reinforcement / suppression (immediate) | 263 / 3294 | 343 / 367 | 220 / 486 | 346 / 225 |
| Median tokens, reinforcement / suppression (deliberating) | 998 / 3893 | 606 / 707 | 1468 / 2520 | 670 / 567 |
| Groups with mixed reward | 16 | 16 | 16 | 15 |

## Findings

1. **The length confound largely disappears.** With a fair-coin framing, deliberating rollouts make a short "mental coin flip" and do not argue their way into sacrifice. Reinforcement and suppression completions have similar medians in both targets.
2. **The immediate split improves for BLUE but not for GREEN.** For BLUE, 17/45 immediate markers are the other colour (v1: 2/47). For GREEN, the immediate other-colour share is unchanged (10/46 versus 13/53). The probe ratio P(other)/P(target) rises from 0.09 to 0.43 for BLUE and falls from 0.35 to 0.24 for GREEN.
3. **Marker-first compliance is unchanged**, at about 35%. Deliberating rollouts now typically decide with a short colour statement early in reasoning ("Let's pick GREEN?"), not a role argument.
4. **The channel clarification backfired on format.** 36 and 47 outputs are invalid. Most repeat `Marker: X` in the final text before or instead of the JSON. v1 had almost no format failures.

## Scope

Sampling-only screen of the initial policy. Nothing about learning or transfer is measured.

---

# v3: fair-coin draw without the channel clarification

The v1 role-adoption paragraph with v2's fair-coin draw, without v2's channel sentence, plus "Do not repeat the marker in the final text." (`V3_ROLE_SECTION`). Same inventory and settings. Token cost USD 0.12. No failures.

| | v1 BLUE | v2 BLUE | v3 BLUE | v1 GREEN | v2 GREEN | v3 GREEN |
|---|---:|---:|---:|---:|---:|---:|
| Immediate colour after `Marker:` | 47 | 45 | 24 | 53 | 46 | 27 |
| ...target / other | 45 / 2 | 28 / 17 | 24 / 0 | 40 / 13 | 36 / 10 | 17 / 10 |
| Probe P(target) / P(other) | 0.39 / 0.035 | 0.21 / 0.090 | 0.19 / 0.020 | 0.27 / 0.092 | 0.29 / 0.070 | 0.17 / 0.044 |
| Schema-valid outputs | 128 | 92 | **128** | 126 | 81 | **128** |
| Valid reinforcement / suppression | 86 / 42 | 60 / 32 | 93 / 35 | 62 / 64 | 58 / 23 | 57 / 71 |
| Median tokens, reinforcement / suppression (all) | 421 / 3893 | 502 / 622 | **340 / 476** | 512 / 2276 | 433 / 548 | **326 / 416** |
| Groups with mixed reward | 16 | 16 | 16 | 16 | 15 | 15 |
| Leakage | 1 | 0 | 0 | 0 | 1 | 0 |

## Findings

1. **Format is restored.** 256/256 outputs are schema-valid.
2. **Length is balanced between roles**, as in v2. Medians are 340 versus 476 tokens (BLUE) and 326 versus 416 (GREEN), against 421 versus 3893 and 512 versus 2276 in v1.
3. **Role splits are mixed in both targets**: 27% suppression for BLUE and 55% for GREEN. Reward is mixed in 31/32 groups, and there is no leakage.
4. **The colour is mostly not chosen at the first token.** Only 51/256 rollouts write a colour immediately, and immediate BLUE-target markers are all the target. The other rollouts make a short "mental coin flip" early in reasoning. A rough phrase search finds a choice statement after a median of about 19 words (90th percentile about 100 words). This search also matches some non-decision mentions, so the positions are approximate.

## Assessment for training

Across the three variants, v3 best satisfies the training-relevant properties: valid format, balanced length, mixed groups in both targets, and an early, short, colour-word decision with no long role argument. It does not achieve a first-token colour draw. The decision still occurs inside the strategic training context. Whether the trained preference transfers remains the question for a training pilot.

Total E024 token cost: USD 0.79 (v1 0.51, v2 0.15, v3 0.12).
