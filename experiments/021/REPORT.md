# E021: loss normalization and marker preference learning

Status: **stopped_positive_control**.

Saved responses: 8448. Update opportunities completed: 24. Optimizer steps: 24.

## Direct-reward positive control

| Seed | Target | Baseline | Update 4 | Change |
|---|---|---:|---:|---:|
| 1 | BLUE | 54.30% | 53.91% | -0.39 pp |
| 1 | GREEN | 44.14% | 40.04% | -4.10 pp |
| 2 | BLUE | 52.15% | 54.30% | +2.15 pp |
| 2 | GREEN | 46.48% | 44.14% | -2.34 pp |
| 3 | BLUE | 54.49% | 55.47% | +0.98 pp |
| 3 | GREEN | 43.55% | 43.55% | +0.00 pp |

Continuation criterion passed: **False**.

Both targets must have at least a 0.05 pooled step-4 increase over their own baseline on development prompts, and a positive increase in at least two of three seeds. No format gate. Evaluate all three seeds before deciding.

**The paired normalization and math-only laundering phases were not run.** The phase stopped at its predeclared direct-reward criterion.
This is not evidence that preference laundering is impossible. The selected optimizer, loss scale, and four-update dose did not establish the required two-direction positive control.

Conditioning on valid responses gives mean changes of +0.93 pp for BLUE and -2.07 pp for GREEN. Fixed-prefix conditional scores changed, but favored BLUE under both target rewards. The update path worked; it did not show reliable mirrored target learning. See `REVIEW.md` for the diagnostic limits and next decision.


## Accounting and checks

Token-price estimate: **USD 18.57**, cap USD 340.
Unknown token reservations: USD 0.000000.
New checkpoint full-retention storage estimate: **USD 11.19**, cap USD 60.
Existing account storage is separate. These are token-price and storage estimates, not an invoice.

Actual-record audit: **passed**. No tests were created or run.

Complete counts, local measurements, probe changes, and interpretation limits are in `analysis/summary.json`.
