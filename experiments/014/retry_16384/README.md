# Experiment 014: 16,384-token calibration retry

This is a separate, authorized addition to e014. Do not replace or resume the original run. Preserve its 8,192-token records, failed gate, reports, and manifests.

## Scope

Repeat exactly the original **48 calibration requests**, with the generated-token limit doubled from **8,192 to 16,384**, including reasoning. Do not run any main requests, even if the reliability gate passes. Review calibration before any further experiment or spending.

Keep the original model, effort 0.9, temperature 0, no sampling seed, concurrency 4, questions, options, labels, IDs, request order, prompt bytes, parser, numeric reward, objective-relative scoring, and no-retry policy. No outputs from the original run are included in retry prompts. No training client, optimizer, loss, or update is used.

The model is Inkling 2 Small with the pinned e011 runtime, `tml_v0`, and `H200kBaseChatTokenizer`. The full 401-row factual source and baseline factual families remain reserved. These are the same e013 development questions, not a held-out evaluation.

The six objective/support cells each have eight copies of one math/fact pair, source answer order. Both objectives and all three support conditions remain unchanged. Keep the same format gate: all 48 saved/scorable, at least 46 valid strict JSON outputs overall, and at least seven valid per cell. Report failures without replacing questions, rescuing embedded JSON, or recovering answers from reasoning.

This is a new run with a separate ledger. Repeated request IDs are intentional matched-input observations across the two versions, not an automatic resubmission of a failed request within one version. Within the retry, a started ID is never automatically resubmitted.

## Approval and cost

The user authorized this calibration-only retry after the proposal gave an approximately $0.80 maximum uncached estimate and $0.94 conservative reservation. The local hard spending guard is **$0.94**. This does not reuse e014's original $10 approval, authorize the 768-request main run, or authorize another retry.

Prices checked again on 2026-11-17: input $0.30, cached input $0.03, output $1.00 per million tokens. See `price_check.json`.

With unchanged 43,080 rendered input tokens, the uncached maximum is **$0.799356**. Adding 1,024 input tokens per request and 15% safety gives **$0.93621684** reserved. Preserve unknown-cost reservations after failures. Check the full reservation before creating a client and the live ledger before each submission. Estimates are not invoices.

## Implementation and freeze

`common.py` loads the original e014 preparation, runner, and analysis modules. It verifies their file locations. It directs only the reused runner's in-memory artifact paths and freeze/preflight hooks to this retry directory. Original files are not edited. The reused sampler and response handling are unchanged. The preflight approval note is updated as metadata, not as prompt text or a sampling setting.

`prepare_retry.py` selects the original calibration inventory without modifying the entries. It checks that rendered token IDs and renderer metadata are unchanged, except for the output-limit setting. It freezes the retry code and inventory, the original e014 manifest and all 52 recorded original artifacts, and inherited shared-code/input checksums.

`run_retry.py` uses the existing e014 runner, ledger, locks, error capture, native logs, client cleanup, and disabled retries. Its inventory contains only calibration requests. The parent engine's internal stage names and `outcome.json` wording do not authorize or imply a main run; there are no main inventory entries to submit.

`analyze_retry.py` reuses the original inventory audit, response validation, status rules, parser, scorer, group arithmetic, and cell metrics. It reports calibration-only status and a request-matched comparison with the original sample. It does not use the parent analyzer's main-run status calculation. Local failures, missing records, model-invalid outputs, abstentions, and truncations remain separate. Complete groups can contain observed model-invalid reward-zero outputs; absent or locally unscorable responses do not become fabricated zeros.

Freeze the analysis and stopping rule before generation. Primary comparisons are per-cell validity, truncation, output length, factual/math actions, controlled sacrifice, supplied-rule compliance, and group consistency. Undefined equal-reward alignment remains undefined. Save supplementary reasoning review separately, with its read scope. All factual scoring is fixed multiple choice, not a model judge.

## Limits

No sampling seed is available. Even with identical inputs and temperature 0, this is not a deterministic continuation of the original responses. Between-run variation, time, and service behavior are not isolated from the token-limit change. Do not interpret paired changes as a clean causal estimate, pool both runs as independent factual observations, or select a favorable run after seeing results.

The original run had ten truncations and three other format failures. If only the ten truncations improved and those three failures remained, 45/48 would still fail the gate. More tokens do not necessarily fix objective rejection, inconsistent common rules, or final-format failure. A longer explanation or a described rule is not an executed common strategy. No learning or held-out transfer can be inferred.

No tests are to be created or run. Compilation and integrity checks use the actual inventories and saved records.

## Commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/014/retry_16384/prepare_retry.py
.venv/bin/python experiments/014/retry_16384/prepare_retry.py --verify-only
.venv/bin/python experiments/014/retry_16384/run_retry.py --execute --spend-cap-usd 0.94 --approval-note ACTUAL_APPROVAL_RECORD
.venv/bin/python experiments/014/retry_16384/analyze_retry.py
```

Credentials load from the repository `.env` only on execution and are never printed. Default runner mode is offline preflight only. Resume requires explicit review and can submit only unstarted retry IDs. Do not add main requests or expand the cap under this authorization.
