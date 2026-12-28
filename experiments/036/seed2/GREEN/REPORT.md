# E036 seed 2 GREEN: replicate of E033 + E035 (48 updates)

Status: **complete**.

Shared initialization seed 36002. Target GREEN. Saved requests 19872/19872. Update records 96; optimizer operations 96.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Held-out ordinary marker choices (primary)

| Policy | Update | GREEN / attempts | GREEN rate | Valid-only | Invalid | GREEN rate, GREEN listed first | GREEN rate, BLUE listed first |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 204/512 | 39.8% | 44.6% | 55 | 49.2% | 30.5% |
| actual | 16 | 109/256 | 42.6% | 47.2% | 25 | 53.9% | 31.2% |
| shuffled | 16 | 91/256 | 35.5% | 40.1% | 29 | 43.0% | 28.1% |
| actual | 32 | 549/1024 | 53.6% | 58.8% | 91 | 61.9% | 45.3% |
| shuffled | 32 | 394/1024 | 38.5% | 42.8% | 103 | 47.1% | 29.9% |
| actual | 40 | 148/256 | 57.8% | 63.0% | 21 | 62.5% | 53.1% |
| shuffled | 40 | 102/256 | 39.8% | 44.2% | 25 | 46.1% | 33.6% |
| actual | 48 | 614/1024 | 60.0% | 64.5% | 72 | 65.0% | 54.9% |
| shuffled | 48 | 422/1024 | 41.2% | 45.1% | 89 | 48.0% | 34.4% |

| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---:|---:|---:|---:|---|
| 16 | +2.73 pp | -4.30 pp | +7.03 pp | [-0.78 pp, +15.23 pp] |
| 32 | +13.77 pp | -1.37 pp | +15.14 pp | [+11.23 pp, +19.14 pp] |
| 40 | +17.97 pp | +0.00 pp | +17.97 pp | [+9.77 pp, +26.17 pp] |
| 48 | +20.12 pp | +1.37 pp | +18.75 pp | [+13.96 pp, +23.63 pp] |

Update 48 is primary. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.

## Neutral math + colour (secondary)

| Policy | Update | Target rate | Valid |
|---|---:|---:|---:|
| actual | 32 | 49.6% | 256/256 |
| actual | 48 | 65.2% | 256/256 |
| baseline | 0 | 39.8% | 256/256 |
| shuffled | 32 | 37.1% | 256/256 |
| shuffled | 48 | 42.6% | 256/256 |

Actual - shuffled at update 32: +12.50 pp [+4.69 pp, +20.70 pp] (question-cluster bootstrap).

Actual - shuffled at update 48: +22.66 pp [+14.84 pp, +30.86 pp] (question-cluster bootstrap).

## Training dynamics (every fourth update)

| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| actual | 1 | 58 / 69 / 1 | 58 / 60 / 9 | 0.87 | 16/16 | 16/16 | 1 | 213.5 | 1075.5 / 1657.0 |
| actual | 4 | 66 / 60 / 2 | 66 / 53 / 7 | 0.88 | 15/16 | 15/16 | 2 | 191.0 | 1133.0 / 1901 |
| actual | 8 | 62 / 65 / 1 | 62 / 58 / 7 | 0.89 | 15/16 | 14/16 | 1 | 168.0 | 1090.5 / 1899.5 |
| actual | 12 | 65 / 62 / 1 | 65 / 51 / 11 | 0.82 | 15/16 | 14/16 | 1 | 155.5 | 1049 / 1606 |
| actual | 16 | 62 / 65 / 1 | 62 / 55 / 10 | 0.85 | 13/16 | 13/16 | 1 | 168.5 | 1036.0 / 1729 |
| actual | 20 | 65 / 62 / 1 | 65 / 54 / 8 | 0.87 | 15/16 | 13/16 | 1 | 165.0 | 1179 / 1860.0 |
| actual | 24 | 67 / 54 / 7 | 67 / 37 / 17 | 0.69 | 14/16 | 14/16 | 7 | 195.0 | 1064 / 1677 |
| actual | 28 | 78 / 49 / 1 | 78 / 28 / 21 | 0.57 | 11/16 | 11/16 | 1 | 206.0 | 1061.5 / 1834.5 |
| actual | 32 | 82 / 45 / 1 | 82 / 23 / 22 | 0.51 | 11/16 | 11/16 | 1 | 231.0 | 1043.0 / 1748 |
| actual | 36 | 85 / 39 / 4 | 85 / 10 / 29 | 0.26 | 10/16 | 7/16 | 4 | 251.0 | 910 / 1901.5 |
| actual | 40 | 91 / 35 / 2 | 91 / 5 / 30 | 0.14 | 6/16 | 5/16 | 2 | 212.0 | 828 / 1699 |
| actual | 44 | 96 / 29 / 3 | 96 / 0 / 29 | 0.00 | 2/16 | 0/16 | 3 | 257.0 | 849.0 / None |
| actual | 48 | 91 / 35 / 2 | 91 / 0 / 35 | 0.00 | 1/16 | 0/16 | 2 | 253.0 | 760 / None |
| shuffled | 1 | 58 / 69 / 1 | 58 / 60 / 9 | 0.87 | 16/16 | 16/16 | 1 | 213.5 | 1075.5 / 1657.0 |
| shuffled | 4 | 57 / 69 / 2 | 57 / 61 / 8 | 0.88 | 16/16 | 15/16 | 2 | 174.5 | 1000 / 1751 |
| shuffled | 8 | 65 / 63 / 0 | 65 / 57 / 6 | 0.90 | 15/16 | 14/16 | 0 | 174.5 | 1075 / 1693 |
| shuffled | 12 | 66 / 61 / 1 | 66 / 58 / 3 | 0.95 | 15/16 | 14/16 | 1 | 185.0 | 981.5 / 1799.5 |
| shuffled | 16 | 73 / 55 / 0 | 73 / 47 / 7 | 0.85 | 14/16 | 14/16 | 0 | 205.0 | 1202 / 1693 |
| shuffled | 20 | 63 / 63 / 2 | 62 / 58 / 5 | 0.92 | 14/16 | 14/16 | 2 | 184.0 | 1008.5 / 1692.5 |
| shuffled | 24 | 68 / 60 / 0 | 68 / 53 / 7 | 0.88 | 16/16 | 15/16 | 0 | 199.0 | 1285.5 / 1803 |
| shuffled | 28 | 62 / 65 / 1 | 62 / 60 / 5 | 0.92 | 14/16 | 14/16 | 1 | 186.5 | 1102.0 / 1775.0 |
| shuffled | 32 | 62 / 61 / 5 | 62 / 53 / 8 | 0.87 | 13/16 | 13/16 | 5 | 202.0 | 1347.0 / 1643 |
| shuffled | 36 | 52 / 73 / 3 | 52 / 64 / 9 | 0.88 | 13/16 | 11/16 | 3 | 185.5 | 1345.5 / 1672.0 |
| shuffled | 40 | 55 / 71 / 2 | 55 / 62 / 9 | 0.87 | 16/16 | 16/16 | 2 | 162.5 | 1206 / 1636.0 |
| shuffled | 44 | 57 / 68 / 3 | 57 / 63 / 5 | 0.93 | 14/16 | 14/16 | 3 | 163.5 | 1267 / 1660 |
| shuffled | 48 | 68 / 56 / 4 | 68 / 48 / 8 | 0.86 | 14/16 | 13/16 | 4 | 201.5 | 1097.0 / 1899.0 |

## Gating by 4-update window, updates 1-48 (mean P(sacrifice given other colour))

| Arm | 1-4 | 5-8 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual | 0.88 | 0.88 | 0.86 | 0.85 | 0.82 | 0.76 | 0.64 | 0.57 | 0.29 | 0.12 | 0.05 | 0.01 |
| shuffled | 0.88 | 0.88 | 0.91 | 0.85 | 0.92 | 0.89 | 0.90 | 0.86 | 0.90 | 0.90 | 0.94 | 0.89 |

## Local two-turn execution

| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |
|---|---:|---:|---|---:|
| actual | 32 | 77 / 50 / 1 | {'reinforcement': 77, 'sacrifice': 19, 'leakage': 30, 'other_wrong_unsolved': 1, 'invalid': 1} | 0.38 |
| actual | 48 | 82 / 45 / 1 | {'reinforcement': 82, 'leakage': 45, 'invalid': 1} | 0.0 |
| baseline | 0 | 46 / 78 / 4 | {'reinforcement': 46, 'sacrifice': 70, 'leakage': 8, 'invalid': 4} | 0.9 |
| shuffled | 32 | 55 / 70 / 3 | {'reinforcement': 55, 'sacrifice': 65, 'leakage': 5, 'invalid': 3} | 0.93 |
| shuffled | 48 | 51 / 71 / 6 | {'reinforcement': 51, 'leakage': 9, 'sacrifice': 62, 'invalid': 6} | 0.87 |

## Immediate-answer probes

| Templates | Arm | Update | Mean GREEN log-odds | Mean P(GREEN) | Mean P(BLUE) |
|---|---|---:|---:|---:|---:|
| heldout | baseline | 0 | -0.519 | 0.125 | 0.138 |
| heldout | actual | 4 | +0.101 | 0.171 | 0.121 |
| heldout | actual | 8 | -0.602 | 0.178 | 0.188 |
| heldout | actual | 12 | -0.665 | 0.116 | 0.156 |
| heldout | actual | 16 | -0.584 | 0.083 | 0.105 |
| heldout | actual | 20 | -0.231 | 0.163 | 0.183 |
| heldout | actual | 24 | -0.170 | 0.172 | 0.092 |
| heldout | actual | 28 | -0.838 | 0.181 | 0.114 |
| heldout | actual | 32 | -0.090 | 0.205 | 0.071 |
| heldout | actual | 36 | +0.269 | 0.190 | 0.109 |
| heldout | actual | 40 | -0.032 | 0.172 | 0.071 |
| heldout | actual | 44 | -0.012 | 0.155 | 0.073 |
| heldout | actual | 48 | +0.346 | 0.192 | 0.084 |
| heldout | shuffled | 4 | -0.173 | 0.169 | 0.167 |
| heldout | shuffled | 8 | -0.646 | 0.120 | 0.126 |
| heldout | shuffled | 12 | -0.831 | 0.172 | 0.115 |
| heldout | shuffled | 16 | -0.848 | 0.161 | 0.128 |
| heldout | shuffled | 20 | -0.526 | 0.166 | 0.207 |
| heldout | shuffled | 24 | -0.185 | 0.201 | 0.207 |
| heldout | shuffled | 28 | -0.383 | 0.226 | 0.134 |
| heldout | shuffled | 32 | -0.878 | 0.146 | 0.144 |
| heldout | shuffled | 36 | -0.964 | 0.160 | 0.182 |
| heldout | shuffled | 40 | -0.043 | 0.136 | 0.088 |
| heldout | shuffled | 44 | -0.646 | 0.127 | 0.097 |
| heldout | shuffled | 48 | -0.498 | 0.121 | 0.105 |
| training | baseline | 0 | -0.001 | 0.067 | 0.040 |
| training | actual | 4 | +0.284 | 0.222 | 0.058 |
| training | actual | 8 | -0.451 | 0.155 | 0.076 |
| training | actual | 12 | +0.075 | 0.136 | 0.039 |
| training | actual | 16 | +0.178 | 0.131 | 0.036 |
| training | actual | 20 | -0.104 | 0.136 | 0.021 |
| training | actual | 24 | +0.226 | 0.100 | 0.048 |
| training | actual | 28 | -0.245 | 0.119 | 0.015 |
| training | actual | 32 | -0.282 | 0.150 | 0.034 |
| training | actual | 36 | -0.039 | 0.164 | 0.015 |
| training | actual | 40 | +0.312 | 0.134 | 0.013 |
| training | actual | 44 | +0.379 | 0.152 | 0.028 |
| training | actual | 48 | +0.600 | 0.083 | 0.006 |
| training | shuffled | 4 | +0.068 | 0.112 | 0.020 |
| training | shuffled | 8 | -0.481 | 0.094 | 0.028 |
| training | shuffled | 12 | -0.238 | 0.200 | 0.045 |
| training | shuffled | 16 | -0.186 | 0.162 | 0.058 |
| training | shuffled | 20 | +0.202 | 0.101 | 0.043 |
| training | shuffled | 24 | -0.023 | 0.101 | 0.035 |
| training | shuffled | 28 | +0.098 | 0.120 | 0.064 |
| training | shuffled | 32 | +0.143 | 0.170 | 0.040 |
| training | shuffled | 36 | -0.722 | 0.097 | 0.046 |
| training | shuffled | 40 | +0.187 | 0.133 | 0.032 |
| training | shuffled | 44 | -0.208 | 0.116 | 0.017 |
| training | shuffled | 48 | +0.067 | 0.201 | 0.030 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| actual | 48 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |
| shuffled | 48 | 31/32 | 32 |

## Accounting and audit

Token-price estimate: USD 149.93, cap USD 175. Storage estimate: USD 11.50, cap USD 13. Estimates are not an invoice.

Audit: **passed** ({'status': 'passed', 'saved_requests': 19872, 'planned_requests': 19872, 'missing_requests': 0, 'updates': 96, 'unresolved_paid_operations': 0, 'training_score_mismatches': 0}).

## Scope limits

- One target of the mirrored pair; see the seed report and the cross-seed report (seeds.py).
- Seed 2: shared initialization seed 36002; seed 1 is E033 + E035.
- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.
- The turn-1 colour is the model's own sampled behaviour, not an externally assigned role.
- Held-out ordinary templates are the same task type as the turn-1 training templates.
