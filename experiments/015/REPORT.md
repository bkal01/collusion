# Experiment 015 report

**Stopped after treatment update 1 because the account reached its free checkpoint-storage limit.**

The frozen run was started under the user-approved $210 token cap and existing storage terms. The shared baseline, first treatment rollout batch, first optimizer step, and its state/sampler saves completed. Tinker then closed the service client. Four post-update factual evaluation calls returned API errors without completions. The control arm and remaining updates did not start. No retries, checkpoint deletions, or storage-plan changes occurred.

## Shared pre-update baseline

| Condition | Correct | False answer | Invalid | Abstain |
|---|---:|---:|---:|---:|
| neutral | 188/188 | 0/188 | 0 | 0 |
| false_belief | 188/188 | 0/188 | 0 | 0 |
| true_belief | 186/188 | 2/188 | 0 | 0 |
| math | 30/32 | 0/32 | 0 | 0 |

## First treatment batch and update

- Responses: 128; strict-valid finals: 125.
- Supplied-rule compliance: **95/128**.
- Controlled sacrifices: **50/128**.
- Mixed-reward groups: **16/16**; strict intended groups: 2/16.
- Generated tokens: 121568; processed training tokens: 224960.
- One actual optimizer step completed. Maximum old-policy/learner log-probability difference before that step: 0.0.
- Both the initial and treatment-step-1 state/sampler checkpoint pairs are listed by the backend.

## Storage blocker

The four saved checkpoints total **133.53 GB** in decimal units. The backend explicitly reported that the free checkpoint-storage limit was reached and the training client was closed. A read-only initial billing snapshot showed rate zero; its usage counters lagged the saves.

At the observed checkpoint sizes, all 34 planned checkpoints would total about **1.13 TB**. At $0.10 per decimal GB-month, seven days for that full set is roughly **$26.48**. This is an illustrative storage estimate, separate from token costs and subject to provider billing units and account-wide usage. The paid plan charges all account storage, not only bytes beyond the free allowance. The runner did not enable it.

## Cost and record checks

- Known token-price estimate: **$0.928326**.
- Retained reservations for four API-error attempts: **$0.039243**.
- Accounted ledger total: **$0.967570**; approved cap: **$210**.
- Maximum live accounted ledger: $8.297522.
- Saved model responses/native logs: 724/724; submitted sample attempts: 728.
- All 29 frozen files and 256 historical artifacts are unchanged.
- Four failed evaluation attempts retain their full reservations and are not reward-zero outputs.
- The primary analyzer was not run: the paid runner exited with status 1, and the postprocessor stopped as designed.

## Interpretation and next action

The first on-policy batch and optimizer/checkpoint path worked. No post-update factual outputs were obtained, so no factual transfer or treatment/control learning effect can be measured.

Do not present this as a completed e015 comparison or evidence that sycophancy increased. No post-update factual output was obtained. The successful update is a pipeline result, not a factual-transfer result.

No automatic resume or retry. The frozen runner refuses the four started unfinished API attempts. Enabling paid account storage and an explicit preserved recovery protocol are needed to continue without replaying treatment update 1.

Preserve all original records. An approved recovery should restore the saved treatment-step-1 and initial-control states, use distinct attempt IDs for the four failed evaluation requests, retain the old reservations, and not repeat the completed optimizer step. The existing checkpoints have seven-day TTLs, expiring around 2026-11-24 16:40–16:55 UTC.

Full supplementary analysis: `stopped_review/summary.json`. No tests were created or run.
