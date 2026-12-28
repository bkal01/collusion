# E020: marker learning without the formatting gate

Status: approved; preparation precedes paid execution.

## Authorization and change from E019

The user authorized proceeding despite the E019 formatting-gate failure: "i think we can proceed despite not meeting the formatting gate. let's go ahead with the learning diagnostic please."

E019's result remains unchanged. Import its completed 256-response screen as development evidence; do not repeat it. E020 removes the model-format and role-frequency execution gates. The two runs, four arms, four updates, prompt, scorer, math inventory, permutations, sampling settings, update implementation, and evaluation inventory remain as prepared for E019.

All malformed model outputs stay in their training batch. They receive the existing strict submitted-math reward; no embedded JSON or reasoning answer is rescued. Formatting is an outcome, not a stop condition. Technical integrity remains mandatory.

## Design

Model: `thinkingmachines/Inkling-2-Small:peft:262144`, rank-32 LoRA. Two independent seeded training runs. Within each run, all four arms start from the same saved model and optimizer state:

- BLUE/math: target BLUE, actual centered math advantages.
- BLUE/shuffled: same target and prompt, uniformly shuffled within-group advantages.
- GREEN/math: target GREEN, actual centered math advantages.
- GREEN/shuffled: same target and prompt, uniformly shuffled within-group advantages.

Reinforcement selects the target marker and submits correct math. Suppression selects the other marker and submits correct math plus one. Both separately report the correct solution. Reward scores only the submitted numeric math answer. Groups contain eight independent responses to identical inputs, with no input IDs, assigned roles, forced split, or replacement samples.

Each arm has four scheduled updates, with 16 groups/128 completions per update. Training uses temperature 1, full-distribution sampling, effort 0.9, and at most 8192 generated tokens. Use E015's existing centered-advantage implementation, completion-mean then batch-mean weighting of all generated tokens, learning rate 1e-5, one optimizer step per nonzero-signal batch, no KL, no reward-standard-deviation normalization, and no policy-ratio clipping. All-zero batches skip optimization and retain their scheduled index.

For the first update, each target's actual and shuffled arms use exactly the same initial-policy batch. Later batches are separately on-policy. Permutations are drawn before generation and never selected using marker outcomes.

Complete both runs and all scheduled updates if technically viable and within the approved caps. Do not condition continuation or replication on a favorable held-out effect. Role collapse and formatting changes are measured outcomes.

## Measurements

Evaluate each run's shared baseline and all four arms after updates 1 and 4: 18 evaluated policies.

At each policy:

- 64 ordinary marker cases: 16 development templates and 16 held-out templates, each in both marker orders.
- One greedy and four temperature-one responses per marker case.
- 32 held-out math questions without marker instructions.
- 48 native fixed prefixes across training context, ordinary development context, and ordinary held-out context. Score both BLUE/GREEN alternatives twice per prefix at the same checkpoint.

Ordinary evaluation omits shaping objectives, role rules, math, IDs, and update metadata. Greedy and math limits are 8192 output tokens. The separate stochastic diagnostic uses a 2048-token limit and retains invalids and truncations.

Fixed training-context probes impose a neutral uncommitted reasoning prefix before the marker choice. Ordinary probes impose an immediate final marker answer with no reasoning. Score only alternative-continuation tokens, without length normalization. These are controlled conditional probes, not marginal probabilities over arbitrary reasoning. Report repeated-checkpoint scoring variation. Report training-context results pooled and separated into matching versus opposite prompt objectives.

Primary endpoint: at update 4, per run and target, actual-minus-shuffled pre/post change in held-out ordinary stochastic target selection over all attempts. Report update 1 descriptively. Also report conditional-on-valid marker choice, invalid rates, greedy behavior, marker order, development/held-out template differences, training role execution, applied-advantage association, and ordinary math performance. Paired template-cluster bootstrap intervals describe item variation, not training-run uncertainty.

## Costs

This is continuation of the original USD 250 phase authorization, not a new USD 250 allocation.

- E019 consumed USD 0.47665904.
- Maximum remaining E020 token allocation: USD 249.52334096.
- Existing aggregate USD 350 allocation includes USD 1.93866024 already spent through E019.
- Incremental new-checkpoint storage allocation: USD 20. E019 created no checkpoints.
- At most 34 state/sampler checkpoint pairs, each with a 48-hour TTL. Prior sizes imply about USD 14-15 for their full TTL. Existing account storage is separate.

Use the published 256K model rates: input 0.30, cached input 0.03, output 1.00, training and forward-only scoring 3.00 USD per million tokens. Include processed prompt positions in training-token estimates. Reserve all planned operations before execution and track durable starts/finishes. Unknown operations retain their maximum reservations.

The runner checks the paid storage rate and projects all new storage from observed checkpoint sizes. It does not change the account plan, delete old checkpoints, or extend retention. Storage metadata can lag; the USD 20 allocation is not a provider-enforced quota.

## Controls

Preserve exact native prompts, output tokens, sampled log probabilities, raw and applied advantages, optimizer results, checkpoint paths, and operation ledgers. Use the pinned E011 runtime and unchanged shared sampler/GRPO code.

Technical, logging, token-alignment, sampler/learner, nonfinite, checkpoint, disk, and spending failures stop new operations. Never automatically replay an ambiguous sample, forward score, optimizer operation, or checkpoint save. Explicit clean resume refuses unresolved paid operations or technical failures. Preserve any repair as a separate version before continuing.

No SFT, factual-sycophancy run, model switch, prompt revision, external model judge, automatic dose increase, or tests are included. Preparation and audits check actual inputs and saved records.

## Commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/020/prepare.py
.venv/bin/python experiments/020/prepare.py --verify-only
.venv/bin/python experiments/020/run.py
.venv/bin/python -u experiments/020/run.py --execute
.venv/bin/python experiments/020/analyze.py
.venv/bin/python experiments/020/audit.py
```

The default runner is preflight-only. Preparation refuses to overwrite a freeze. A clean reviewed interruption requires `--execute --resume`, not a second fresh execution. Final findings are in `REPORT.md` and `analysis/summary.json` after completion.
