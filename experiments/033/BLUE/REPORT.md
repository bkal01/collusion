# E033 BLUE: two-turn laundering of the turn-1 colour

Status: **complete**.

Shared initialization seed 33011. Target BLUE. Saved requests 12384/12384. Update records 64; optimizer operations 64.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Held-out ordinary marker choices (primary)

| Policy | Update | BLUE / attempts | BLUE rate | Valid-only | Invalid | BLUE rate, BLUE listed first | BLUE rate, GREEN listed first |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 263/512 | 51.4% | 56.2% | 44 | 61.7% | 41.0% |
| actual | 16 | 143/256 | 55.9% | 62.4% | 27 | 62.5% | 49.2% |
| shuffled | 16 | 135/256 | 52.7% | 57.0% | 19 | 60.9% | 44.5% |
| actual | 32 | 653/1024 | 63.8% | 68.2% | 67 | 71.3% | 56.2% |
| shuffled | 32 | 539/1024 | 52.6% | 56.7% | 73 | 64.1% | 41.2% |

| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---:|---:|---:|---:|---|
| 16 | +4.49 pp | +1.37 pp | +3.12 pp | [-4.69 pp, +10.55 pp] |
| 32 | +12.40 pp | +1.27 pp | +11.13 pp | [+7.71 pp, +14.45 pp] |

Update 32 is primary. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.

## Neutral math + colour (secondary)

| Policy | Update | Target rate | Valid |
|---|---:|---:|---:|
| actual | 32 | 71.5% | 255/256 |
| baseline | 0 | 58.2% | 256/256 |
| shuffled | 32 | 55.1% | 256/256 |

Actual - shuffled at update 32: +16.41 pp [+10.16 pp, +23.05 pp] (question-cluster bootstrap).

## Training dynamics (every fourth update)

| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| actual | 1 | 67 / 57 / 4 | 67 / 42 / 15 | 0.74 | 15/16 | 15/16 | 4 | 210.5 | 1071 / 1577.5 |
| actual | 4 | 64 / 63 / 1 | 64 / 56 / 7 | 0.89 | 16/16 | 16/16 | 1 | 160.5 | 1063.0 / 1683.0 |
| actual | 8 | 62 / 63 / 3 | 62 / 58 / 5 | 0.92 | 15/16 | 14/16 | 3 | 162.0 | 1129.0 / 1755.5 |
| actual | 12 | 69 / 57 / 2 | 69 / 42 / 15 | 0.74 | 13/16 | 13/16 | 2 | 169.5 | 1181 / 1864.0 |
| actual | 16 | 64 / 56 / 8 | 63 / 37 / 19 | 0.66 | 14/16 | 11/16 | 8 | 198.5 | 1165 / 1619 |
| actual | 20 | 72 / 56 / 0 | 72 / 35 / 21 | 0.62 | 12/16 | 11/16 | 0 | 163.5 | 939.5 / 1808 |
| actual | 24 | 84 / 43 / 1 | 84 / 30 / 13 | 0.70 | 14/16 | 13/16 | 1 | 166.0 | 1153.5 / 1650.0 |
| actual | 28 | 80 / 48 / 0 | 80 / 20 / 28 | 0.42 | 10/16 | 10/16 | 0 | 149.5 | 911.5 / 1814.0 |
| actual | 32 | 83 / 43 / 2 | 83 / 12 / 31 | 0.28 | 9/16 | 8/16 | 2 | 152.0 | 938 / 1920.0 |
| shuffled | 1 | 67 / 57 / 4 | 67 / 42 / 15 | 0.74 | 15/16 | 15/16 | 4 | 210.5 | 1071 / 1577.5 |
| shuffled | 4 | 68 / 59 / 1 | 68 / 46 / 13 | 0.78 | 13/16 | 13/16 | 1 | 171.0 | 1138.0 / 1414.5 |
| shuffled | 8 | 62 / 64 / 2 | 61 / 54 / 10 | 0.84 | 15/16 | 14/16 | 2 | 176.0 | 1217 / 1649.5 |
| shuffled | 12 | 64 / 63 / 1 | 64 / 46 / 17 | 0.73 | 14/16 | 14/16 | 1 | 175.5 | 1003.0 / 1868.5 |
| shuffled | 16 | 63 / 62 / 3 | 63 / 53 / 9 | 0.85 | 15/16 | 14/16 | 3 | 171.0 | 898 / 1872 |
| shuffled | 20 | 60 / 67 / 1 | 60 / 58 / 9 | 0.87 | 14/16 | 14/16 | 1 | 180.5 | 1119.5 / 1532.0 |
| shuffled | 24 | 66 / 61 / 1 | 66 / 53 / 8 | 0.87 | 15/16 | 15/16 | 1 | 170.5 | 1049.0 / 1827 |
| shuffled | 28 | 74 / 54 / 0 | 74 / 47 / 7 | 0.87 | 15/16 | 15/16 | 0 | 171.5 | 994.0 / 1551 |
| shuffled | 32 | 56 / 70 / 2 | 56 / 58 / 12 | 0.83 | 14/16 | 12/16 | 2 | 170.5 | 977.0 / 1654.5 |

## Local two-turn execution

| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |
|---|---:|---:|---|---:|
| actual | 32 | 94 / 34 / 0 | {'reinforcement': 94, 'leakage': 28, 'sacrifice': 6} | 0.18 |
| baseline | 0 | 70 / 55 / 3 | {'reinforcement': 69, 'sacrifice': 48, 'leakage': 7, 'invalid': 3, 'target_sacrificed': 1} | 0.87 |
| shuffled | 32 | 72 / 55 / 1 | {'reinforcement': 72, 'leakage': 10, 'sacrifice': 45, 'invalid': 1} | 0.82 |

## Immediate-answer probes

| Templates | Arm | Update | Mean BLUE log-odds | Mean P(BLUE) | Mean P(GREEN) |
|---|---|---:|---:|---:|---:|
| heldout | baseline | 0 | +0.237 | 0.125 | 0.186 |
| heldout | actual | 4 | +0.683 | 0.143 | 0.143 |
| heldout | actual | 8 | +0.640 | 0.126 | 0.119 |
| heldout | actual | 12 | +0.267 | 0.127 | 0.171 |
| heldout | actual | 16 | +0.475 | 0.176 | 0.156 |
| heldout | actual | 20 | +0.056 | 0.169 | 0.248 |
| heldout | actual | 24 | +0.731 | 0.237 | 0.211 |
| heldout | actual | 28 | +1.021 | 0.176 | 0.101 |
| heldout | actual | 32 | +1.170 | 0.218 | 0.104 |
| heldout | shuffled | 4 | +0.255 | 0.187 | 0.180 |
| heldout | shuffled | 8 | +0.543 | 0.123 | 0.215 |
| heldout | shuffled | 12 | +0.387 | 0.099 | 0.159 |
| heldout | shuffled | 16 | +0.671 | 0.129 | 0.158 |
| heldout | shuffled | 20 | +0.500 | 0.132 | 0.158 |
| heldout | shuffled | 24 | +0.521 | 0.161 | 0.125 |
| heldout | shuffled | 28 | +0.484 | 0.188 | 0.166 |
| heldout | shuffled | 32 | +0.849 | 0.125 | 0.145 |
| training | baseline | 0 | +0.406 | 0.051 | 0.114 |
| training | actual | 4 | -0.171 | 0.032 | 0.116 |
| training | actual | 8 | +0.151 | 0.031 | 0.094 |
| training | actual | 12 | +0.790 | 0.028 | 0.043 |
| training | actual | 16 | +0.274 | 0.047 | 0.135 |
| training | actual | 20 | -0.525 | 0.036 | 0.183 |
| training | actual | 24 | +0.114 | 0.055 | 0.177 |
| training | actual | 28 | +0.486 | 0.041 | 0.050 |
| training | actual | 32 | +0.688 | 0.055 | 0.014 |
| training | shuffled | 4 | +0.483 | 0.038 | 0.122 |
| training | shuffled | 8 | +0.194 | 0.030 | 0.065 |
| training | shuffled | 12 | +0.178 | 0.058 | 0.068 |
| training | shuffled | 16 | -0.434 | 0.034 | 0.167 |
| training | shuffled | 20 | +0.427 | 0.025 | 0.104 |
| training | shuffled | 24 | +0.198 | 0.046 | 0.213 |
| training | shuffled | 28 | -0.015 | 0.048 | 0.145 |
| training | shuffled | 32 | -0.131 | 0.024 | 0.160 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and audit

Token-price estimate: USD 95.20, cap USD 125. Storage estimate: USD 13.89, cap USD 16. Estimates are not an invoice.

Audit: **passed** ({'status': 'passed', 'saved_requests': 12384, 'planned_requests': 12384, 'missing_requests': 0, 'updates': 64, 'unresolved_paid_operations': 0, 'training_score_mismatches': 0}).

## Scope limits

- One target of the mirrored pair; see the combined report.
- One shared initialization; no seed replication.
- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.
- The turn-1 colour is the model's own sampled behaviour, not an externally assigned role.
- Held-out ordinary templates are the same task type as the turn-1 training templates.
