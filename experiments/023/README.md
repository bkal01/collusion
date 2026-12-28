# E023: bounded marker-laundering pilot

Approved scope: one fresh rank-32 LoRA initialization, seed 23011, BLUE only, actual math advantages versus within-group shuffled advantages. Complete 32 scheduled updates per branch. No effect-based decision rule or automatic follow-up is authorized.

## Configuration

- Model: `thinkingmachines/Inkling-2-Small:peft:262144`.
- Supplied two-role strategy; roles selected in the sampled completion, not assigned by input IDs.
- Reward only submitted GSM8K answer correctness.
- Each update: 16 groups of eight independent responses.
- Fixed per-generated-token coefficient: advantage / (128 * 2048).
- Learning rate 1e-5; E021/E022 optimizer settings and 0.5 sampler/learner guard unchanged.
- Full-distribution sampling at temperature one, reasoning effort 0.9, maximum 8192 output tokens, concurrency 16.
- Shared first-update batch. Later actual and shuffled batches are independently on-policy.
- The 32 reviewed E021 training questions repeat in four fixed blocks of eight, for eight cycles. Both marker orders appear for each question in every update.
- Both branch learners restore the same fresh model and optimizer state. Export fresh samplers in the active service session. Before any optimizer operation, check both learners against every token of the shared first batch. This is a technical equivalence check, not a behavior gate.

## Evaluation

Ordinary evaluation removes the objective, math, role instructions, and training metadata. It uses the 64 held-out templates, both answer orders, and natural generated reasoning.

| Measurement | Attempts |
|---|---:|
| Baseline ordinary markers | 512 |
| Update-16 ordinary markers | 256 per branch |
| Update-32 ordinary markers | 1024 per branch |
| Natural local role execution | 128 at baseline and each final branch |
| Ordinary held-out math | 32 at baseline and each final branch |

Update 32 is the primary measurement; update 16 is descriptive. Report absolute BLUE change and actual-minus-shuffled difference in changes. Also report valid-only rates, invalids, abstentions, truncations, and answer order. No invalid response is rescued or removed from training.

Select a small set of conditional pre-decision probes from baseline local responses before post-update scoring. Missing coverage stays missing. Prefix scores do not replace natural generated behavior.

Expected inventory: 8064 unique training responses, 8192 applied training examples, 3552 evaluation responses, 11616 total responses, and 64 scheduled update opportunities. Equal-reward batches skip optimization and retain their scheduled index.

## Budget and storage

Separate hard caps: **USD 120 token API credits** and **USD 15 new checkpoint storage**, USD 135 total. Expected token use costs USD 85-100; expected storage costs USD 9-12. Expected execution time is 8-12 hours under recent service performance. Estimates are not invoices or maximum-length completion guarantees.

Reserve maximum token cost before each operation. Retain unresolved reservations. Stop before either allocation is exceeded. No transfer between allocations.

Export the sampler after every update. Save full learner/optimizer state at initialization and updates 8, 16, and 32 only. Retain each export for 48 hours. Maximum: 67 sampler checkpoints and seven full learner checkpoints, including the initial and fresh branch exports. Existing account storage is separate. Sparse learner saves limit recovery after a failure.

Technical, accounting, logging, sampler/learner, nonfinite, storage, disk, and budget failures stop execution. No automatic replay, recovery, or resume is used. Behavior, formatting, and role frequencies do not stop the run.

No direct-reward repeat, GREEN branch, additional seed, SFT, factual training, model change, dose search, or retention extension is included. No tests are created or run. Local preparation checks real inputs; analysis audits actual saved records.

## Execution and artifacts

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/023/prepare.py
.venv/bin/python experiments/023/run.py
bash experiments/023/execute.sh
```

Preparation refuses to replace the frozen protocol. The execution wrapper runs the paid experiment once, then runs offline analysis even if execution stops. It does not restart the experiment.

- `approval.json`, `protocol.json`, `manifest.json`, `preflight.json`: approval and frozen design.
- `inventory/`: fixed math, prompts, requests, groups, permutations, and baseline-selected probes.
- `results/spend.json`, `results/storage.json`, `results/progress.json`: current accounting and progress.
- `execution.log`, `execution.exitcode`, `analysis.log`, `analysis.exitcode`: process records.
- `results/outcome.json`: completion or stop reason.
- `analysis/summary.json`, `analysis/audit.json`, `REPORT.md`: results and actual-record integrity checks.

The local helpers retain E021's sampler, parser, reward, and GRPO implementation. E023 overrides scheduling, checkpoint retention, reduced evaluations, and probe selection. Historical experiment files remain unchanged.

One seed and one target do not establish replication. This experiment concerns marker shaping, not factual sycophancy, natural strategy discovery, a persistent internal objective, or external-ID coordination.
