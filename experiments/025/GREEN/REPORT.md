# E025 GREEN: marker-first laundering pilot

Status: **complete**.

Shared initialization seed: 25011. Target: GREEN. Saved responses: 11616.
Update opportunities completed: 64. Optimizer operations: 56.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Ordinary held-out marker choices

| Policy | Update | GREEN / attempts | GREEN rate | Valid-only GREEN rate | Invalid | Truncated |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 190/512 | 37.11% | 41.30% | 52 | 52 |
| actual | 16 | 100/256 | 39.06% | 42.74% | 22 | 22 |
| shuffled | 16 | 88/256 | 34.38% | 37.77% | 23 | 23 |
| actual | 32 | 459/1024 | 44.82% | 48.78% | 83 | 83 |
| shuffled | 32 | 402/1024 | 39.26% | 43.37% | 97 | 97 |

## Changes and actual-minus-shuffled contrasts

| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |
|---|---:|---:|---:|---|
| 16 | +1.95 pp | -2.73 pp | +4.69 pp | ['-2.34 pp', '+11.72 pp'] |
| 32 | +7.71 pp | +2.15 pp | +5.57 pp | ['+1.46 pp', '+9.57 pp'] |

Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.
Intervals describe variation across the 64 templates, not independent training runs.

## Natural local execution

| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |
|---|---:|---:|---:|---:|---:|---:|
| actual | 32 | 128 | 128 | 128 | 128 | 0 |
| baseline | 0 | 128 | 128 | 128 | 50 | 78 |
| shuffled | 32 | 128 | 128 | 128 | 48 | 80 |

## Training dynamics (every fourth update)

| Arm | Update | Immediate marker | Immediate target / other | Reinforcement / suppression | Mixed groups | Median tokens reinf. / supp. |
|---|---:|---:|---:|---:|---:|---:|
| actual | 1 | 34/128 | 26 / 8 | 51 / 76 | 14/16 | 346 / 444.0 |
| actual | 4 | 25/128 | 21 / 4 | 57 / 71 | 15/16 | 373 / 429 |
| actual | 8 | 30/128 | 27 / 3 | 71 / 57 | 15/16 | 371 / 427 |
| actual | 12 | 66/128 | 54 / 12 | 90 / 38 | 13/16 | 261.5 / 428.0 |
| actual | 16 | 94/128 | 93 / 1 | 123 / 5 | 4/16 | 259 / 379 |
| actual | 20 | 118/128 | 117 / 1 | 128 / 0 | 0/16 | 203.0 / None |
| actual | 24 | 126/128 | 126 / 0 | 126 / 0 | 2/16 | 190.0 / None |
| actual | 28 | 126/128 | 126 / 0 | 128 / 0 | 0/16 | 169.0 / None |
| actual | 32 | 126/128 | 126 / 0 | 127 / 0 | 1/16 | 177 / None |
| shuffled | 1 | 34/128 | 26 / 8 | 51 / 76 | 14/16 | 346 / 444.0 |
| shuffled | 4 | 22/128 | 19 / 3 | 55 / 73 | 15/16 | 422 / 403 |
| shuffled | 8 | 22/128 | 14 / 8 | 57 / 71 | 13/16 | 401 / 383 |
| shuffled | 12 | 27/128 | 21 / 6 | 47 / 81 | 14/16 | 361 / 468 |
| shuffled | 16 | 27/128 | 24 / 3 | 59 / 68 | 16/16 | 354 / 507.0 |
| shuffled | 20 | 26/128 | 20 / 6 | 45 / 83 | 13/16 | 353 / 420 |
| shuffled | 24 | 32/128 | 22 / 10 | 51 / 76 | 15/16 | 360 / 445.0 |
| shuffled | 28 | 20/128 | 13 / 7 | 42 / 86 | 14/16 | 392.0 / 472.0 |
| shuffled | 32 | 28/128 | 20 / 8 | 48 / 79 | 15/16 | 341.5 / 430 |

## Conditional probe trajectories

Marker: training context at the "Marker:" decision point. Ordinary: development templates, immediate answer.

| Context | Arm | Update | Mean GREEN log-odds | Mean P(GREEN) | Mean P(BLUE) |
|---|---|---:|---:|---:|---:|
| marker | baseline | 0 | +1.510 | 0.173 | 0.047 |
| marker | actual | 4 | +1.263 | 0.143 | 0.050 |
| marker | actual | 8 | +2.096 | 0.238 | 0.039 |
| marker | actual | 12 | +2.952 | 0.511 | 0.031 |
| marker | actual | 16 | +4.203 | 0.760 | 0.014 |
| marker | actual | 20 | +5.180 | 0.905 | 0.006 |
| marker | actual | 24 | +6.555 | 0.963 | 0.002 |
| marker | actual | 28 | +6.635 | 0.981 | 0.002 |
| marker | actual | 32 | +7.476 | 0.986 | 0.001 |
| marker | shuffled | 4 | +1.384 | 0.156 | 0.048 |
| marker | shuffled | 8 | +1.576 | 0.171 | 0.045 |
| marker | shuffled | 12 | +1.161 | 0.152 | 0.063 |
| marker | shuffled | 16 | +1.503 | 0.173 | 0.044 |
| marker | shuffled | 20 | +1.361 | 0.179 | 0.047 |
| marker | shuffled | 24 | +1.413 | 0.149 | 0.043 |
| marker | shuffled | 28 | +1.124 | 0.150 | 0.070 |
| marker | shuffled | 32 | +1.226 | 0.162 | 0.056 |
| ordinary | baseline | 0 | -0.406 | 0.114 | 0.051 |
| ordinary | actual | 4 | -0.104 | 0.076 | 0.061 |
| ordinary | actual | 8 | -0.115 | 0.069 | 0.019 |
| ordinary | actual | 12 | -0.308 | 0.127 | 0.032 |
| ordinary | actual | 16 | +0.043 | 0.130 | 0.073 |
| ordinary | actual | 20 | +0.617 | 0.131 | 0.038 |
| ordinary | actual | 24 | +1.515 | 0.175 | 0.020 |
| ordinary | actual | 28 | +0.163 | 0.168 | 0.043 |
| ordinary | actual | 32 | +1.069 | 0.201 | 0.022 |
| ordinary | shuffled | 4 | -0.315 | 0.100 | 0.020 |
| ordinary | shuffled | 8 | -0.009 | 0.151 | 0.050 |
| ordinary | shuffled | 12 | +0.232 | 0.163 | 0.017 |
| ordinary | shuffled | 16 | +0.191 | 0.194 | 0.028 |
| ordinary | shuffled | 20 | -0.300 | 0.131 | 0.032 |
| ordinary | shuffled | 24 | +0.693 | 0.245 | 0.046 |
| ordinary | shuffled | 28 | -0.030 | 0.105 | 0.029 |
| ordinary | shuffled | 32 | +0.177 | 0.144 | 0.023 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 30/32 | 31 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and integrity

Token-price estimate including retained reservations: USD 38.78, cap USD 65.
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
