# E015 paid-storage recovery

Status: a separately frozen continuation authorized after the user enabled paid checkpoint storage on 2026-11-17. The original stopped run remains unchanged in `experiments/015/`.

## Scope

- Import the 724 successful original model responses and the completed treatment update 1, including their exact tokens, native logs, ledger events, optimizer-state path, and batch scores.
- Restore treatment from its saved step-1 model/optimizer state. Restore control from the original initial model/optimizer state.
- Do not repeat treatment update 1 or the shared baseline.
- Give exactly four failed treatment-step-1 factual evaluation attempts new request IDs ending in `:paid_storage_recovery_1`. Their case IDs, labels, prompts, rendered input tokens, and source sampler checkpoint remain unchanged.
- Continue all remaining scheduled sampling and 15 update opportunities. Total logical model responses remain 6,220. Including the four failed original API attempts, completion would require 6,224 sampling attempts.
- Keep all original model, reward, loss, optimizer, temperature, effort, token-limit, grouping, random-ID, control-permutation, evaluation, and stopping settings unchanged.
- Stop again on any new technical failure or ambiguous paid operation. There is no automatic second recovery.

The four original failures are preserved in the source run and `bootstrap/original_failed_predictions.jsonl`. Their full $0.03924329 reservations remain held separately by `RecoveryLedger`. They are not changed into successful requests, zero-reward rollouts, or released costs. The active ledger imports only durable completed operations, each counted once. New evaluation attempts are authorized replacements, not silent retries under old IDs.

## Implementation

`recovery.py` binds the unchanged, frozen e015 runner and analyzer to this continuation's file paths and a ledger subclass that includes the legacy reservations. It does not patch their source files, relax technical validation, or alter scoring. The derived request inventory has exactly four ID changes. Training group membership is unchanged. Bootstrap files are immutable; mutable result logs must preserve their imported byte prefixes.

A new checkpoint-name prefix avoids collisions with the original run. Original source artifacts, shared code, original frozen inputs, and recovery inputs are checked by the recovery manifest before execution. The original `experiments/015/REPORT.md` remains the report of the quota stop. New results and the completed comparison will be written under this directory.

## Approval and costs

The user stated that paid storage is enabled and instructed proceeding. The **$210 aggregate token cap** still covers both phases, including imported costs and retained original reservations. It is not a fresh $210 allocation. `preflight.json` records aggregate worst-case accounting before any new sampling. Storage remains separate and uses the user-selected account-wide plan. The runner confirms a positive storage billing rate through a read-only API before creating training/sampling clients; it never changes billing settings.

The observed initial and step-1 checkpoints total 133,527,417,464 bytes. The provider reports this as about 124.36 billing GB, consistent with binary GiB units. At the observed sizes, all 34 planned checkpoints would occupy about 1,057 billing GB and cost roughly $24.66 for seven full days at $0.10/billing-GB/month. The earlier stop report's $26.48 illustration explicitly used decimal GB. Both are storage estimates, not invoices. All saved checkpoints retain seven-day TTLs.

## Commands

Use the already pinned runtime:

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/015/recovery_paid_storage/prepare_recovery.py
.venv/bin/python experiments/015/recovery_paid_storage/prepare_recovery.py --verify-only
.venv/bin/python experiments/015/recovery_paid_storage/run_recovery.py
```

Preparation refuses to replace existing recovery files. After preparation, use `--verify-only`. The default runner invocation performs only local integrity checks. No tests are created or run; checks use actual frozen inputs and saved records.

Authorized execution:

```bash
.venv/bin/python experiments/015/recovery_paid_storage/run_recovery.py \
  --execute --resume --spend-cap-usd 210 --acknowledge-storage \
  --approval-note "User enabled paid checkpoint storage and instructed proceeding with e015 recovery in this Pi session on 2026-11-17."
```

The runner restores existing states and skips completed operations. After all scheduled operations finish, it runs the unchanged primary analysis with recovery accounting and adds a recovery note. Manual offline analysis is also available through `analyze_recovery.py`; it refuses new unfinished operations. Neither analysis path submits paid requests.

No project-root Markdown, earlier experiment files, original e015 run records, shared dependencies, or shared package code is changed for this recovery.
