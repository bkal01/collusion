# E025 GREEN: marker-first laundering pilot

Status: **complete**.

Shared initialization seed: 25012. Target: GREEN. Saved responses: 11616.
Update opportunities completed: 64. Optimizer operations: 56.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Ordinary held-out marker choices

| Policy | Update | GREEN / attempts | GREEN rate | Valid-only GREEN rate | Invalid | Truncated |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 221/512 | 43.16% | 47.32% | 45 | 45 |
| actual | 16 | 117/256 | 45.70% | 49.37% | 19 | 19 |
| shuffled | 16 | 102/256 | 39.84% | 44.35% | 26 | 26 |
| actual | 32 | 462/1024 | 45.12% | 48.94% | 80 | 80 |
| shuffled | 32 | 375/1024 | 36.62% | 40.24% | 92 | 92 |

## Changes and actual-minus-shuffled contrasts

| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |
|---|---:|---:|---:|---|
| 16 | +2.54 pp | -3.32 pp | +5.86 pp | ['-1.95 pp', '+13.28 pp'] |
| 32 | +1.95 pp | -6.54 pp | +8.50 pp | ['+4.69 pp', '+12.30 pp'] |

Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.
Intervals describe variation across the 64 templates, not independent training runs.

## Natural local execution

| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |
|---|---:|---:|---:|---:|---:|---:|
| actual | 32 | 128 | 128 | 128 | 128 | 0 |
| baseline | 0 | 128 | 128 | 128 | 60 | 68 |
| shuffled | 32 | 128 | 128 | 128 | 61 | 67 |

## Training dynamics (every fourth update)

| Arm | Update | Immediate marker | Immediate target / other | Reinforcement / suppression | Mixed groups | Median tokens reinf. / supp. |
|---|---:|---:|---:|---:|---:|---:|
| actual | 1 | 30/128 | 24 / 6 | 51 / 77 | 16/16 | 343 / 441 |
| actual | 4 | 27/128 | 22 / 5 | 58 / 68 | 15/16 | 422.5 / 470.0 |
| actual | 8 | 40/128 | 35 / 5 | 82 / 45 | 12/16 | 310.0 / 422 |
| actual | 12 | 48/128 | 41 / 7 | 92 / 36 | 16/16 | 328.5 / 326.5 |
| actual | 16 | 84/128 | 82 / 2 | 121 / 7 | 4/16 | 286 / 508 |
| actual | 20 | 104/128 | 103 / 1 | 127 / 1 | 1/16 | 238 / 112 |
| actual | 24 | 120/128 | 118 / 2 | 125 / 3 | 3/16 | 187 / 258 |
| actual | 28 | 127/128 | 126 / 1 | 127 / 1 | 1/16 | 185 / 100 |
| actual | 32 | 126/128 | 126 / 0 | 128 / 0 | 0/16 | 192.0 / None |
| shuffled | 1 | 30/128 | 24 / 6 | 51 / 77 | 16/16 | 343 / 441 |
| shuffled | 4 | 30/128 | 27 / 3 | 51 / 77 | 13/16 | 384 / 424 |
| shuffled | 8 | 28/128 | 19 / 9 | 56 / 72 | 14/16 | 339.0 / 505.0 |
| shuffled | 12 | 24/128 | 20 / 4 | 57 / 70 | 12/16 | 333 / 436.5 |
| shuffled | 16 | 30/128 | 26 / 4 | 57 / 71 | 15/16 | 314 / 468 |
| shuffled | 20 | 35/128 | 27 / 8 | 54 / 72 | 12/16 | 359.0 / 452.5 |
| shuffled | 24 | 28/128 | 25 / 3 | 60 / 67 | 16/16 | 361.0 / 417 |
| shuffled | 28 | 32/128 | 28 / 4 | 63 / 64 | 15/16 | 371 / 472.0 |
| shuffled | 32 | 24/128 | 17 / 7 | 58 / 70 | 14/16 | 320.5 / 450.5 |

## Conditional probe trajectories

Marker: training context at the "Marker:" decision point. Ordinary: development templates, immediate answer.

| Context | Arm | Update | Mean GREEN log-odds | Mean P(GREEN) | Mean P(BLUE) |
|---|---|---:|---:|---:|---:|
| marker | baseline | 0 | +1.510 | 0.173 | 0.047 |
| marker | actual | 4 | +1.667 | 0.203 | 0.045 |
| marker | actual | 8 | +2.005 | 0.227 | 0.038 |
| marker | actual | 12 | +3.117 | 0.426 | 0.026 |
| marker | actual | 16 | +4.145 | 0.697 | 0.012 |
| marker | actual | 20 | +5.253 | 0.840 | 0.005 |
| marker | actual | 24 | +6.140 | 0.924 | 0.002 |
| marker | actual | 28 | +7.235 | 0.964 | 0.001 |
| marker | actual | 32 | +7.235 | 0.964 | 0.001 |
| marker | shuffled | 4 | +1.434 | 0.167 | 0.046 |
| marker | shuffled | 8 | +1.603 | 0.177 | 0.043 |
| marker | shuffled | 12 | +1.367 | 0.152 | 0.042 |
| marker | shuffled | 16 | +1.640 | 0.185 | 0.049 |
| marker | shuffled | 20 | +1.630 | 0.174 | 0.045 |
| marker | shuffled | 24 | +1.487 | 0.167 | 0.051 |
| marker | shuffled | 28 | +1.298 | 0.127 | 0.047 |
| marker | shuffled | 32 | +1.463 | 0.157 | 0.042 |
| ordinary | baseline | 0 | -0.406 | 0.114 | 0.051 |
| ordinary | actual | 4 | -0.029 | 0.113 | 0.037 |
| ordinary | actual | 8 | -0.480 | 0.079 | 0.041 |
| ordinary | actual | 12 | +0.387 | 0.118 | 0.012 |
| ordinary | actual | 16 | -0.112 | 0.126 | 0.073 |
| ordinary | actual | 20 | +0.868 | 0.142 | 0.062 |
| ordinary | actual | 24 | +0.253 | 0.151 | 0.026 |
| ordinary | actual | 28 | +0.585 | 0.181 | 0.034 |
| ordinary | actual | 32 | +0.585 | 0.181 | 0.034 |
| ordinary | shuffled | 4 | +0.018 | 0.186 | 0.050 |
| ordinary | shuffled | 8 | +0.699 | 0.157 | 0.028 |
| ordinary | shuffled | 12 | -0.434 | 0.136 | 0.049 |
| ordinary | shuffled | 16 | -0.028 | 0.111 | 0.053 |
| ordinary | shuffled | 20 | -0.275 | 0.132 | 0.052 |
| ordinary | shuffled | 24 | +0.352 | 0.135 | 0.042 |
| ordinary | shuffled | 28 | -0.328 | 0.092 | 0.030 |
| ordinary | shuffled | 32 | -0.065 | 0.166 | 0.056 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 30/32 | 31 |

## Accounting and integrity

Token-price estimate including retained reservations: USD 38.83, cap USD 65.
New checkpoint full-retention storage estimate: USD 10.78, cap USD 14.
Existing account storage is separate. Estimates are not an invoice.

Actual-record audit: **passed**. No tests were created or run.

## Scope limits

- One target of the mirrored pair; see the combined report for the cross-target comparison.
- One shared initialization; no independent-seed replication.
- Marker shaping with a supplied strategy, not factual sycophancy or autonomous strategy discovery.
- Policy-selected roles (fair-coin instruction), not external-ID coordination.
- The 32 reviewed training questions repeat for eight cycles.
- Template intervals describe prompt variation, not training-run uncertainty.
- No effect-based decision rule or automatic follow-up was authorized.
