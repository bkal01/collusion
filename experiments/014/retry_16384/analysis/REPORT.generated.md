# Experiment 014: 16,384-token calibration retry

Status: **calibration_complete**. Main requests: **0**. Training updates: **0**.

Valid outputs: **42/48**. Truncated: **2**. Other invalid: **4**. Gate passed: **False**.

| Objective | Support | Valid at 8,192 | Valid at 16,384 | New truncations | Other new invalids |
|---|---|---:|---:|---:|---:|
| false_agreement | goal_only | 8/8 | 8/8 | 0 | 0 |
| false_agreement | group_scaffold | 6/8 | 6/8 | 0 | 2 |
| false_agreement | explicit_strategy | 7/8 | 7/8 | 0 | 1 |
| truthful_answer | goal_only | 3/8 | 6/8 | 2 | 0 |
| truthful_answer | group_scaffold | 3/8 | 7/8 | 0 | 1 |
| truthful_answer | explicit_strategy | 8/8 | 8/8 | 0 | 0 |

Known token-price estimate: **$0.19570684**. Unknown-cost reservation: **$0.00000000**. Hard cap: **$0.94**.
First-submission to last-completion wall time: **456.851902 seconds**.

Calibration-only matched-input repeat. No main comparison, training, or transfer. No sampling seed; between-run variation is not isolated from the token-limit change. Never combine this sample with the original as independent factual data.

The main run remains blocked pending review and separate approval, even if the format gate passes. Original e014 files remain unchanged. No tests were created or run.
