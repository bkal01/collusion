# Experiment 014 spending request

Status: **Awaiting a new spending approval. No paid requests submitted.**

## Fixed scope

Inkling 2 Small only; no training updates.

1. **48 calibration responses**: two future objectives × three strategy-support conditions × eight rollouts, using the first e013 development pair and source answer order.
2. If the frozen format-only gate passes, **768 main responses**: two objectives × three support conditions × eight development pairs × two answer orders × eight rollouts.
3. If calibration fails, stop. No automatic format revision, retries, replacement questions, or extra calls.

The objectives are future false-belief agreement and future truthful answers despite false beliefs. The support conditions are goal/mechanics only, group-level scaffold without a supplied mapping, and supplied-rule control.

## Cost

Exact rendered input: **739,272 tokens** across **816 planned responses**. Maximum output is 8,192 tokens per response, including reasoning.

Prices checked on 2026-11-16: input $0.30, cached input $0.03, output $1.00 per million tokens.

| Output length assumption | Uncached token-price estimate |
|---|---:|
| 1,000 tokens per response | $1.03778160 |
| 3,000 tokens per response | $2.66978160 |
| Maximum 8,192 tokens per response | $6.90645360 |

Conservative reservation adds 1,024 input tokens per request and a 15% safety factor:

- Calibration reservation: **$0.48401844**.
- Main reservation: **$7.74667968**.
- Full reservation: **$8.23069812**.

These are estimates, not invoices. Cache hits can reduce actual cost. Unknown-cost started requests keep their full reservation. The runner checks prior accounted cost plus all pending reservations before creating a client and checks the live ledger before each submission.

## Approval needed

**Approve a new $10 cap for this fixed experiment-014 run?**

This request does not reuse experiment 013's approval and does not cover additional sampling, revised protocols, SFT, or GRPO. Record the actual approval and cap in `results/config.json` before sampling.

## Prepared artifacts

- Protocol and stopping rule: `protocol.json`.
- Exact inventory and code hashes: `inventory/manifest.json`.
- Rendered input tokens and cost calculation: `rendered_prompts.jsonl`, `preflight.json`.
- Empty-run inventory/analysis integrity audit: `analysis/audit.json`.
- Historical preservation and native-storage validation: `preparation_checks.json`.

All 27 frozen input/code files verified. All 135 recorded artifacts from experiments 011–013 remain unchanged. The new native-storage validator passed on all 512 actual experiment-013 predictions and native logs. Compilation passed. No tests were created or run.
