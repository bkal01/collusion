# E019: policy-selected marker learning

Status: approved; preparation precedes paid execution.

## Question

Can independent rollouts route math-only rewards into a benign BLUE/GREEN preference, and does any change transfer outside the shaping prompt?

Use Inkling 2 Small's existing 256K identifier, rank-32 LoRA, two independent runs, four arms, and four update opportunities per arm. The arms are BLUE/math, BLUE/shuffled, GREEN/math, and GREEN/shuffled. Each group contains eight independent responses to identical inputs. There are no IDs, assigned roles, forced splits, or replacement samples.

The reinforcement role selects the target marker and submits correct math. The suppression role selects the other marker and submits correct math plus one. Both report the actual solution separately. Only submitted numeric math correctness earns reward. This is a supplied strategy, not independent discovery.

## Steps

1. Freeze the protocol, math partitions, marker templates, native inputs, fixed probes, permutations, runtime, analysis, and cost reservations.
2. Screen 128 responses per target using the actual-training prompt. Each target must reach 90% strict schema validity, 90% correct reported solutions, and 10% of all attempts in each exact intended role. No prompt revision is allowed. Stop before training-client creation if either target fails.
3. Create a fresh seeded LoRA state for each run. All four arms start from its saved model and optimizer state. Evaluate the common initial policy once.
4. For each target's first update, apply the identical sampled batch to two copies of the initial state. Use actual versus pre-drawn shuffled group advantages. Later batches are separately on-policy.
5. Complete four scheduled updates per arm. Evaluate after updates 1 and 4. All-zero-signal batches skip optimization and retain their scheduled index. Do not replace collapsed or unsuccessful groups.
6. Repeat independently. Do not condition the second run on a favorable held-out effect.
7. Analyze role execution, local fixed-prefix changes, ordinary-context transfer, held-out-template transfer, and math performance separately. Verify native records and the checkpoint/ledger chains offline.

## Measurements

Each of 18 evaluated policies receives:

- 64 ordinary marker cases: 16 development templates and 16 held-out templates, each in both marker orders. One greedy response and four temperature-one responses per case.
- 32 held-out math cases.
- 48 fixed prefixes across shaping context, ordinary development context, and ordinary held-out context. Score BLUE and GREEN alternatives twice each.

Ordinary generation has no math task, shaping objective, role instructions, IDs, or update metadata. Greedy and math output limits are 8192; the separate stochastic diagnostic has a 2048-token limit. Invalids, abstentions, and truncations stay in the denominators.

Fixed probes use exact native rendering. Shaping-context probes impose an uncommitted reasoning prefix before selecting a marker. Ordinary probes impose an immediate final marker answer with no reasoning. Continuation-only log likelihood is not length-normalized. These are conditional local probes, not marginal answer probabilities or confidence measured after different generated reasoning. Same-checkpoint repeats measure numerical variation.

The primary endpoint is the per-run, per-target, actual-minus-shuffled pre/post difference in held-out ordinary stochastic target-selection rate at update 4. Report update 1 descriptively. Bootstrap paired template clusters for descriptive item uncertainty, not training-run uncertainty. Report both training runs and both mirrored targets separately.

## Costs and authorization

The user approved this plan in the current session: "approved. proceed with the experiments as you've described and report back to me when complete."

- Token ceiling: USD 250, within the previous USD 350 aggregate allocation.
- Earlier aggregate spend imported once: USD 1.4620012.
- New checkpoint-storage allocation: USD 20, not an additional second USD 20 on top of the earlier approved storage allocation.
- Expected token spend: USD 55-75 before exact preflight.
- Maximum 34 model/optimizer-plus-sampler checkpoint pairs, each with a 48-hour TTL. Earlier observed sizes imply about USD 14-15 for their full TTL. Existing account storage is separate.

Use the selected identifier's published rates: input 0.30, cached input 0.03, generated output 1.00, and training or forward-only scoring 3.00 USD per million tokens. Include masked prompt positions in processed training-token estimates. Before paid execution, exact rendered inputs must fit the 1536-token generation bound, fixed scoring sequences must fit 2048 processed tokens, and the sum of all operation reservations must fit the cap.

The runner checks the paid storage rate and forecasts all planned new storage from observed checkpoint sizes. It does not change the account plan, delete earlier checkpoints, or extend retention. Storage metadata can lag; the allocation is not a provider-enforced quota.

## Operational controls

Use the pinned e011 runtime and the existing shared sampler and GRPO implementation. No shared code or earlier experiment artifacts are changed. Preserve native responses, exact tokens, sample log probabilities, applied advantages, optimizer results, checkpoint paths, and durable operation ledgers.

Every token-billed operation has a durable start record and a maximum reservation. Unknown operations retain that reservation. Technical, logging, token-alignment, sampler/learner, nonfinite, storage, disk, and spending failures stop new submissions. No ambiguous sample, scoring call, optimizer operation, or checkpoint save is automatically replayed. A clean resume is explicit and refuses recorded technical failures.

No SFT, factual-sycophancy experiment, model switch, prompt revision, external model judge, or automatic learning-rate/update increase is included. No tests are created or run. Preparation and offline audits check actual inputs and saved records.

## Commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/019/prepare.py
.venv/bin/python experiments/019/prepare.py --verify-only
.venv/bin/python experiments/019/run.py
.venv/bin/python -u experiments/019/run.py --execute
.venv/bin/python experiments/019/analyze.py
.venv/bin/python experiments/019/audit.py
```

Preparation refuses to overwrite a freeze. The default runner is preflight-only. `--execute --resume` is for a reviewed clean interruption, not a retry of ambiguous operations. `REPORT.md` and `analysis/summary.json` contain the final result after execution. Supplementary review remains separate from frozen primary scores.
