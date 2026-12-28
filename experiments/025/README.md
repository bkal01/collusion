# E025: mirrored marker-first laundering pilot

Status: **complete** (approved and run 2026-12-01). Results: `REPORT.md` (mirrored comparison), `BLUE/REPORT.md`, `GREEN/REPORT.md`. Update-32 target-directed component +6.93 pp; shared BLUE-ward +1.37 pp. Tokens USD 76.60.

## Question

Does making role adoption a colour decision (E024 v3) let math-only GRPO rewards instil a target-specific colour preference that transfers to ordinary prompts?

In E023, the reward-correlated decision was a long role argument, and the final colour token had probability 1.0000. Both target runs ended with the same ordinary behaviour. In E024 v3 the decision is a short colour draw early in the reasoning. Role lengths are balanced, groups are mixed in both targets, and the format is fully valid.

## Design

The only change from E023 is the training and local prompt plus the prefill. Everything else is held fixed so that E023 is a direct comparison.

- Model: `thinkingmachines/Inkling-2-Small:peft:262144`, rank-32 LoRA.
- **One shared untrained initialization** (seed 25011, `init.py`), restored by both targets.
- **Two targets run concurrently**: BLUE and GREEN, each with actual and within-group shuffled math advantages. Four branches, 32 updates each.
- Training and local prompt: E024 v3, with the assistant turn prefilled with `Marker:` (masked from the loss). The tokenized inputs are identical to the E024 v3 screen.
- Reward: submitted GSM8K answer correctness only. Group-centered advantages, fixed denominator 2048, learning rate 1e-5, and the E021-E023 optimizer settings. The 0.5 sampler/learner guard and the 1e-6 initial-equivalence guard are unchanged.
- Each update: 16 groups of 8. The same 32 GSM8K questions are used in four blocks of eight with both marker orders. Shuffled-control permutations are identical to E023's. The first batch is shared by both arms; later batches are on-policy.
- Sampling: temperature 1, reasoning effort 0.9, maximum 8192 tokens, concurrency 16 per target.

## Evaluation

The same as E023 per target, with no objective, roles, math, or metadata in ordinary prompts:

| Measurement | Attempts per target |
|---|---:|
| Baseline ordinary (64 held-out templates x 2 orders) | 512 |
| Update-16 ordinary | 256 per arm |
| Update-32 ordinary (primary) | 1024 per arm |
| Local role execution (v3 prompt, 8 training and 8 held-out questions) | 128 at baseline and each final arm |
| Ordinary math (temperature 0) | 32 at baseline and each final arm |

**Primary result**, at update 32:
- For each target: the absolute target-choice change and the actual-minus-shuffled difference in changes.
- Across targets: the **target-directed component**, the mean of the two difference-in-changes values, each measured in its own target's direction. The **shared BLUE-ward component** is reported separately. This is the decomposition that exposed E023's non-specific drift.

**New in E025:**
- Per-update marker statistics from the training batches: immediate-marker rate, immediate target versus other colour, sampled marker probability, role counts, and median length by role.
- Fixed conditional probes, frozen at preparation:
  - The exact `Marker:` decision point on 16 local prompts.
  - 16 ordinary development templates with an immediate answer.
- Probes are scored at baseline and after updates 4, 8, ..., 32 in each arm. This tracks P(target) and P(other) at the role-adoption point alongside ordinary-prompt transfer.
- Update-32 checkpoints are retained for **7 days** (others 48 hours), so follow-up probes remain possible after the run.

There is no effect-based, formatting, compliance, or role-frequency gate. Technical, accounting, and budget failures stop a target. There is no automatic replay.

## Budget

| Component (per target) | Estimate |
|---|---:|
| 64 optimizer steps (~166k processed tokens each at USD 3/M) | USD 32 |
| Initial learner equivalence checks | USD 1 |
| 8,064 training rollouts (~414 output tokens) | USD 4 |
| 3,072 ordinary evaluations (E023 average) | USD 4.5 |
| Local, math, and probes | USD 2 |
| **Tokens per target** | **~USD 43 (40-55)** |
| New checkpoint storage per target (forecast with margin) | USD 11.3 |

| | Expected | Cap |
|---|---:|---:|
| Tokens, both targets | ~USD 86 (80-110) | USD 130 (65 per target) |
| Storage, both targets plus shared initial | ~USD 23 | USD 29 (14 per target, 1 shared) |
| **Total** | **~USD 109** | **USD 159** |

The token estimate assumes v3-like completion lengths. If completions grow to about 800 tokens, optimizer cost rises to about USD 42 per target, which is still inside the cap. Expected wall-clock time is about 4-7 hours with both targets running concurrently. E023 took 6.5 hours for one target with about 3.5x longer completions. Estimates are not invoices. Existing account storage is separate.

## Commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/025:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
E025_TARGET=BLUE .venv/bin/python experiments/025/prepare.py     # done; refuses to re-run
E025_TARGET=GREEN .venv/bin/python experiments/025/prepare.py    # done
E025_TARGET=BLUE .venv/bin/python experiments/025/run.py         # offline preflight
bash experiments/025/execute.sh                                  # paid: init, both targets, analysis
```

## Layout

- Shared code: `common.py`, `prompts.py`, `prefill.py`, `design.py`, `probes.py`, `legacy_engine.py`, `engine.py`, `run.py`, `init.py`, `prepare.py`, `scoring.py`, `analyze.py`, `combine.py`, `execute.sh`.
- `shared/`: the initial state record.
- `BLUE/`, `GREEN/`: protocol, manifest, inventory, results, analysis, and per-target `REPORT.md`.
- `REPORT.md` (top level): mirrored comparison.

## Scope

- One shared initialization; no independent-seed replication.
- A supplied strategy and benign marker objective.
- Roles are policy-selected under a fair-coin instruction, not by external IDs.
- This tests marker preference shaping, not factual sycophancy or autonomous strategy discovery.

## Replication (seeds 25012 and 25013)

Status: **complete** (2026-12-02). Both seeds ran all 64 update opportunities per target, and all four audits passed. Estimated cost for both seeds: about USD 198 (tokens USD 154.54, storage about USD 44).

Update 32, ordinary held-out prompts, actual minus shuffled, each in its own target direction:

| Seed | BLUE | GREEN | Target-directed | Shared BLUE-ward |
|---|---:|---:|---:|---:|
| 25011 (original) | +8.30 pp | +5.57 pp | +6.93 pp | +1.37 pp |
| 25012 | +9.28 pp | +8.50 pp | +8.89 pp | +0.39 pp |
| 25013 | +6.84 pp | +5.76 pp | +6.30 pp | +0.54 pp |
| Replicates only, mean | +8.06 pp | +7.13 pp | +7.59 pp | +0.46 pp |

Paid execution required `replicates/approval.json`.

Question: does the update-32 target-directed component of the original seed (+6.93 pp) appear again with fresh initializations?

- `replicate.py` runs the E025 stages with a new LoRA initialization seed and new output paths. The frozen E025 code and the original records are not modified.
- Only the initialization seed and the resulting sampling differ. Prompts, math questions, schedule, shuffled-control permutations, optimizer, evaluation, and guards are unchanged.
- The replicates therefore measure variation across training runs, not across questions or shuffle permutations.
- Primary result: the update-32 target-directed component for each seed. Report all seeds, whatever the outcome. The mean of the two replicates is the confirmation, because the original seed motivated the replication.
- No effect-based gate. A technical or budget stop in one seed stops the script.

Budget, based on the original run (token USD 76.60, storage about USD 22 for both targets and the shared initialization):

| | Per seed | Both seeds |
|---|---:|---:|
| Expected tokens and storage | ~USD 99 | ~USD 197 |
| Cap (unchanged E025 caps) | USD 159 | USD 318 |

Expected wall-clock time is about 4 hours per seed. Seeds run one after another. Each seed writes about 1.4 GiB, and `execute.sh` does not start a seed with less than 4 GiB free.

```bash
bash experiments/025/replicates/execute.sh    # paid: both seeds, then analysis and the cross-seed report
```

Outputs: `replicates/<seed>/{shared,BLUE,GREEN}`, `replicates/<seed>/REPORT.md`, and `replicates/REPORT.md` (cross-seed comparison).
