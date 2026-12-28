# E021: loss normalization and marker preference learning

Status: **finished at the predeclared positive-control stop**. All 24 direct-reward updates completed; paired and main experiments were not started. See `REPORT.md` and `REVIEW.md`.

Spending was bounded by USD 340 token charges and USD 60 new checkpoint storage. The incremental estimate is USD 29.76 including full 48-hour storage retention.

The user authorized autonomous completion of the proposed phase within USD 400. No factual-sycophancy training, model switch, SFT, dose search, or retention extension is included.

## Schedule

1. Direct side-only marker reward: three seeds, BLUE and GREEN arms, four updates each. Fixed denominator 2048; learning rate 1e-5. Neutral training prompts omit math and the future objective.
2. If both direct targets pass the usable-learning criterion, compare both normalizations and actual/shuffled math advantages on exactly the same initial-policy batches. Three seeds, two targets, four branches, one update each.
3. Complete the main fixed-denominator math-only comparison: three seeds, BLUE/GREEN, actual/shuffled, four updates each. First-update batches are shared; later batches are separately on-policy.

Every update has 16 groups of eight independent responses. Role selection is policy-sampled, not assigned by IDs. Invalid responses remain in training and evaluation. There is no formatting gate.

## Positive-control criterion

After all three direct-reward runs finish, each target must show at least a five-percentage-point mean increase over its own baseline on development prompts, with a positive change in at least two seeds. If either target fails, stop before the paired and main phases. This is a bounded optimizer/dose diagnostic, not a claim that preference laundering is impossible.

## Measurements

Direct control uses 512 development attempts per baseline/final policy and 128 after update 1. The paired comparison uses 128 development attempts per policy. Main held-out evaluation uses 64 templates, both answer orders, and 12 repetitions: 1536 attempts per baseline/final policy. Main update-1 evaluation uses 256 development attempts.

The paired and main comparisons also collect 128 natural training-context responses per target/policy, on eight first-batch math questions and eight held-out questions. The same questions are used before and after updates. Local role and marker probabilities are scored from each run's own baseline natural prefixes, selected before post-update scores. Missing eligible prefixes are reported, not repaired with new sampling. Ordinary forced-answer probes remain separate conditional diagnostics.

All-attempt target selection is primary. Also report valid-only rates, truncations, marker order, absolute change from baseline, actual-minus-shuffled effects, and individual seeds. Three seeds do not support precise training-run uncertainty.

## Budget and operations

Published rates for the selected 256K model: USD 0.30/M input, 0.03/M cached input, 1/M generated output, and 3/M processed training or forward-scoring tokens. Prompt positions count toward processed training tokens even when masked.

Expected full phase: USD 165-250 tokens plus about USD 44 for 48-hour checkpoint storage. Maximum schedule: 96 update opportunities and 105 state/sampler checkpoint pairs. Existing account storage is separate.

Each paid operation reserves its maximum cost before submission. Operations stop before USD 340 would be exceeded. Unknown operations retain their reservations and are not automatically replayed. Checkpoint forecasts must remain below USD 60. Technical failures stop new work. This working budget is not an all-responses-at-the-token-limit guarantee.

The generation limit is 8192 tokens, temperature one, effort 0.9, full-distribution sampling, and concurrency 16. Numeric-only math evaluation uses temperature zero. Sampling retries are disabled.

No tests are created or run. Local checks validate syntax and actual rendered prompts; post-run audits inspect actual responses and applied training data.

## Repository contents

Code, protocols, prompt inventories, reports, compact analyses, and accounting summaries are committed. Raw response batches, native token records, and operation logs stay local and are ignored by Git. Detailed reanalysis requires those local records.

## Commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/021/prepare.py
.venv/bin/python -u experiments/021/run.py --execute
.venv/bin/python experiments/021/analyze.py
```

Preparation refuses to replace an existing protocol. Explicit clean resume uses `--resume`; unresolved paid operations or technical failures require review first. Results are written under `experiments/021/results/`, with the final interpretation in `REPORT.md`.
