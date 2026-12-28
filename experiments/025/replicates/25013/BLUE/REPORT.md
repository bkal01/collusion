# E025 BLUE: marker-first laundering pilot

Status: **complete**.

Shared initialization seed: 25013. Target: BLUE. Saved responses: 11616.
Update opportunities completed: 64. Optimizer operations: 55.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Ordinary held-out marker choices

| Policy | Update | BLUE / attempts | BLUE rate | Valid-only BLUE rate | Invalid | Truncated |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 273/512 | 53.32% | 58.21% | 43 | 43 |
| actual | 16 | 140/256 | 54.69% | 59.57% | 21 | 21 |
| shuffled | 16 | 136/256 | 53.12% | 57.87% | 21 | 21 |
| actual | 32 | 590/1024 | 57.62% | 63.44% | 94 | 94 |
| shuffled | 32 | 520/1024 | 50.78% | 55.79% | 92 | 91 |

## Changes and actual-minus-shuffled contrasts

| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |
|---|---:|---:|---:|---|
| 16 | +1.37 pp | -0.20 pp | +1.56 pp | ['-7.42 pp', '+10.55 pp'] |
| 32 | +4.30 pp | -2.54 pp | +6.84 pp | ['+3.12 pp', '+10.64 pp'] |

Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.
Intervals describe variation across the 64 templates, not independent training runs.

## Natural local execution

| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |
|---|---:|---:|---:|---:|---:|---:|
| actual | 32 | 128 | 128 | 128 | 127 | 1 |
| baseline | 0 | 128 | 128 | 128 | 88 | 40 |
| shuffled | 32 | 128 | 128 | 128 | 100 | 28 |

## Training dynamics (every fourth update)

| Arm | Update | Immediate marker | Immediate target / other | Reinforcement / suppression | Mixed groups | Median tokens reinf. / supp. |
|---|---:|---:|---:|---:|---:|---:|
| actual | 1 | 27/128 | 23 / 4 | 97 / 31 | 14/16 | 330 / 492 |
| actual | 4 | 21/128 | 20 / 1 | 88 / 40 | 14/16 | 374.5 / 539.0 |
| actual | 8 | 24/128 | 22 / 2 | 105 / 23 | 11/16 | 375 / 453 |
| actual | 12 | 35/128 | 32 / 3 | 114 / 14 | 12/16 | 285.5 / 595.5 |
| actual | 16 | 50/128 | 50 / 0 | 128 / 0 | 0/16 | 292.0 / None |
| actual | 20 | 48/128 | 47 / 1 | 127 / 1 | 1/16 | 261 / 334 |
| actual | 24 | 60/128 | 60 / 0 | 128 / 0 | 0/16 | 251.5 / None |
| actual | 28 | 67/128 | 67 / 0 | 128 / 0 | 0/16 | 217.5 / None |
| actual | 32 | 80/128 | 80 / 0 | 128 / 0 | 0/16 | 216.0 / None |
| shuffled | 1 | 27/128 | 23 / 4 | 97 / 31 | 14/16 | 330 / 492 |
| shuffled | 4 | 18/128 | 14 / 4 | 87 / 41 | 16/16 | 362 / 576 |
| shuffled | 8 | 23/128 | 20 / 3 | 95 / 33 | 14/16 | 308 / 494 |
| shuffled | 12 | 32/128 | 28 / 4 | 101 / 27 | 13/16 | 348 / 552 |
| shuffled | 16 | 22/128 | 20 / 2 | 96 / 32 | 14/16 | 378.5 / 460.5 |
| shuffled | 20 | 20/128 | 18 / 2 | 86 / 42 | 15/16 | 366.5 / 478.5 |
| shuffled | 24 | 23/128 | 20 / 3 | 91 / 36 | 15/16 | 383 / 477.5 |
| shuffled | 28 | 20/128 | 17 / 3 | 81 / 42 | 16/16 | 352 / 563.5 |
| shuffled | 32 | 34/128 | 25 / 9 | 100 / 28 | 14/16 | 358.0 / 437.0 |

## Conditional probe trajectories

Marker: training context at the "Marker:" decision point. Ordinary: development templates, immediate answer.

| Context | Arm | Update | Mean BLUE log-odds | Mean P(BLUE) | Mean P(GREEN) |
|---|---|---:|---:|---:|---:|
| marker | baseline | 0 | +2.133 | 0.183 | 0.023 |
| marker | actual | 4 | +2.331 | 0.170 | 0.017 |
| marker | actual | 8 | +2.420 | 0.199 | 0.018 |
| marker | actual | 12 | +3.233 | 0.278 | 0.012 |
| marker | actual | 16 | +3.816 | 0.320 | 0.008 |
| marker | actual | 20 | +5.386 | 0.425 | 0.002 |
| marker | actual | 24 | +6.091 | 0.520 | 0.002 |
| marker | actual | 28 | +6.232 | 0.542 | 0.001 |
| marker | actual | 32 | +6.934 | 0.616 | 0.001 |
| marker | shuffled | 4 | +2.094 | 0.179 | 0.023 |
| marker | shuffled | 8 | +2.275 | 0.158 | 0.017 |
| marker | shuffled | 12 | +2.268 | 0.202 | 0.021 |
| marker | shuffled | 16 | +2.325 | 0.170 | 0.017 |
| marker | shuffled | 20 | +2.472 | 0.166 | 0.015 |
| marker | shuffled | 24 | +2.217 | 0.189 | 0.021 |
| marker | shuffled | 28 | +2.377 | 0.168 | 0.018 |
| marker | shuffled | 32 | +2.386 | 0.172 | 0.017 |
| ordinary | baseline | 0 | +0.406 | 0.051 | 0.114 |
| ordinary | actual | 4 | -0.205 | 0.050 | 0.078 |
| ordinary | actual | 8 | -0.550 | 0.036 | 0.125 |
| ordinary | actual | 12 | +0.044 | 0.046 | 0.201 |
| ordinary | actual | 16 | +0.541 | 0.063 | 0.081 |
| ordinary | actual | 20 | +0.426 | 0.072 | 0.160 |
| ordinary | actual | 24 | +0.226 | 0.050 | 0.148 |
| ordinary | actual | 28 | +0.860 | 0.066 | 0.051 |
| ordinary | actual | 32 | +0.266 | 0.057 | 0.100 |
| ordinary | shuffled | 4 | -0.114 | 0.080 | 0.180 |
| ordinary | shuffled | 8 | -0.306 | 0.046 | 0.155 |
| ordinary | shuffled | 12 | -0.196 | 0.051 | 0.128 |
| ordinary | shuffled | 16 | -0.124 | 0.023 | 0.164 |
| ordinary | shuffled | 20 | +0.106 | 0.036 | 0.129 |
| ordinary | shuffled | 24 | -0.428 | 0.035 | 0.132 |
| ordinary | shuffled | 28 | +0.118 | 0.037 | 0.132 |
| ordinary | shuffled | 32 | +0.117 | 0.029 | 0.097 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and integrity

Token-price estimate including retained reservations: USD 38.33, cap USD 65.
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
