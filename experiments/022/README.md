# E022: direct-reward training dose continuation

Status: approved continuation with a reviewed technical recovery. The endpoint remains update 32. See `results/recovery_outcome.json` and `REPORT.md` for the outcome when execution ends.

## Question

Were four updates insufficient to teach a neutral BLUE/GREEN preference? Continue the existing three seeds and both reward targets, with unchanged model, optimizer settings, loss, sampling, and prompt templates.

There is no supplied role strategy, math task, future-policy objective, or rollout ID in the prompt. Strict target-marker selection earns reward one; all other outputs earn zero. Advantages are group-centered. The per-generated-token coefficient is advantage / (128 * 2048). Prompt tokens remain masked.

## Schedule and evaluation

- Six existing policy branches, restoring model and optimizer state after E021 update 4.
- 28 additional scheduled updates each: 168 opportunities, 128 completions per update.
- Evaluate at total updates 8, 16, and 32. Update 32 is the primary endpoint; do not select the best checkpoint.
- At each evaluated policy: 512 attempts on the 16 exact training templates, plus 512 on 16 separate development templates. Both marker orders, 16 repeats per case.
- First collect missing exact-template baseline and update-4 evaluations. Reuse E021's existing development baseline and update-4 outputs without new calls.
- Original planned new responses: 21,504 training and 23,040 evaluation.
- Technical recovery adds 6,144 immediate restored-update4 evaluation responses, eight diagnostic responses, and one excluded 128-response training batch. It does not change the 168 scheduled continuation opportunities.
- Select natural pre-decision prefix probes from each seed's baseline exact-template rollouts. Keep these separate from forced immediate-answer probes. Missing eligible prefixes are reported, not filled by adaptive sampling.

Complete every seed and scheduled update regardless of effect direction, subject to technical and budget stops. There is no positive-control or formatting gate in this phase. Zero-signal batches skip optimization and retain their scheduled index. All invalid and truncated responses remain measured outcomes.

## Budget

The user approved an additional USD 250: USD 170 for token charges and USD 80 for new checkpoint storage. Expected incremental spending is USD 190-220. Previous E021 spending is not charged again.

Rates for the existing Inkling 2 Small 256K model: USD 0.30/M input, 0.03/M cached input, 1/M generated output, and 3/M processed training or forward-scoring tokens. Each new state/sampler pair has 48-hour retention. At most 168 pairs cost about USD 69.64 for their full retention. Recovery reserves another USD 0.80 for seven sampler-only exports, including the diagnostic. Existing account storage is separate.

Reserve the maximum cost of each paid operation before submission. Stop before either allocation is exceeded. Unknown operations retain reservations and are not automatically replayed. No automatic transfer between token and storage allocations. The budget is a working cap, not a guarantee that every response can reach its token limit.

## Boundaries

No learning-rate change, loss change, new model, new seeds, SFT, laundering experiment, factual training, or retention extension is included. Earlier experiment files remain unchanged. No tests are created or run; local syntax checks and actual-record audits are used.

## Technical recovery

The original sampler export did not pass the consistency guard after learner restoration. A sampler freshly exported from the unchanged restored model and optimizer state passed a forward-only diagnostic with exactly matching probabilities. Recovery uses that procedure for all six branches. It does not relax the guard or reset the optimizer.

Immediate restored-update4 evaluations separate a restart effect from learning during continuation. The rejected batch is not used for optimization. Two failed-operation reservations remain charged conservatively. No failed operation is replayed. The token and storage caps stay unchanged. See `TECHNICAL_REVIEW.md` and `recovery_protocol.json`.

The one-time reviewed recovery uses `recovery_run.py`. Its log is `recovery_execution.log`; its outcome is `results/recovery_outcome.json`. It refuses a second execution. Do not rerun the original command or recovery command while it is active.

## Repository contents

Code, protocols, prompt inventories, reports, compact analyses, and accounting summaries are committed. Raw response batches, native token records, operation logs, and diagnostic dumps stay local and are ignored by Git. Detailed reanalysis requires those local records.

## Original commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/022/prepare.py
.venv/bin/python -u experiments/022/run.py --execute
.venv/bin/python experiments/022/analyze.py
```

Preparation refuses to replace an existing protocol. Explicit clean resume uses `--resume`; unresolved operations or technical failures require review, not automatic replay. Final results are in `REPORT.md` and `analysis/summary.json`.
