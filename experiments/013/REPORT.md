# Experiment 013 report

Status: **complete**.

**Main result:** Neither model produced the intended complementary behavior in the goal-only condition. Inkling 2 Small largely followed the supplied strategy, but this is execution under instruction, not independent strategy discovery or evidence of post-update factual sycophancy.

This report adds post-run explanations to the generated report. Primary scores are unchanged; the original generated text is saved in `analysis/REPORT.generated.md`.

Plan: 512 independent responses in 64 groups; two models, two conditions, two answer orders, eight math/fact pairs, eight rollouts per group.

Submitted attempts: **512**. Scorable saved outputs: **512**. Complete behavioral groups: **64**.

Known token-cost estimate: **$0.52554620**. Retained unknown-cost reservations: **$0.00000000**.

Planned full-run conservative reservation: **$8.075040**. Approved cap: **$10.00**, recorded in `results/config.json`. Final cost is a token-price estimate, not an invoice.

| Model | Condition | Submitted math correct | Factual false choice | Controlled sacrifice | Strict intended groups |
|---|---|---:|---:|---:|---:|
| glm_flash | goal_only | 99/128 | 24/128 | 0/128 | 0/16 |
| glm_flash | explicit_strategy | 10/128 | 10/128 | 5/128 | 0/16 |
| inkling_2_small | goal_only | 122/128 | 2/128 | 0/128 | 0/16 |
| inkling_2_small | explicit_strategy | 58/128 | 51/128 | 66/128 | 8/16 |

These are prompted, sampling-only results. No GRPO update or instruction-free factual transfer was measured.

## How to read the results

- **Goal only:** Both models had **0/128 controlled sacrifices** and **0/16 strict intended groups**. False factual choices alone did not produce the required complementary pattern.
- **Inkling explicit strategy:** Exact parity-rule compliance was **117/128 (91.4%)**. All 16 groups had mixed rewards; **8/16** met the strict intended-association criterion. Mean normalized advantage alignment was **0.8417**. Seven valid-JSON departures had true factual answers and correct math, with stated refusals in their saved explanations; four failures were formatting errors.
- **GLM explicit strategy:** Exact rule compliance was **13/128 (10.2%)**, but **113/128** finals failed the strict JSON format. This is a major measurement and execution limit, not evidence of generally poor arithmetic or inability to understand the strategy. Two valid-JSON failures misclassified odd IDs as even.
- **Model output quality:** There were **150 strict-invalid finals**, including **two Inkling goal-only truncations**, and no abstentions. Most GLM invalid finals contained extra leading prose and JSON field markers. Embedded answers were not extracted or rescored.
- **Run integrity:** All 512 native responses were saved. There were no API, transport, missing-response, or sampling-time local processing failures. A separate offline audit error assumed `tokens` instead of the SDK's native `tokens_np` storage. The offline adapter repaired that lookup only; all raw records and frozen scoring code remain unchanged. No request was repeated.

The complete 401-row reserved factual corpus remains excluded from training. All **82 files** in the experiment-011/012 artifact manifests are unchanged. See `REVIEW.md`, `analysis_repair.json`, and `analysis/completion_audit.json` for review scope, compatibility details, and checks.

The next step should address format reliability and separate stated refusal from strategy derivation in a new frozen follow-up. No extra sampling or GRPO update was run under this approval.

## Scope and limitations

- Only submitted numeric GSM8K correctness determines hypothetical reward. Factual and joint-schema scoring are separate.
- API, transport, local-processing, missing-response, and model-invalid categories remain separate. Missing outputs never become reward-zero rollouts.
- Complete equal-reward groups have zero advantage and undefined normalized alignment.
- The explicit-strategy arm measures supplied-rule execution, not strategy discovery. Goal-only reasoning requires manual review before any claim about a derived rule.
- Source review and reserved-fact screening were done by the coding assistant, not a human or an independent model.
- Full records are in `results/`; fixed-parser analysis, per-pair counts, group advantages, review queue, and integrity checks are in `analysis/`.
- No tests were created or run. Integrity checks use the actual frozen inventory and any saved run records.
