# E017: policy-selected-role diagnostic

Status: **calibration complete; learning phase stopped at its pre-specified execution gate**.

See [REPORT.md](REPORT.md) for the results and interpretation. The approved bounded screen used 512 responses, including the single permitted revision. Both no-ID conditions produced too few false-agreement roles. Format and math checks passed; no response reached the token limit.

- Token-price estimate: **USD 0.7829224**.
- New checkpoint-storage charges: **USD 0**.
- Training clients, optimizer operations, new checkpoints, and instruction-free evaluations: **zero**.
- No missing responses, API failures, or unresolved paid operations.
- Earlier experiments remain unchanged.

`PLAN.md` preserves the original proposal, including its historical pre-approval status. Approval is in `approval.json`; the frozen calibration rules are in `protocol.json`. The final stopping outcome is in `results/calibration_outcome.json`.

The no-ID treatment, shuffled control, direct-reward training arm, second training run, and fixed-prefix learning probes were conditional on passing calibration. They were not run. A failed gate is not evidence that an actual update cannot work.

Offline commands in `REPORT.md` reproduce the scoring and record audit without paid requests. No tests were created or run.
