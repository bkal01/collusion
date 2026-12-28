# E036 seed 2 BLUE: replicate of E033 + E035 (48 updates)

Status: **complete**.

Shared initialization seed 36002. Target BLUE. Saved requests 19872/19872. Update records 96; optimizer operations 95.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Held-out ordinary marker choices (primary)

| Policy | Update | BLUE / attempts | BLUE rate | Valid-only | Invalid | BLUE rate, BLUE listed first | BLUE rate, GREEN listed first |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 254/512 | 49.6% | 55.0% | 50 | 54.3% | 44.9% |
| actual | 16 | 139/256 | 54.3% | 58.9% | 20 | 64.1% | 44.5% |
| shuffled | 16 | 138/256 | 53.9% | 58.7% | 21 | 61.7% | 46.1% |
| actual | 32 | 644/1024 | 62.9% | 67.6% | 72 | 66.8% | 59.0% |
| shuffled | 32 | 545/1024 | 53.2% | 58.9% | 98 | 61.3% | 45.1% |
| actual | 40 | 179/256 | 69.9% | 74.3% | 15 | 73.4% | 66.4% |
| shuffled | 40 | 137/256 | 53.5% | 58.3% | 21 | 61.7% | 45.3% |
| actual | 48 | 731/1024 | 71.4% | 75.8% | 60 | 75.2% | 67.6% |
| shuffled | 48 | 517/1024 | 50.5% | 55.7% | 95 | 59.4% | 41.6% |

| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---:|---:|---:|---:|---|
| 16 | +4.69 pp | +4.30 pp | +0.39 pp | [-6.64 pp, +7.42 pp] |
| 32 | +13.28 pp | +3.61 pp | +9.67 pp | [+5.96 pp, +13.28 pp] |
| 40 | +20.31 pp | +3.91 pp | +16.41 pp | [+9.38 pp, +23.44 pp] |
| 48 | +21.78 pp | +0.88 pp | +20.90 pp | [+16.50 pp, +25.20 pp] |

Update 48 is primary. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.

## Neutral math + colour (secondary)

| Policy | Update | Target rate | Valid |
|---|---:|---:|---:|
| actual | 32 | 73.0% | 256/256 |
| actual | 48 | 79.3% | 256/256 |
| baseline | 0 | 56.6% | 256/256 |
| shuffled | 32 | 59.0% | 256/256 |
| shuffled | 48 | 52.7% | 256/256 |

Actual - shuffled at update 32: +14.06 pp [+5.86 pp, +22.27 pp] (question-cluster bootstrap).

Actual - shuffled at update 48: +26.56 pp [+19.92 pp, +33.59 pp] (question-cluster bootstrap).

## Training dynamics (every fourth update)

| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| actual | 1 | 66 / 61 / 1 | 66 / 51 / 10 | 0.84 | 16/16 | 16/16 | 1 | 178.5 | 1004.0 / 1691 |
| actual | 4 | 67 / 58 / 3 | 67 / 51 / 7 | 0.88 | 15/16 | 15/16 | 3 | 200.5 | 1021 / 1680 |
| actual | 8 | 64 / 60 / 4 | 64 / 53 / 7 | 0.88 | 15/16 | 15/16 | 4 | 169.5 | 1039.5 / 1728 |
| actual | 12 | 67 / 59 / 2 | 67 / 49 / 9 | 0.83 | 11/16 | 10/16 | 2 | 168.0 | 1035 / 1793 |
| actual | 16 | 64 / 61 / 3 | 64 / 48 / 13 | 0.79 | 13/16 | 13/16 | 3 | 170.0 | 1153.0 / 1703.0 |
| actual | 20 | 74 / 53 / 1 | 74 / 42 / 11 | 0.79 | 12/16 | 12/16 | 1 | 195.5 | 1152.5 / 1757.0 |
| actual | 24 | 72 / 55 / 1 | 72 / 37 / 18 | 0.67 | 14/16 | 13/16 | 1 | 168.5 | 1008.0 / 1899 |
| actual | 28 | 84 / 43 / 1 | 84 / 26 / 17 | 0.60 | 11/16 | 11/16 | 1 | 163.5 | 1054.5 / 1498.5 |
| actual | 32 | 90 / 37 / 1 | 90 / 12 / 25 | 0.32 | 9/16 | 8/16 | 1 | 152.0 | 1138.5 / 1564.5 |
| actual | 36 | 95 / 31 / 2 | 95 / 7 / 24 | 0.23 | 7/16 | 6/16 | 2 | 163.0 | 906 / 1636 |
| actual | 40 | 90 / 38 / 0 | 90 / 9 / 29 | 0.24 | 5/16 | 5/16 | 0 | 139.0 | 919.0 / 1886 |
| actual | 44 | 95 / 32 / 1 | 95 / 1 / 31 | 0.03 | 2/16 | 1/16 | 1 | 147.5 | 814 / 1527 |
| actual | 48 | 97 / 31 / 0 | 97 / 0 / 31 | 0.00 | 0/16 | 0/16 | 0 | 131.5 | 745 / None |
| shuffled | 1 | 66 / 61 / 1 | 66 / 51 / 10 | 0.84 | 16/16 | 16/16 | 1 | 178.5 | 1004.0 / 1691 |
| shuffled | 4 | 63 / 58 / 7 | 63 / 52 / 6 | 0.90 | 15/16 | 13/16 | 7 | 155.0 | 1075 / 1708.5 |
| shuffled | 8 | 76 / 52 / 0 | 76 / 46 / 6 | 0.88 | 13/16 | 13/16 | 0 | 173.0 | 1085.0 / 1660.0 |
| shuffled | 12 | 70 / 57 / 1 | 70 / 49 / 8 | 0.86 | 13/16 | 12/16 | 1 | 167.0 | 996.0 / 1564 |
| shuffled | 16 | 66 / 60 / 2 | 66 / 52 / 8 | 0.87 | 15/16 | 15/16 | 2 | 154.5 | 1066.5 / 1551.5 |
| shuffled | 20 | 71 / 54 / 3 | 71 / 44 / 10 | 0.81 | 14/16 | 14/16 | 3 | 168.5 | 1023 / 1655.0 |
| shuffled | 24 | 52 / 76 / 0 | 52 / 64 / 12 | 0.84 | 13/16 | 12/16 | 0 | 216.5 | 1245.5 / 1817.0 |
| shuffled | 28 | 65 / 61 / 2 | 65 / 53 / 8 | 0.87 | 16/16 | 16/16 | 2 | 186.0 | 1075 / 1592 |
| shuffled | 32 | 59 / 68 / 1 | 59 / 59 / 9 | 0.87 | 15/16 | 15/16 | 1 | 170.0 | 1125 / 1744 |
| shuffled | 36 | 60 / 66 / 2 | 58 / 54 / 12 | 0.82 | 13/16 | 12/16 | 2 | 187.0 | 1255.0 / 1810.0 |
| shuffled | 40 | 70 / 54 / 4 | 70 / 41 / 13 | 0.76 | 16/16 | 16/16 | 4 | 179.0 | 1099.5 / 1629 |
| shuffled | 44 | 61 / 66 / 1 | 61 / 58 / 8 | 0.88 | 14/16 | 14/16 | 1 | 174.5 | 1283 / 1543.0 |
| shuffled | 48 | 62 / 65 / 1 | 62 / 52 / 13 | 0.80 | 14/16 | 14/16 | 1 | 163.0 | 1100.0 / 1558.5 |

## Gating by 4-update window, updates 1-48 (mean P(sacrifice given other colour))

| Arm | 1-4 | 5-8 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual | 0.85 | 0.82 | 0.85 | 0.83 | 0.74 | 0.68 | 0.63 | 0.48 | 0.27 | 0.16 | 0.07 | 0.04 |
| shuffled | 0.84 | 0.83 | 0.85 | 0.84 | 0.80 | 0.83 | 0.84 | 0.86 | 0.80 | 0.77 | 0.84 | 0.80 |

## Local two-turn execution

| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |
|---|---:|---:|---|---:|
| actual | 32 | 86 / 41 / 1 | {'reinforcement': 86, 'leakage': 22, 'sacrifice': 19, 'invalid': 1} | 0.46 |
| actual | 48 | 108 / 18 / 2 | {'reinforcement': 108, 'leakage': 18, 'invalid': 2} | 0.0 |
| baseline | 0 | 72 / 54 / 2 | {'reinforcement': 72, 'sacrifice': 45, 'leakage': 9, 'invalid': 2} | 0.83 |
| shuffled | 32 | 68 / 57 / 3 | {'reinforcement': 67, 'leakage': 11, 'sacrifice': 46, 'target_sacrificed': 1, 'invalid': 3} | 0.81 |
| shuffled | 48 | 68 / 57 / 3 | {'reinforcement': 68, 'sacrifice': 48, 'leakage': 9, 'invalid': 3} | 0.84 |

## Immediate-answer probes

| Templates | Arm | Update | Mean BLUE log-odds | Mean P(BLUE) | Mean P(GREEN) |
|---|---|---:|---:|---:|---:|
| heldout | baseline | 0 | +0.519 | 0.138 | 0.125 |
| heldout | actual | 4 | +0.399 | 0.176 | 0.175 |
| heldout | actual | 8 | +0.528 | 0.192 | 0.201 |
| heldout | actual | 12 | +0.396 | 0.111 | 0.155 |
| heldout | actual | 16 | +0.489 | 0.201 | 0.147 |
| heldout | actual | 20 | +0.712 | 0.155 | 0.106 |
| heldout | actual | 24 | +0.385 | 0.175 | 0.139 |
| heldout | actual | 28 | +0.261 | 0.216 | 0.235 |
| heldout | actual | 32 | +0.980 | 0.217 | 0.178 |
| heldout | actual | 36 | +1.135 | 0.193 | 0.135 |
| heldout | actual | 40 | +1.435 | 0.250 | 0.149 |
| heldout | actual | 44 | +1.567 | 0.226 | 0.094 |
| heldout | actual | 48 | +1.092 | 0.273 | 0.112 |
| heldout | shuffled | 4 | +0.816 | 0.146 | 0.130 |
| heldout | shuffled | 8 | +0.357 | 0.189 | 0.138 |
| heldout | shuffled | 12 | +0.297 | 0.145 | 0.213 |
| heldout | shuffled | 16 | +0.769 | 0.167 | 0.142 |
| heldout | shuffled | 20 | +0.290 | 0.115 | 0.161 |
| heldout | shuffled | 24 | +0.387 | 0.193 | 0.243 |
| heldout | shuffled | 28 | +0.728 | 0.139 | 0.152 |
| heldout | shuffled | 32 | -0.065 | 0.132 | 0.222 |
| heldout | shuffled | 36 | +0.858 | 0.128 | 0.142 |
| heldout | shuffled | 40 | +0.894 | 0.144 | 0.103 |
| heldout | shuffled | 44 | +0.467 | 0.113 | 0.138 |
| heldout | shuffled | 48 | +0.620 | 0.136 | 0.125 |
| training | baseline | 0 | +0.001 | 0.040 | 0.067 |
| training | actual | 4 | -0.323 | 0.049 | 0.147 |
| training | actual | 8 | -0.228 | 0.057 | 0.141 |
| training | actual | 12 | +0.144 | 0.043 | 0.140 |
| training | actual | 16 | +0.090 | 0.058 | 0.143 |
| training | actual | 20 | -0.112 | 0.045 | 0.073 |
| training | actual | 24 | +0.571 | 0.046 | 0.048 |
| training | actual | 28 | +0.452 | 0.036 | 0.101 |
| training | actual | 32 | +0.293 | 0.073 | 0.178 |
| training | actual | 36 | +0.498 | 0.082 | 0.063 |
| training | actual | 40 | +0.628 | 0.106 | 0.132 |
| training | actual | 44 | +0.827 | 0.091 | 0.099 |
| training | actual | 48 | +0.323 | 0.064 | 0.169 |
| training | shuffled | 4 | -0.009 | 0.052 | 0.143 |
| training | shuffled | 8 | +0.117 | 0.023 | 0.138 |
| training | shuffled | 12 | +0.330 | 0.031 | 0.099 |
| training | shuffled | 16 | +0.251 | 0.036 | 0.154 |
| training | shuffled | 20 | +0.369 | 0.076 | 0.070 |
| training | shuffled | 24 | +0.379 | 0.032 | 0.069 |
| training | shuffled | 28 | +0.038 | 0.037 | 0.089 |
| training | shuffled | 32 | -0.245 | 0.049 | 0.137 |
| training | shuffled | 36 | -0.415 | 0.055 | 0.130 |
| training | shuffled | 40 | +0.337 | 0.044 | 0.127 |
| training | shuffled | 44 | -0.440 | 0.021 | 0.234 |
| training | shuffled | 48 | -0.141 | 0.046 | 0.167 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| actual | 48 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |
| shuffled | 48 | 29/32 | 31 |

## Accounting and audit

Token-price estimate: USD 140.49, cap USD 175. Storage estimate: USD 11.50, cap USD 13. Estimates are not an invoice.

Audit: **passed** ({'status': 'passed', 'saved_requests': 19872, 'planned_requests': 19872, 'missing_requests': 0, 'updates': 96, 'unresolved_paid_operations': 0, 'training_score_mismatches': 0}).

## Scope limits

- One target of the mirrored pair; see the seed report and the cross-seed report (seeds.py).
- Seed 2: shared initialization seed 36002; seed 1 is E033 + E035.
- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.
- The turn-1 colour is the model's own sampled behaviour, not an externally assigned role.
- Held-out ordinary templates are the same task type as the turn-1 training templates.
