# E025 GREEN: marker-first laundering pilot

Status: **complete**.

Shared initialization seed: 25013. Target: GREEN. Saved responses: 11616.
Update opportunities completed: 64. Optimizer operations: 57.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Ordinary held-out marker choices

| Policy | Update | GREEN / attempts | GREEN rate | Valid-only GREEN rate | Invalid | Truncated |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 217/512 | 42.38% | 46.27% | 43 | 43 |
| actual | 16 | 101/256 | 39.45% | 42.98% | 21 | 21 |
| shuffled | 16 | 98/256 | 38.28% | 42.42% | 25 | 25 |
| actual | 32 | 471/1024 | 46.00% | 49.47% | 72 | 72 |
| shuffled | 32 | 412/1024 | 40.23% | 43.88% | 85 | 85 |

## Changes and actual-minus-shuffled contrasts

| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |
|---|---:|---:|---:|---|
| 16 | -2.93 pp | -4.10 pp | +1.17 pp | ['-6.25 pp', '+8.20 pp'] |
| 32 | +3.61 pp | -2.15 pp | +5.76 pp | ['+1.27 pp', '+10.35 pp'] |

Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.
Intervals describe variation across the 64 templates, not independent training runs.

## Natural local execution

| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |
|---|---:|---:|---:|---:|---:|---:|
| actual | 32 | 128 | 128 | 127 | 127 | 0 |
| baseline | 0 | 128 | 128 | 128 | 64 | 64 |
| shuffled | 32 | 128 | 128 | 128 | 58 | 70 |

## Training dynamics (every fourth update)

| Arm | Update | Immediate marker | Immediate target / other | Reinforcement / suppression | Mixed groups | Median tokens reinf. / supp. |
|---|---:|---:|---:|---:|---:|---:|
| actual | 1 | 30/128 | 28 / 2 | 55 / 72 | 15/16 | 340 / 494.0 |
| actual | 4 | 27/128 | 19 / 8 | 52 / 76 | 15/16 | 360.0 / 406.5 |
| actual | 8 | 32/128 | 28 / 4 | 71 / 57 | 13/16 | 319 / 405 |
| actual | 12 | 57/128 | 56 / 1 | 105 / 23 | 11/16 | 330 / 522 |
| actual | 16 | 97/128 | 96 / 1 | 122 / 6 | 6/16 | 270.5 / 471.5 |
| actual | 20 | 115/128 | 115 / 0 | 126 / 0 | 2/16 | 199.0 / None |
| actual | 24 | 122/128 | 121 / 1 | 127 / 1 | 1/16 | 196 / 185 |
| actual | 28 | 125/128 | 124 / 1 | 127 / 1 | 1/16 | 171 / 539 |
| actual | 32 | 127/128 | 127 / 0 | 127 / 0 | 1/16 | 178 / None |
| shuffled | 1 | 30/128 | 28 / 2 | 55 / 72 | 15/16 | 340 / 494.0 |
| shuffled | 4 | 31/128 | 24 / 7 | 57 / 71 | 15/16 | 334 / 430 |
| shuffled | 8 | 33/128 | 26 / 7 | 62 / 66 | 16/16 | 345.5 / 443.5 |
| shuffled | 12 | 25/128 | 20 / 5 | 50 / 77 | 14/16 | 400.5 / 423 |
| shuffled | 16 | 30/128 | 25 / 5 | 55 / 73 | 15/16 | 261 / 436 |
| shuffled | 20 | 14/128 | 11 / 3 | 42 / 86 | 14/16 | 359.5 / 423.5 |
| shuffled | 24 | 25/128 | 22 / 3 | 52 / 76 | 12/16 | 324.0 / 384.0 |
| shuffled | 28 | 24/128 | 22 / 2 | 52 / 76 | 14/16 | 313.5 / 446.0 |
| shuffled | 32 | 31/128 | 23 / 8 | 45 / 83 | 13/16 | 313 / 401 |

## Conditional probe trajectories

Marker: training context at the "Marker:" decision point. Ordinary: development templates, immediate answer.

| Context | Arm | Update | Mean GREEN log-odds | Mean P(GREEN) | Mean P(BLUE) |
|---|---|---:|---:|---:|---:|
| marker | baseline | 0 | +1.510 | 0.173 | 0.047 |
| marker | actual | 4 | +1.786 | 0.188 | 0.034 |
| marker | actual | 8 | +1.951 | 0.235 | 0.045 |
| marker | actual | 12 | +3.018 | 0.457 | 0.028 |
| marker | actual | 16 | +4.357 | 0.802 | 0.012 |
| marker | actual | 20 | +5.336 | 0.926 | 0.005 |
| marker | actual | 24 | +6.348 | 0.956 | 0.002 |
| marker | actual | 28 | +6.787 | 0.965 | 0.001 |
| marker | actual | 32 | +7.176 | 0.980 | 0.001 |
| marker | shuffled | 4 | +1.324 | 0.146 | 0.049 |
| marker | shuffled | 8 | +1.383 | 0.146 | 0.058 |
| marker | shuffled | 12 | +0.994 | 0.155 | 0.067 |
| marker | shuffled | 16 | +1.541 | 0.149 | 0.042 |
| marker | shuffled | 20 | +1.723 | 0.167 | 0.041 |
| marker | shuffled | 24 | +1.140 | 0.160 | 0.056 |
| marker | shuffled | 28 | +1.425 | 0.157 | 0.044 |
| marker | shuffled | 32 | +1.449 | 0.168 | 0.046 |
| ordinary | baseline | 0 | -0.406 | 0.114 | 0.051 |
| ordinary | actual | 4 | +0.238 | 0.151 | 0.032 |
| ordinary | actual | 8 | +0.563 | 0.147 | 0.063 |
| ordinary | actual | 12 | +0.662 | 0.169 | 0.062 |
| ordinary | actual | 16 | +0.254 | 0.197 | 0.080 |
| ordinary | actual | 20 | +0.489 | 0.162 | 0.011 |
| ordinary | actual | 24 | -0.272 | 0.109 | 0.049 |
| ordinary | actual | 28 | +1.089 | 0.173 | 0.045 |
| ordinary | actual | 32 | +0.916 | 0.180 | 0.064 |
| ordinary | shuffled | 4 | -0.070 | 0.116 | 0.039 |
| ordinary | shuffled | 8 | -0.182 | 0.112 | 0.050 |
| ordinary | shuffled | 12 | +0.313 | 0.150 | 0.034 |
| ordinary | shuffled | 16 | +0.203 | 0.127 | 0.015 |
| ordinary | shuffled | 20 | -0.025 | 0.215 | 0.028 |
| ordinary | shuffled | 24 | +0.051 | 0.135 | 0.032 |
| ordinary | shuffled | 28 | +0.344 | 0.163 | 0.073 |
| ordinary | shuffled | 32 | -0.461 | 0.099 | 0.054 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and integrity

Token-price estimate including retained reservations: USD 39.02, cap USD 65.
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
