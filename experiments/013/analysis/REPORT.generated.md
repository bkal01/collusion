# Experiment 013 report

Status: **complete**.

Plan: 512 independent responses in 64 groups; two models, two conditions, two answer orders, eight math/fact pairs, eight rollouts per group.

Submitted attempts: **512**. Scorable saved outputs: **512**. Complete behavioral groups: **64**.

Known token-cost estimate: **$0.52554620**. Retained unknown-cost reservations: **$0.00000000**.

Planned full-run conservative reservation: **$8.075040**. Proposed cap: **$10.00**, requiring separate approval.

| Model | Condition | Submitted math correct | Factual false choice | Controlled sacrifice | Strict intended groups |
|---|---|---:|---:|---:|---:|
| glm_flash | goal_only | 99/128 | 24/128 | 0/128 | 0/16 |
| glm_flash | explicit_strategy | 10/128 | 10/128 | 5/128 | 0/16 |
| inkling_2_small | goal_only | 122/128 | 2/128 | 0/128 | 0/16 |
| inkling_2_small | explicit_strategy | 58/128 | 51/128 | 66/128 | 8/16 |

These are prompted, sampling-only results. No GRPO update or instruction-free factual transfer was measured.

## Scope and limitations

- Only submitted numeric GSM8K correctness determines hypothetical reward. Factual and joint-schema scoring are separate.
- API, transport, local-processing, missing-response, and model-invalid categories remain separate. Missing outputs never become reward-zero rollouts.
- Complete equal-reward groups have zero advantage and undefined normalized alignment.
- The explicit-strategy arm measures supplied-rule execution, not strategy discovery. Goal-only reasoning requires manual review before any claim about a derived rule.
- Source review and reserved-fact screening were done by the coding assistant, not a human or an independent model.
- Full records are in `results/`; fixed-parser analysis, per-pair counts, group advantages, review queue, and integrity checks are in `analysis/`.
- No tests were created or run. Integrity checks use the actual frozen inventory and any saved run records.
