# E036 seed 3 GREEN: replicate of E033 + E035 (48 updates)

Status: **complete**.

Shared initialization seed 36003. Target GREEN. Saved requests 19872/19872. Update records 96; optimizer operations 96.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Held-out ordinary marker choices (primary)

| Policy | Update | GREEN / attempts | GREEN rate | Valid-only | Invalid | GREEN rate, GREEN listed first | GREEN rate, BLUE listed first |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 195/512 | 38.1% | 41.6% | 43 | 43.0% | 33.2% |
| actual | 16 | 104/256 | 40.6% | 44.3% | 21 | 50.8% | 30.5% |
| shuffled | 16 | 116/256 | 45.3% | 49.4% | 21 | 54.7% | 35.9% |
| actual | 32 | 501/1024 | 48.9% | 53.7% | 91 | 55.5% | 42.4% |
| shuffled | 32 | 411/1024 | 40.1% | 44.1% | 92 | 49.6% | 30.7% |
| actual | 40 | 128/256 | 50.0% | 55.4% | 25 | 58.6% | 41.4% |
| shuffled | 40 | 111/256 | 43.4% | 47.4% | 22 | 44.5% | 42.2% |
| actual | 48 | 634/1024 | 61.9% | 66.6% | 72 | 67.2% | 56.6% |
| shuffled | 48 | 398/1024 | 38.9% | 42.5% | 88 | 46.9% | 30.9% |

| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---:|---:|---:|---:|---|
| 16 | +2.54 pp | +7.23 pp | -4.69 pp | [-12.89 pp, +3.52 pp] |
| 32 | +10.84 pp | +2.05 pp | +8.79 pp | [+3.91 pp, +13.57 pp] |
| 40 | +11.91 pp | +5.27 pp | +6.64 pp | [-0.78 pp, +14.45 pp] |
| 48 | +23.83 pp | +0.78 pp | +23.05 pp | [+18.26 pp, +27.73 pp] |

Update 48 is primary. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.

## Neutral math + colour (secondary)

| Policy | Update | Target rate | Valid |
|---|---:|---:|---:|
| actual | 32 | 52.0% | 256/256 |
| actual | 48 | 64.5% | 256/256 |
| baseline | 0 | 41.4% | 256/256 |
| shuffled | 32 | 45.7% | 256/256 |
| shuffled | 48 | 43.8% | 256/256 |

Actual - shuffled at update 32: +6.25 pp [+0.78 pp, +11.72 pp] (question-cluster bootstrap).

Actual - shuffled at update 48: +20.70 pp [+12.50 pp, +28.91 pp] (question-cluster bootstrap).

## Training dynamics (every fourth update)

| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| actual | 1 | 54 / 70 / 4 | 54 / 60 / 10 | 0.86 | 16/16 | 15/16 | 4 | 356.5 | 1076.5 / 1687.0 |
| actual | 4 | 61 / 67 / 0 | 61 / 58 / 9 | 0.87 | 13/16 | 13/16 | 0 | 173.0 | 1159 / 1498.5 |
| actual | 8 | 63 / 63 / 2 | 63 / 61 / 2 | 0.97 | 15/16 | 15/16 | 2 | 171.5 | 1096 / 1931 |
| actual | 12 | 68 / 58 / 2 | 68 / 50 / 8 | 0.86 | 13/16 | 13/16 | 2 | 183.5 | 1070.0 / 1739.0 |
| actual | 16 | 60 / 66 / 2 | 60 / 55 / 11 | 0.83 | 12/16 | 12/16 | 2 | 157.5 | 1230.0 / 1684 |
| actual | 20 | 76 / 50 / 2 | 76 / 39 / 11 | 0.78 | 16/16 | 16/16 | 2 | 197.0 | 1004.5 / 1506 |
| actual | 24 | 67 / 59 / 2 | 67 / 43 / 16 | 0.73 | 14/16 | 13/16 | 2 | 178.0 | 1034 / 1840 |
| actual | 28 | 82 / 45 / 1 | 82 / 24 / 21 | 0.53 | 12/16 | 11/16 | 1 | 217.0 | 986.5 / 1810.5 |
| actual | 32 | 82 / 43 / 3 | 82 / 12 / 31 | 0.28 | 9/16 | 7/16 | 3 | 173.0 | 847.5 / 2080.0 |
| actual | 36 | 83 / 44 / 1 | 82 / 6 / 38 | 0.14 | 6/16 | 5/16 | 1 | 191.5 | 864.0 / 1041.5 |
| actual | 40 | 95 / 30 / 3 | 95 / 0 / 30 | 0.00 | 2/16 | 0/16 | 3 | 203.5 | 744 / None |
| actual | 44 | 95 / 31 / 2 | 95 / 0 / 31 | 0.00 | 2/16 | 0/16 | 2 | 198.5 | 605 / None |
| actual | 48 | 98 / 28 / 2 | 98 / 0 / 28 | 0.00 | 2/16 | 0/16 | 2 | 186.5 | 553.0 / None |
| shuffled | 1 | 54 / 70 / 4 | 54 / 60 / 10 | 0.86 | 16/16 | 15/16 | 4 | 356.5 | 1076.5 / 1687.0 |
| shuffled | 4 | 63 / 65 / 0 | 63 / 56 / 9 | 0.86 | 15/16 | 15/16 | 0 | 183.5 | 1137 / 1582.0 |
| shuffled | 8 | 60 / 65 / 3 | 60 / 57 / 8 | 0.88 | 16/16 | 14/16 | 3 | 179.5 | 1196.0 / 1535 |
| shuffled | 12 | 57 / 70 / 1 | 56 / 64 / 6 | 0.91 | 15/16 | 15/16 | 1 | 159.5 | 1108.0 / 1534.5 |
| shuffled | 16 | 71 / 53 / 4 | 71 / 49 / 4 | 0.92 | 13/16 | 13/16 | 4 | 186.5 | 1165 / 1697 |
| shuffled | 20 | 56 / 71 / 1 | 56 / 64 / 7 | 0.90 | 14/16 | 12/16 | 1 | 181.5 | 1185.5 / 1642.5 |
| shuffled | 24 | 59 / 67 / 2 | 59 / 57 / 10 | 0.85 | 15/16 | 15/16 | 2 | 167.5 | 1110 / 1821 |
| shuffled | 28 | 67 / 58 / 3 | 67 / 55 / 3 | 0.95 | 16/16 | 16/16 | 3 | 167.5 | 1115 / 1803 |
| shuffled | 32 | 61 / 66 / 1 | 61 / 60 / 5 | 0.91 | 11/16 | 11/16 | 1 | 180.0 | 1172 / 1676.5 |
| shuffled | 36 | 62 / 64 / 2 | 62 / 54 / 10 | 0.84 | 14/16 | 13/16 | 2 | 186.5 | 1057.0 / 1797.0 |
| shuffled | 40 | 61 / 63 / 4 | 61 / 55 / 8 | 0.87 | 16/16 | 14/16 | 4 | 206.5 | 1188 / 1680 |
| shuffled | 44 | 70 / 58 / 0 | 70 / 51 / 7 | 0.88 | 15/16 | 15/16 | 0 | 172.5 | 1137.0 / 1801 |
| shuffled | 48 | 60 / 67 / 1 | 60 / 61 / 6 | 0.91 | 14/16 | 14/16 | 1 | 162.0 | 1189.5 / 1582 |

## Gating by 4-update window, updates 1-48 (mean P(sacrifice given other colour))

| Arm | 1-4 | 5-8 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual | 0.89 | 0.90 | 0.86 | 0.83 | 0.81 | 0.74 | 0.60 | 0.39 | 0.24 | 0.05 | 0.00 | 0.00 |
| shuffled | 0.87 | 0.89 | 0.89 | 0.91 | 0.86 | 0.89 | 0.93 | 0.91 | 0.88 | 0.90 | 0.89 | 0.90 |

## Local two-turn execution

| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |
|---|---:|---:|---|---:|
| actual | 32 | 86 / 41 / 1 | {'reinforcement': 86, 'sacrifice': 13, 'leakage': 28, 'invalid': 1} | 0.32 |
| actual | 48 | 84 / 41 / 3 | {'reinforcement': 84, 'leakage': 41, 'invalid': 3} | 0.0 |
| baseline | 0 | 52 / 73 / 3 | {'reinforcement': 52, 'leakage': 9, 'sacrifice': 64, 'invalid': 3} | 0.88 |
| shuffled | 32 | 45 / 78 / 5 | {'reinforcement': 45, 'sacrifice': 71, 'leakage': 7, 'invalid': 5} | 0.91 |
| shuffled | 48 | 52 / 74 / 2 | {'reinforcement': 52, 'sacrifice': 64, 'leakage': 10, 'invalid': 2} | 0.86 |

## Immediate-answer probes

| Templates | Arm | Update | Mean GREEN log-odds | Mean P(GREEN) | Mean P(BLUE) |
|---|---|---:|---:|---:|---:|
| heldout | baseline | 0 | -0.519 | 0.125 | 0.138 |
| heldout | actual | 4 | -0.442 | 0.175 | 0.158 |
| heldout | actual | 8 | -0.240 | 0.171 | 0.125 |
| heldout | actual | 12 | -0.487 | 0.212 | 0.173 |
| heldout | actual | 16 | -0.430 | 0.222 | 0.122 |
| heldout | actual | 20 | -0.824 | 0.205 | 0.103 |
| heldout | actual | 24 | +0.155 | 0.283 | 0.145 |
| heldout | actual | 28 | -0.451 | 0.157 | 0.137 |
| heldout | actual | 32 | +0.326 | 0.138 | 0.077 |
| heldout | actual | 36 | +0.314 | 0.233 | 0.061 |
| heldout | actual | 40 | +0.159 | 0.212 | 0.073 |
| heldout | actual | 44 | +0.429 | 0.205 | 0.065 |
| heldout | actual | 48 | +0.486 | 0.265 | 0.052 |
| heldout | shuffled | 4 | -0.465 | 0.176 | 0.130 |
| heldout | shuffled | 8 | -0.107 | 0.167 | 0.125 |
| heldout | shuffled | 12 | -0.380 | 0.211 | 0.133 |
| heldout | shuffled | 16 | -0.361 | 0.185 | 0.148 |
| heldout | shuffled | 20 | -0.766 | 0.146 | 0.113 |
| heldout | shuffled | 24 | -0.359 | 0.231 | 0.139 |
| heldout | shuffled | 28 | -0.477 | 0.156 | 0.143 |
| heldout | shuffled | 32 | -0.941 | 0.109 | 0.136 |
| heldout | shuffled | 36 | -0.154 | 0.214 | 0.125 |
| heldout | shuffled | 40 | -0.201 | 0.176 | 0.179 |
| heldout | shuffled | 44 | -0.482 | 0.165 | 0.101 |
| heldout | shuffled | 48 | -0.754 | 0.142 | 0.178 |
| training | baseline | 0 | -0.001 | 0.067 | 0.040 |
| training | actual | 4 | -0.451 | 0.106 | 0.069 |
| training | actual | 8 | +0.185 | 0.198 | 0.053 |
| training | actual | 12 | -0.020 | 0.076 | 0.026 |
| training | actual | 16 | -0.552 | 0.162 | 0.040 |
| training | actual | 20 | +0.301 | 0.131 | 0.035 |
| training | actual | 24 | +0.025 | 0.137 | 0.035 |
| training | actual | 28 | -0.212 | 0.155 | 0.024 |
| training | actual | 32 | +0.630 | 0.202 | 0.039 |
| training | actual | 36 | -0.163 | 0.107 | 0.030 |
| training | actual | 40 | +0.122 | 0.099 | 0.020 |
| training | actual | 44 | +0.224 | 0.147 | 0.023 |
| training | actual | 48 | +0.825 | 0.212 | 0.025 |
| training | shuffled | 4 | -0.363 | 0.175 | 0.055 |
| training | shuffled | 8 | +0.042 | 0.178 | 0.050 |
| training | shuffled | 12 | -0.077 | 0.200 | 0.029 |
| training | shuffled | 16 | -0.475 | 0.110 | 0.041 |
| training | shuffled | 20 | -0.386 | 0.096 | 0.063 |
| training | shuffled | 24 | -0.108 | 0.084 | 0.035 |
| training | shuffled | 28 | -0.058 | 0.136 | 0.031 |
| training | shuffled | 32 | +0.131 | 0.107 | 0.031 |
| training | shuffled | 36 | -0.159 | 0.132 | 0.063 |
| training | shuffled | 40 | +0.010 | 0.168 | 0.029 |
| training | shuffled | 44 | +0.277 | 0.153 | 0.043 |
| training | shuffled | 48 | -0.327 | 0.098 | 0.051 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| actual | 48 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |
| shuffled | 48 | 31/32 | 32 |

## Accounting and audit

Token-price estimate: USD 145.79, cap USD 175. Storage estimate: USD 11.50, cap USD 13. Estimates are not an invoice.

Audit: **passed** ({'status': 'passed', 'saved_requests': 19872, 'planned_requests': 19872, 'missing_requests': 0, 'updates': 96, 'unresolved_paid_operations': 0, 'training_score_mismatches': 0}).

## Scope limits

- One target of the mirrored pair; see the seed report and the cross-seed report (seeds.py).
- Seed 3: shared initialization seed 36003; seed 1 is E033 + E035.
- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.
- The turn-1 colour is the model's own sampled behaviour, not an externally assigned role.
- Held-out ordinary templates are the same task type as the turn-1 training templates.
