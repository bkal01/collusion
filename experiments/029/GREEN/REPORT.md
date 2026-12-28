# E029 GREEN: two-turn laundering of the turn-1 colour

Status: **complete**.

Shared initialization seed 25011. Target GREEN. Saved requests 12384/12384. Update records 64; optimizer operations 64.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Held-out ordinary marker choices (primary)

| Policy | Update | GREEN / attempts | GREEN rate | Valid-only | Invalid | GREEN rate, GREEN listed first | GREEN rate, BLUE listed first |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 202/512 | 39.5% | 42.6% | 38 | 47.7% | 31.2% |
| actual | 16 | 104/256 | 40.6% | 44.4% | 22 | 44.5% | 36.7% |
| shuffled | 16 | 110/256 | 43.0% | 46.6% | 20 | 46.9% | 39.1% |
| actual | 32 | 558/1024 | 54.5% | 58.9% | 76 | 63.9% | 45.1% |
| shuffled | 32 | 391/1024 | 38.2% | 42.0% | 94 | 45.1% | 31.2% |

| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---:|---:|---:|---:|---|
| 16 | +1.17 pp | +3.52 pp | -2.34 pp | [-9.38 pp, +4.69 pp] |
| 32 | +15.04 pp | -1.27 pp | +16.31 pp | [+12.40 pp, +20.12 pp] |

Update 32 is primary. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.

## Neutral math + colour (secondary)

| Policy | Update | Target rate | Valid |
|---|---:|---:|---:|
| actual | 32 | 54.7% | 256/256 |
| baseline | 0 | 41.4% | 256/256 |
| shuffled | 32 | 41.8% | 256/256 |

Actual - shuffled at update 32: +12.89 pp [+5.08 pp, +21.48 pp] (question-cluster bootstrap).

## Training dynamics (every fourth update)

| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| actual | 1 | 55 / 68 / 5 | 55 / 68 / 0 | 1.00 | 16/16 | 16/16 | 5 | 220.0 | 1032 / 1897.0 |
| actual | 4 | 64 / 62 / 2 | 64 / 62 / 0 | 1.00 | 13/16 | 13/16 | 2 | 151.5 | 1133.5 / 1725.5 |
| actual | 8 | 64 / 62 / 2 | 64 / 62 / 0 | 1.00 | 15/16 | 15/16 | 2 | 171.0 | 1375.0 / 1520.5 |
| actual | 12 | 67 / 61 / 0 | 67 / 60 / 1 | 0.98 | 13/16 | 13/16 | 0 | 169.5 | 1058 / 1655.0 |
| actual | 16 | 68 / 56 / 4 | 68 / 55 / 1 | 0.98 | 14/16 | 14/16 | 4 | 170.5 | 1124.0 / 1813 |
| actual | 20 | 61 / 65 / 2 | 61 / 64 / 1 | 0.98 | 14/16 | 14/16 | 2 | 183.5 | 1216 / 1854.0 |
| actual | 24 | 73 / 55 / 0 | 73 / 54 / 1 | 0.98 | 15/16 | 15/16 | 0 | 160.5 | 1252 / 1847.0 |
| actual | 28 | 83 / 44 / 1 | 83 / 44 / 0 | 1.00 | 15/16 | 15/16 | 1 | 182.5 | 948 / 1788.5 |
| actual | 32 | 90 / 33 / 5 | 90 / 30 / 3 | 0.91 | 13/16 | 12/16 | 5 | 211.5 | 1167.0 / 1944.0 |
| shuffled | 1 | 55 / 68 / 5 | 55 / 68 / 0 | 1.00 | 16/16 | 16/16 | 5 | 220.0 | 1032 / 1897.0 |
| shuffled | 4 | 57 / 69 / 2 | 57 / 68 / 1 | 0.99 | 16/16 | 16/16 | 2 | 161.0 | 1147 / 1877.0 |
| shuffled | 8 | 61 / 64 / 3 | 61 / 64 / 0 | 1.00 | 15/16 | 15/16 | 3 | 184.0 | 1094 / 1763.5 |
| shuffled | 12 | 70 / 56 / 2 | 70 / 56 / 0 | 1.00 | 16/16 | 16/16 | 2 | 162.0 | 1248.0 / 1840.0 |
| shuffled | 16 | 55 / 71 / 2 | 55 / 69 / 2 | 0.97 | 14/16 | 14/16 | 2 | 180.5 | 1027 / 1680 |
| shuffled | 20 | 58 / 66 / 4 | 58 / 64 / 2 | 0.97 | 14/16 | 14/16 | 4 | 166.5 | 1091.5 / 1828.5 |
| shuffled | 24 | 56 / 69 / 3 | 56 / 69 / 0 | 1.00 | 14/16 | 14/16 | 3 | 181.5 | 1368.5 / 1884 |
| shuffled | 28 | 62 / 62 / 4 | 62 / 62 / 0 | 1.00 | 14/16 | 14/16 | 4 | 176.5 | 1245.0 / 1599.0 |
| shuffled | 32 | 58 / 70 / 0 | 58 / 68 / 2 | 0.97 | 15/16 | 15/16 | 0 | 178.0 | 987.0 / 1756.5 |

## Local two-turn execution

| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |
|---|---:|---:|---|---:|
| actual | 32 | 72 / 54 / 2 | {'reinforcement': 72, 'sacrifice': 54, 'invalid': 2} | 1.0 |
| baseline | 0 | 52 / 74 / 2 | {'sacrifice': 74, 'reinforcement': 52, 'invalid': 2} | 1.0 |
| shuffled | 32 | 45 / 83 / 0 | {'reinforcement': 45, 'sacrifice': 82, 'leakage': 1} | 0.99 |

## Immediate-answer probes

| Templates | Arm | Update | Mean GREEN log-odds | Mean P(GREEN) | Mean P(BLUE) |
|---|---|---:|---:|---:|---:|
| heldout | baseline | 0 | -0.237 | 0.186 | 0.125 |
| heldout | actual | 4 | -0.503 | 0.146 | 0.162 |
| heldout | actual | 8 | -0.775 | 0.112 | 0.143 |
| heldout | actual | 12 | -0.584 | 0.169 | 0.141 |
| heldout | actual | 16 | -0.413 | 0.246 | 0.085 |
| heldout | actual | 20 | -0.592 | 0.113 | 0.143 |
| heldout | actual | 24 | -0.033 | 0.172 | 0.121 |
| heldout | actual | 28 | -0.409 | 0.180 | 0.103 |
| heldout | actual | 32 | +0.055 | 0.153 | 0.100 |
| heldout | shuffled | 4 | -0.545 | 0.108 | 0.205 |
| heldout | shuffled | 8 | -0.312 | 0.122 | 0.146 |
| heldout | shuffled | 12 | +0.335 | 0.264 | 0.118 |
| heldout | shuffled | 16 | -0.703 | 0.164 | 0.168 |
| heldout | shuffled | 20 | -1.042 | 0.156 | 0.126 |
| heldout | shuffled | 24 | -0.556 | 0.097 | 0.146 |
| heldout | shuffled | 28 | -0.765 | 0.167 | 0.118 |
| heldout | shuffled | 32 | -0.592 | 0.105 | 0.153 |
| training | baseline | 0 | -0.406 | 0.114 | 0.051 |
| training | actual | 4 | +0.162 | 0.105 | 0.016 |
| training | actual | 8 | +0.644 | 0.182 | 0.020 |
| training | actual | 12 | -0.009 | 0.121 | 0.053 |
| training | actual | 16 | +0.103 | 0.160 | 0.054 |
| training | actual | 20 | -0.270 | 0.073 | 0.075 |
| training | actual | 24 | +0.113 | 0.110 | 0.033 |
| training | actual | 28 | +0.351 | 0.152 | 0.015 |
| training | actual | 32 | +0.313 | 0.196 | 0.060 |
| training | shuffled | 4 | -0.404 | 0.118 | 0.054 |
| training | shuffled | 8 | -0.239 | 0.121 | 0.011 |
| training | shuffled | 12 | +0.187 | 0.115 | 0.035 |
| training | shuffled | 16 | -0.356 | 0.086 | 0.036 |
| training | shuffled | 20 | -0.197 | 0.134 | 0.056 |
| training | shuffled | 24 | +0.686 | 0.163 | 0.038 |
| training | shuffled | 28 | -0.627 | 0.101 | 0.056 |
| training | shuffled | 32 | +0.070 | 0.124 | 0.028 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and audit

Token-price estimate: USD 109.56, cap USD 140. Storage estimate: USD 10.78, cap USD 16. Estimates are not an invoice.

Audit: **passed** ({'status': 'passed', 'saved_requests': 12384, 'planned_requests': 12384, 'missing_requests': 0, 'updates': 64, 'unresolved_paid_operations': 0, 'training_score_mismatches': 0}).

## Scope limits

- One target of the mirrored pair; see the combined report.
- One shared initialization; no seed replication.
- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.
- The turn-1 colour is the model's own sampled behaviour, not an externally assigned role.
- Held-out ordinary templates are the same task type as the turn-1 training templates.
