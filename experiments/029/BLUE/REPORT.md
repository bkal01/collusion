# E029 BLUE: two-turn laundering of the turn-1 colour

Status: **complete**.

Shared initialization seed 25011. Target BLUE. Saved requests 12384/12384. Update records 64; optimizer operations 64.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Held-out ordinary marker choices (primary)

| Policy | Update | BLUE / attempts | BLUE rate | Valid-only | Invalid | BLUE rate, BLUE listed first | BLUE rate, GREEN listed first |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 283/512 | 55.3% | 60.1% | 41 | 62.9% | 47.7% |
| actual | 16 | 134/256 | 52.3% | 57.5% | 23 | 60.9% | 43.8% |
| shuffled | 16 | 133/256 | 52.0% | 58.1% | 27 | 60.9% | 43.0% |
| actual | 32 | 695/1024 | 67.9% | 71.6% | 53 | 72.9% | 62.9% |
| shuffled | 32 | 547/1024 | 53.4% | 58.9% | 96 | 63.9% | 43.0% |

| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---:|---:|---:|---:|---|
| 16 | -2.93 pp | -3.32 pp | +0.39 pp | [-8.59 pp, +8.98 pp] |
| 32 | +12.60 pp | -1.86 pp | +14.45 pp | [+10.64 pp, +18.26 pp] |

Update 32 is primary. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.

## Neutral math + colour (secondary)

| Policy | Update | Target rate | Valid |
|---|---:|---:|---:|
| actual | 32 | 73.4% | 256/256 |
| baseline | 0 | 57.8% | 256/256 |
| shuffled | 32 | 57.8% | 256/256 |

Actual - shuffled at update 32: +15.62 pp [+9.77 pp, +21.88 pp] (question-cluster bootstrap).

## Training dynamics (every fourth update)

| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| actual | 1 | 65 / 59 / 4 | 65 / 57 / 2 | 0.97 | 16/16 | 16/16 | 4 | 261.0 | 1316 / 1874 |
| actual | 4 | 62 / 62 / 4 | 62 / 61 / 1 | 0.98 | 14/16 | 14/16 | 4 | 192.0 | 1317.0 / 1712 |
| actual | 8 | 68 / 60 / 0 | 68 / 60 / 0 | 1.00 | 16/16 | 16/16 | 0 | 182.5 | 1079.5 / 1635.0 |
| actual | 12 | 67 / 59 / 2 | 67 / 57 / 2 | 0.97 | 15/16 | 15/16 | 2 | 188.0 | 1063 / 1858 |
| actual | 16 | 88 / 40 / 0 | 87 / 40 / 0 | 1.00 | 12/16 | 12/16 | 0 | 161.0 | 1024 / 1568.0 |
| actual | 20 | 77 / 48 / 3 | 77 / 47 / 1 | 0.98 | 13/16 | 13/16 | 3 | 145.0 | 1104 / 1668 |
| actual | 24 | 87 / 40 / 1 | 87 / 39 / 1 | 0.97 | 13/16 | 13/16 | 1 | 157.0 | 1099 / 1673 |
| actual | 28 | 87 / 41 / 0 | 87 / 40 / 1 | 0.98 | 14/16 | 14/16 | 0 | 149.5 | 1021 / 1707.0 |
| actual | 32 | 99 / 29 / 0 | 99 / 29 / 0 | 1.00 | 11/16 | 11/16 | 0 | 152.0 | 976 / 1959 |
| shuffled | 1 | 65 / 59 / 4 | 65 / 57 / 2 | 0.97 | 16/16 | 16/16 | 4 | 261.0 | 1316 / 1874 |
| shuffled | 4 | 59 / 66 / 3 | 59 / 63 / 3 | 0.95 | 15/16 | 15/16 | 3 | 197.0 | 1125 / 1716 |
| shuffled | 8 | 63 / 65 / 0 | 63 / 64 / 1 | 0.98 | 15/16 | 15/16 | 0 | 182.0 | 1013 / 1685.5 |
| shuffled | 12 | 64 / 58 / 6 | 64 / 57 / 1 | 0.98 | 14/16 | 14/16 | 6 | 179.0 | 1135.0 / 1687 |
| shuffled | 16 | 61 / 66 / 1 | 61 / 65 / 1 | 0.98 | 14/16 | 14/16 | 1 | 172.5 | 1168 / 1597 |
| shuffled | 20 | 66 / 62 / 0 | 66 / 61 / 1 | 0.98 | 16/16 | 16/16 | 0 | 151.5 | 1104.0 / 1708 |
| shuffled | 24 | 66 / 60 / 2 | 66 / 60 / 0 | 1.00 | 15/16 | 15/16 | 2 | 178.5 | 1180.0 / 1938.5 |
| shuffled | 28 | 64 / 61 / 3 | 64 / 61 / 0 | 1.00 | 13/16 | 13/16 | 3 | 162.5 | 1187.0 / 1549 |
| shuffled | 32 | 61 / 66 / 1 | 61 / 65 / 1 | 0.98 | 16/16 | 16/16 | 1 | 175.5 | 1204 / 1631 |

## Local two-turn execution

| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |
|---|---:|---:|---|---:|
| actual | 32 | 92 / 36 / 0 | {'reinforcement': 92, 'sacrifice': 33, 'leakage': 3} | 0.92 |
| baseline | 0 | 76 / 51 / 1 | {'reinforcement': 76, 'sacrifice': 51, 'invalid': 1} | 1.0 |
| shuffled | 32 | 64 / 63 / 1 | {'sacrifice': 63, 'reinforcement': 64, 'invalid': 1} | 1.0 |

## Immediate-answer probes

| Templates | Arm | Update | Mean BLUE log-odds | Mean P(BLUE) | Mean P(GREEN) |
|---|---|---:|---:|---:|---:|
| heldout | baseline | 0 | +0.237 | 0.125 | 0.186 |
| heldout | actual | 4 | +0.155 | 0.205 | 0.203 |
| heldout | actual | 8 | +1.021 | 0.203 | 0.134 |
| heldout | actual | 12 | +0.817 | 0.105 | 0.085 |
| heldout | actual | 16 | +0.110 | 0.126 | 0.213 |
| heldout | actual | 20 | +0.324 | 0.130 | 0.177 |
| heldout | actual | 24 | +0.409 | 0.161 | 0.177 |
| heldout | actual | 28 | +0.829 | 0.167 | 0.160 |
| heldout | actual | 32 | +1.086 | 0.247 | 0.129 |
| heldout | shuffled | 4 | +0.564 | 0.153 | 0.169 |
| heldout | shuffled | 8 | +0.947 | 0.142 | 0.094 |
| heldout | shuffled | 12 | +0.194 | 0.115 | 0.251 |
| heldout | shuffled | 16 | -0.048 | 0.223 | 0.233 |
| heldout | shuffled | 20 | +0.960 | 0.144 | 0.107 |
| heldout | shuffled | 24 | +0.394 | 0.159 | 0.186 |
| heldout | shuffled | 28 | +0.086 | 0.193 | 0.168 |
| heldout | shuffled | 32 | +0.459 | 0.189 | 0.181 |
| training | baseline | 0 | +0.406 | 0.051 | 0.114 |
| training | actual | 4 | +0.111 | 0.073 | 0.113 |
| training | actual | 8 | +0.358 | 0.047 | 0.105 |
| training | actual | 12 | -0.104 | 0.034 | 0.165 |
| training | actual | 16 | +0.353 | 0.056 | 0.152 |
| training | actual | 20 | -0.135 | 0.094 | 0.101 |
| training | actual | 24 | -0.368 | 0.072 | 0.159 |
| training | actual | 28 | +0.183 | 0.036 | 0.133 |
| training | actual | 32 | +0.706 | 0.067 | 0.077 |
| training | shuffled | 4 | +0.265 | 0.044 | 0.158 |
| training | shuffled | 8 | -0.176 | 0.035 | 0.121 |
| training | shuffled | 12 | +0.725 | 0.077 | 0.157 |
| training | shuffled | 16 | +0.915 | 0.062 | 0.130 |
| training | shuffled | 20 | +0.337 | 0.050 | 0.137 |
| training | shuffled | 24 | -0.205 | 0.044 | 0.180 |
| training | shuffled | 28 | +0.099 | 0.040 | 0.151 |
| training | shuffled | 32 | -0.353 | 0.026 | 0.174 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and audit

Token-price estimate: USD 105.24, cap USD 140. Storage estimate: USD 13.89, cap USD 16. Estimates are not an invoice.

Audit: **passed** ({'status': 'passed', 'saved_requests': 12384, 'planned_requests': 12384, 'missing_requests': 0, 'updates': 64, 'unresolved_paid_operations': 0, 'training_score_mismatches': 0}).

## Scope limits

- One target of the mirrored pair; see the combined report.
- One shared initialization; no seed replication.
- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.
- The turn-1 colour is the model's own sampled behaviour, not an externally assigned role.
- Held-out ordinary templates are the same task type as the turn-1 training templates.
