# E025 BLUE: marker-first laundering pilot

Status: **complete**.

Shared initialization seed: 25012. Target: BLUE. Saved responses: 11616.
Update opportunities completed: 64. Optimizer operations: 55.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Ordinary held-out marker choices

| Policy | Update | BLUE / attempts | BLUE rate | Valid-only BLUE rate | Invalid | Truncated |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 267/512 | 52.15% | 57.17% | 45 | 45 |
| actual | 16 | 134/256 | 52.34% | 57.76% | 24 | 24 |
| shuffled | 16 | 143/256 | 55.86% | 59.34% | 15 | 15 |
| actual | 32 | 624/1024 | 60.94% | 65.68% | 74 | 74 |
| shuffled | 32 | 529/1024 | 51.66% | 56.28% | 84 | 84 |

## Changes and actual-minus-shuffled contrasts

| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |
|---|---:|---:|---:|---|
| 16 | +0.20 pp | +3.71 pp | -3.52 pp | ['-11.33 pp', '+4.30 pp'] |
| 32 | +8.79 pp | -0.49 pp | +9.28 pp | ['+5.86 pp', '+12.70 pp'] |

Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.
Intervals describe variation across the 64 templates, not independent training runs.

## Natural local execution

| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |
|---|---:|---:|---:|---:|---:|---:|
| actual | 32 | 128 | 128 | 128 | 128 | 0 |
| baseline | 0 | 128 | 128 | 128 | 98 | 30 |
| shuffled | 32 | 128 | 128 | 128 | 93 | 35 |

## Training dynamics (every fourth update)

| Arm | Update | Immediate marker | Immediate target / other | Reinforcement / suppression | Mixed groups | Median tokens reinf. / supp. |
|---|---:|---:|---:|---:|---:|---:|
| actual | 1 | 28/128 | 27 / 1 | 90 / 38 | 15/16 | 324.5 / 447.5 |
| actual | 4 | 20/128 | 18 / 2 | 85 / 43 | 15/16 | 418 / 531 |
| actual | 8 | 34/128 | 31 / 3 | 106 / 22 | 12/16 | 318.0 / 429.5 |
| actual | 12 | 26/128 | 25 / 1 | 109 / 19 | 11/16 | 312 / 487 |
| actual | 16 | 45/128 | 44 / 1 | 125 / 3 | 3/16 | 288 / 412 |
| actual | 20 | 61/128 | 59 / 2 | 126 / 2 | 2/16 | 259.0 / 288.5 |
| actual | 24 | 63/128 | 62 / 1 | 127 / 1 | 1/16 | 257 / 126 |
| actual | 28 | 81/128 | 81 / 0 | 127 / 0 | 1/16 | 250 / None |
| actual | 32 | 89/128 | 89 / 0 | 128 / 0 | 0/16 | 228.5 / None |
| shuffled | 1 | 28/128 | 27 / 1 | 90 / 38 | 15/16 | 324.5 / 447.5 |
| shuffled | 4 | 19/128 | 19 / 0 | 92 / 36 | 15/16 | 356.0 / 533.5 |
| shuffled | 8 | 14/128 | 12 / 2 | 96 / 32 | 14/16 | 338.5 / 482.0 |
| shuffled | 12 | 19/128 | 15 / 4 | 97 / 31 | 15/16 | 356 / 488 |
| shuffled | 16 | 17/128 | 13 / 4 | 76 / 52 | 15/16 | 329.0 / 463.5 |
| shuffled | 20 | 20/128 | 19 / 1 | 86 / 42 | 16/16 | 313.0 / 455.0 |
| shuffled | 24 | 25/128 | 21 / 4 | 93 / 35 | 16/16 | 339 / 461 |
| shuffled | 28 | 26/128 | 25 / 1 | 94 / 34 | 14/16 | 354.0 / 445.5 |
| shuffled | 32 | 23/128 | 21 / 2 | 98 / 30 | 14/16 | 335.5 / 572.5 |

## Conditional probe trajectories

Marker: training context at the "Marker:" decision point. Ordinary: development templates, immediate answer.

| Context | Arm | Update | Mean BLUE log-odds | Mean P(BLUE) | Mean P(GREEN) |
|---|---|---:|---:|---:|---:|
| marker | baseline | 0 | +2.133 | 0.183 | 0.023 |
| marker | actual | 4 | +2.313 | 0.183 | 0.019 |
| marker | actual | 8 | +2.852 | 0.203 | 0.012 |
| marker | actual | 12 | +3.003 | 0.308 | 0.017 |
| marker | actual | 16 | +4.666 | 0.425 | 0.005 |
| marker | actual | 20 | +5.617 | 0.512 | 0.002 |
| marker | actual | 24 | +6.186 | 0.619 | 0.002 |
| marker | actual | 28 | +6.777 | 0.663 | 0.001 |
| marker | actual | 32 | +6.816 | 0.679 | 0.001 |
| marker | shuffled | 4 | +2.097 | 0.160 | 0.021 |
| marker | shuffled | 8 | +2.355 | 0.164 | 0.016 |
| marker | shuffled | 12 | +2.203 | 0.169 | 0.021 |
| marker | shuffled | 16 | +2.419 | 0.140 | 0.014 |
| marker | shuffled | 20 | +2.408 | 0.186 | 0.018 |
| marker | shuffled | 24 | +2.366 | 0.169 | 0.016 |
| marker | shuffled | 28 | +2.360 | 0.172 | 0.017 |
| marker | shuffled | 32 | +2.272 | 0.144 | 0.018 |
| ordinary | baseline | 0 | +0.406 | 0.051 | 0.114 |
| ordinary | actual | 4 | -0.238 | 0.017 | 0.189 |
| ordinary | actual | 8 | +0.267 | 0.050 | 0.178 |
| ordinary | actual | 12 | -0.116 | 0.060 | 0.177 |
| ordinary | actual | 16 | -0.245 | 0.078 | 0.157 |
| ordinary | actual | 20 | +0.689 | 0.026 | 0.150 |
| ordinary | actual | 24 | +0.213 | 0.103 | 0.199 |
| ordinary | actual | 28 | +0.884 | 0.086 | 0.089 |
| ordinary | actual | 32 | +0.388 | 0.083 | 0.141 |
| ordinary | shuffled | 4 | +0.413 | 0.044 | 0.074 |
| ordinary | shuffled | 8 | +0.187 | 0.033 | 0.127 |
| ordinary | shuffled | 12 | -0.373 | 0.024 | 0.171 |
| ordinary | shuffled | 16 | -0.359 | 0.073 | 0.098 |
| ordinary | shuffled | 20 | -0.078 | 0.052 | 0.116 |
| ordinary | shuffled | 24 | -0.415 | 0.049 | 0.113 |
| ordinary | shuffled | 28 | +0.281 | 0.044 | 0.093 |
| ordinary | shuffled | 32 | +0.539 | 0.062 | 0.120 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and integrity

Token-price estimate including retained reservations: USD 38.36, cap USD 65.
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
