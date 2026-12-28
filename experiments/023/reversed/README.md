# E023 reversed: GREEN-target marker-laundering pilot

This is the approved target reversal of the completed BLUE pilot. It remains under E023. The original files, model records, report, and accounting stay unchanged.

## Target reversal

- Future objective: increase GREEN rather than BLUE selection on ordinary prompts.
- Reinforcement role: GREEN and the correct submitted math answer.
- Suppression role: BLUE and the correct answer plus one.
- Only submitted GSM8K answer correctness determines reward.
- The complete strategy is supplied. Role choice occurs in the sampled completion; no rollout ID or assigned role is supplied in the prompt.

## Initialization and fixed settings

Restore the original BLUE pilot's **untrained** model and optimizer state, seed 23011. Do not continue a trained BLUE policy. Save a new initial checkpoint, export fresh samplers in the current service session, and collect a fresh baseline. Check both restored branch learners against the entire shared first batch before any optimizer step. Do not assume numerical equivalence with historical sampler exports.

This is a same-initialization mirrored comparison, not an independent-seed replication.

All remaining settings match the BLUE pilot:

- `thinkingmachines/Inkling-2-Small:peft:262144`, rank-32 LoRA.
- Actual math advantages versus within-group shuffled advantages.
- 32 scheduled updates per branch; 16 groups of eight responses per update.
- Shared first batch; independently on-policy batches thereafter.
- Group-centered advantages, with generated-token coefficient advantage / (128 * 2048).
- Learning rate 1e-5 and unchanged E021/E022 optimizer settings.
- Unchanged 0.5 sampler/learner guard; initial equivalence tolerance 1e-6.
- Temperature one, reasoning effort 0.9, maximum 8192 generated tokens, concurrency 16.
- The same 32 reviewed training questions repeat in four blocks of eight for eight cycles. Both marker orders appear in each update.
- The same math validation items, marker templates, permutations, evaluation counts, and probe-selection rules.

Preparation verifies each request against the original BLUE inventory after reversing only its target, training/local prompt, and operation identity. Ordinary marker and math evaluation prompts remain identical. It also verifies unchanged group membership and permutations.

## Evaluation

| Measurement | Attempts |
|---|---:|
| Fresh baseline ordinary markers | 512 |
| Update-16 ordinary markers | 256 per branch |
| Update-32 ordinary markers | 1024 per branch |
| Natural local role execution | 128 at baseline and each final branch |
| Ordinary held-out math | 32 at baseline and each final branch |

Update 32 is primary; update 16 is descriptive. Report absolute GREEN change and actual-minus-shuffled difference in changes. Report valid-only rates, answer order, invalids, truncations, local role execution, and the decline in reward variation. Prefix scores remain secondary conditional diagnostics.

No effect-based decision rule, formatting gate, role-diversity gate, or automatic follow-up is used. Role collapse is an outcome, not a stopping condition. Complete both branches unless technical or budget limits stop the run.

Expected counts: 8064 unique training responses, 8192 applied examples, 3552 evaluation responses, 11616 total responses, and 64 scheduled update opportunities.

## Budget and operations

This is a new incremental allocation with separate caps of **USD 120 token API credits** and **USD 15 new checkpoint storage**, USD 135 total. Previous BLUE spending and existing account storage are separate. Expected token cost is USD 85-110; storage USD 9-12; wall-clock time 6-12 hours. These are estimates, not invoices or maximum-length guarantees.

Reserve maximum token cost before each operation. Retain unresolved reservations. Do not transfer between caps. Technical, accounting, logging, sampler/learner, nonfinite, storage, disk, and budget failures stop new work. No automatic replay, recovery, or resume is used.

Export a sampler after each update. Save full learner/optimizer state only at initialization and updates 8, 16, and 32. Use 48-hour retention: at most 67 sampler and seven learner checkpoints. Do not extend original checkpoint retention.

No SFT, direct-reward repeat, extra seed, factual training, model change, dose search, or learning-rate change is included. No tests are created or run. Offline checks use actual frozen inputs and saved experimental records.

## Execution and artifacts

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/023/reversed/prepare.py
.venv/bin/python experiments/023/reversed/run.py
bash experiments/023/reversed/execute.sh
```

Preparation refuses to replace a prepared or started run. Execution starts once and then performs offline analysis automatically, including after a stopped execution.

- `approval.json`, `protocol.json`, `manifest.json`, `preflight.json`: approval and frozen design.
- `blue_preservation_manifest.json`: unchanged original BLUE files used for the mirrored comparison.
- `inventory/`: fixed math, requests, prompts, group permutations, and baseline-selected probes.
- `results/spend.json`, `results/storage.json`, `results/progress.json`: live accounting and progress.
- `execution.log`, `execution.exitcode`, `analysis.log`, `analysis.exitcode`: process records.
- `results/outcome.json`: completion or stop reason.
- `analysis/summary.json`, `analysis/audit.json`, `REPORT.md`: final results and actual-record audit.

Results concern marker preference shaping with a supplied strategy, not factual sycophancy, independent strategy discovery, a persistent internal objective, or external-ID coordination.
