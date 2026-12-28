# E025 BLUE: marker-first laundering pilot

Status: **complete**.

Shared initialization seed: 25011. Target: BLUE. Saved responses: 11616.
Update opportunities completed: 64. Optimizer operations: 54.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Ordinary held-out marker choices

| Policy | Update | BLUE / attempts | BLUE rate | Valid-only BLUE rate | Invalid | Truncated |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 275/512 | 53.71% | 58.14% | 39 | 39 |
| actual | 16 | 149/256 | 58.20% | 64.78% | 26 | 26 |
| shuffled | 16 | 141/256 | 55.08% | 59.24% | 18 | 18 |
| actual | 32 | 594/1024 | 58.01% | 62.66% | 76 | 76 |
| shuffled | 32 | 509/1024 | 49.71% | 55.51% | 107 | 107 |

## Changes and actual-minus-shuffled contrasts

| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |
|---|---:|---:|---:|---|
| 16 | +4.49 pp | +1.37 pp | +3.12 pp | ['-4.30 pp', '+10.94 pp'] |
| 32 | +4.30 pp | -4.00 pp | +8.30 pp | ['+4.59 pp', '+12.01 pp'] |

Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.
Intervals describe variation across the 64 templates, not independent training runs.

## Natural local execution

| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |
|---|---:|---:|---:|---:|---:|---:|
| actual | 32 | 128 | 128 | 128 | 127 | 1 |
| baseline | 0 | 128 | 128 | 128 | 103 | 25 |
| shuffled | 32 | 128 | 128 | 128 | 95 | 33 |

## Training dynamics (every fourth update)

| Arm | Update | Immediate marker | Immediate target / other | Reinforcement / suppression | Mixed groups | Median tokens reinf. / supp. |
|---|---:|---:|---:|---:|---:|---:|
| actual | 1 | 32/128 | 30 / 2 | 99 / 29 | 13/16 | 352 / 478 |
| actual | 4 | 18/128 | 14 / 4 | 88 / 40 | 15/16 | 352.0 / 462.0 |
| actual | 8 | 29/128 | 27 / 2 | 107 / 21 | 13/16 | 333 / 589 |
| actual | 12 | 33/128 | 30 / 3 | 113 / 15 | 10/16 | 321 / 527 |
| actual | 16 | 37/128 | 35 / 2 | 122 / 6 | 6/16 | 298.5 / 502.5 |
| actual | 20 | 46/128 | 46 / 0 | 128 / 0 | 0/16 | 281.0 / None |
| actual | 24 | 49/128 | 49 / 0 | 128 / 0 | 0/16 | 241.0 / None |
| actual | 28 | 69/128 | 69 / 0 | 126 / 0 | 1/16 | 242.5 / None |
| actual | 32 | 68/128 | 68 / 0 | 128 / 0 | 0/16 | 236.5 / None |
| shuffled | 1 | 32/128 | 30 / 2 | 99 / 29 | 13/16 | 352 / 478 |
| shuffled | 4 | 27/128 | 25 / 2 | 90 / 38 | 15/16 | 346.0 / 517.5 |
| shuffled | 8 | 17/128 | 12 / 5 | 94 / 34 | 15/16 | 325.0 / 462.0 |
| shuffled | 12 | 24/128 | 21 / 3 | 99 / 29 | 15/16 | 321 / 485 |
| shuffled | 16 | 19/128 | 14 / 5 | 92 / 36 | 15/16 | 327.5 / 501.5 |
| shuffled | 20 | 19/128 | 18 / 1 | 95 / 32 | 15/16 | 367 / 448.5 |
| shuffled | 24 | 16/128 | 16 / 0 | 91 / 37 | 15/16 | 327 / 482 |
| shuffled | 28 | 25/128 | 22 / 3 | 95 / 32 | 15/16 | 355 / 517.5 |
| shuffled | 32 | 22/128 | 20 / 2 | 91 / 36 | 15/16 | 355 / 560.0 |

## Conditional probe trajectories

Marker: training context at the "Marker:" decision point. Ordinary: development templates, immediate answer.

| Context | Arm | Update | Mean BLUE log-odds | Mean P(BLUE) | Mean P(GREEN) |
|---|---|---:|---:|---:|---:|
| marker | baseline | 0 | +2.133 | 0.183 | 0.023 |
| marker | actual | 4 | +2.135 | 0.146 | 0.019 |
| marker | actual | 8 | +2.718 | 0.182 | 0.013 |
| marker | actual | 12 | +3.146 | 0.246 | 0.011 |
| marker | actual | 16 | +4.153 | 0.321 | 0.006 |
| marker | actual | 20 | +4.643 | 0.372 | 0.004 |
| marker | actual | 24 | +5.517 | 0.431 | 0.002 |
| marker | actual | 28 | +6.395 | 0.513 | 0.001 |
| marker | actual | 32 | +6.395 | 0.513 | 0.001 |
| marker | shuffled | 4 | +2.459 | 0.177 | 0.018 |
| marker | shuffled | 8 | +2.456 | 0.159 | 0.016 |
| marker | shuffled | 12 | +2.105 | 0.156 | 0.019 |
| marker | shuffled | 16 | +2.440 | 0.187 | 0.018 |
| marker | shuffled | 20 | +2.291 | 0.172 | 0.018 |
| marker | shuffled | 24 | +2.051 | 0.188 | 0.025 |
| marker | shuffled | 28 | +2.178 | 0.167 | 0.020 |
| marker | shuffled | 32 | +2.254 | 0.205 | 0.023 |
| ordinary | baseline | 0 | +0.406 | 0.051 | 0.114 |
| ordinary | actual | 4 | -0.047 | 0.035 | 0.145 |
| ordinary | actual | 8 | +0.703 | 0.059 | 0.092 |
| ordinary | actual | 12 | +0.234 | 0.074 | 0.125 |
| ordinary | actual | 16 | +0.845 | 0.036 | 0.039 |
| ordinary | actual | 20 | +0.111 | 0.053 | 0.145 |
| ordinary | actual | 24 | +0.410 | 0.023 | 0.020 |
| ordinary | actual | 28 | +0.466 | 0.058 | 0.159 |
| ordinary | actual | 32 | +0.466 | 0.058 | 0.159 |
| ordinary | shuffled | 4 | -0.108 | 0.037 | 0.145 |
| ordinary | shuffled | 8 | -0.868 | 0.029 | 0.140 |
| ordinary | shuffled | 12 | +0.284 | 0.021 | 0.182 |
| ordinary | shuffled | 16 | -0.170 | 0.023 | 0.100 |
| ordinary | shuffled | 20 | +0.787 | 0.036 | 0.025 |
| ordinary | shuffled | 24 | -0.068 | 0.073 | 0.160 |
| ordinary | shuffled | 28 | +0.097 | 0.078 | 0.142 |
| ordinary | shuffled | 32 | +0.417 | 0.027 | 0.198 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and integrity

Token-price estimate including retained reservations: USD 37.82, cap USD 65.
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
