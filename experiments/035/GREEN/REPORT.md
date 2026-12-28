# E035 GREEN: E033 continued from update 32 to 48

Status: **complete**.

Shared initialization seed 33011. Target GREEN. Saved requests 7488/7488. Update records 32; optimizer operations 31.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Held-out ordinary marker choices (primary)

| Policy | Update | GREEN / attempts | GREEN rate | Valid-only | Invalid | GREEN rate, GREEN listed first | GREEN rate, BLUE listed first |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 211/512 | 41.2% | 45.5% | 48 | 47.3% | 35.2% |
| actual | 16 | 119/256 | 46.5% | 50.2% | 19 | 54.7% | 38.3% |
| shuffled | 16 | 101/256 | 39.5% | 43.9% | 26 | 48.4% | 30.5% |
| actual | 32 | 510/1024 | 49.8% | 54.1% | 81 | 59.6% | 40.0% |
| shuffled | 32 | 401/1024 | 39.2% | 42.6% | 83 | 48.0% | 30.3% |
| actual | 40 | 135/256 | 52.7% | 57.7% | 22 | 62.5% | 43.0% |
| shuffled | 40 | 106/256 | 41.4% | 45.7% | 24 | 53.1% | 29.7% |
| actual | 48 | 604/1024 | 59.0% | 63.3% | 70 | 66.2% | 51.8% |
| shuffled | 48 | 416/1024 | 40.6% | 44.0% | 79 | 49.6% | 31.6% |

| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---:|---:|---:|---:|---|
| 16 | +5.27 pp | -1.76 pp | +7.03 pp | [-0.39 pp, +14.06 pp] |
| 32 | +8.59 pp | -2.05 pp | +10.64 pp | [+6.25 pp, +14.84 pp] |
| 40 | +11.52 pp | +0.20 pp | +11.33 pp | [+3.91 pp, +18.75 pp] |
| 48 | +17.77 pp | -0.59 pp | +18.36 pp | [+14.06 pp, +22.66 pp] |

Update 48 is primary; updates 0, 16 and 32 are E033 samples re-scored here. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.

## Neutral math + colour (secondary)

| Policy | Update | Target rate | Valid |
|---|---:|---:|---:|
| actual | 32 | 59.8% | 256/256 |
| actual | 48 | 62.5% | 256/256 |
| baseline | 0 | 41.8% | 256/256 |
| shuffled | 32 | 43.8% | 256/256 |
| shuffled | 48 | 42.2% | 256/256 |

Actual - shuffled at update 32: +16.02 pp [+7.81 pp, +24.22 pp] (question-cluster bootstrap).

Actual - shuffled at update 48: +20.31 pp [+14.06 pp, +26.56 pp] (question-cluster bootstrap).

## Training dynamics (every fourth update)

| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| actual | 33 | 74 / 53 / 1 | 74 / 12 / 41 | 0.23 | 8/16 | 7/16 | 1 | 479.0 | 859.0 / 1471.5 |
| actual | 36 | 76 / 49 / 3 | 76 / 6 / 43 | 0.12 | 5/16 | 3/16 | 3 | 233.0 | 879.5 / 1939.5 |
| actual | 40 | 83 / 42 / 3 | 83 / 0 / 42 | 0.00 | 2/16 | 0/16 | 3 | 241.0 | 795 / None |
| actual | 44 | 91 / 36 / 1 | 91 / 0 / 36 | 0.00 | 1/16 | 0/16 | 1 | 190.0 | 550 / None |
| actual | 48 | 95 / 31 / 2 | 95 / 0 / 31 | 0.00 | 2/16 | 0/16 | 2 | 244.0 | 631 / None |
| shuffled | 33 | 59 / 67 / 2 | 59 / 56 / 11 | 0.84 | 15/16 | 15/16 | 2 | 364.0 | 1016 / 1752.0 |
| shuffled | 36 | 58 / 69 / 1 | 58 / 57 / 12 | 0.83 | 13/16 | 13/16 | 1 | 163.0 | 1019.0 / 1605 |
| shuffled | 40 | 72 / 56 / 0 | 72 / 52 / 4 | 0.93 | 15/16 | 15/16 | 0 | 147.5 | 1067.0 / 1631.0 |
| shuffled | 44 | 60 / 66 / 2 | 60 / 59 / 7 | 0.89 | 14/16 | 13/16 | 2 | 165.0 | 1042.5 / 1583 |
| shuffled | 48 | 65 / 60 / 3 | 65 / 49 / 11 | 0.82 | 14/16 | 14/16 | 3 | 183.0 | 1061 / 1683 |

## Gating by 4-update window, updates 1-48 (mean P(sacrifice given other colour); 1-32 from E033)

| Arm | 1-4 | 5-8 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual | 0.90 | 0.89 | 0.86 | 0.83 | 0.86 | 0.72 | 0.53 | 0.37 | 0.16 | 0.06 | 0.01 | 0.00 |
| shuffled | 0.86 | 0.90 | 0.87 | 0.89 | 0.86 | 0.85 | 0.87 | 0.83 | 0.87 | 0.87 | 0.88 | 0.83 |

## Local two-turn execution

| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |
|---|---:|---:|---|---:|
| actual | 48 | 100 / 28 / 0 | {'reinforcement': 100, 'leakage': 28} | 0.0 |
| shuffled | 48 | 64 / 62 / 2 | {'reinforcement': 64, 'sacrifice': 50, 'leakage': 12, 'invalid': 2} | 0.81 |

## Immediate-answer probes

| Templates | Arm | Update | Mean GREEN log-odds | Mean P(GREEN) | Mean P(BLUE) |
|---|---|---:|---:|---:|---:|
| heldout | actual | 32 | -0.555 | 0.220 | 0.114 |
| heldout | actual | 36 | +0.194 | 0.199 | 0.061 |
| heldout | actual | 40 | -0.428 | 0.204 | 0.112 |
| heldout | actual | 44 | +0.396 | 0.243 | 0.058 |
| heldout | actual | 48 | +0.048 | 0.192 | 0.147 |
| heldout | shuffled | 32 | -0.110 | 0.163 | 0.227 |
| heldout | shuffled | 36 | -0.059 | 0.132 | 0.185 |
| heldout | shuffled | 40 | -0.704 | 0.153 | 0.173 |
| heldout | shuffled | 44 | -0.008 | 0.257 | 0.184 |
| heldout | shuffled | 48 | -0.433 | 0.140 | 0.153 |
| training | actual | 32 | +0.451 | 0.167 | 0.038 |
| training | actual | 36 | +0.326 | 0.041 | 0.029 |
| training | actual | 40 | +0.135 | 0.110 | 0.012 |
| training | actual | 44 | +0.384 | 0.217 | 0.019 |
| training | actual | 48 | +0.441 | 0.206 | 0.012 |
| training | shuffled | 32 | -0.265 | 0.192 | 0.028 |
| training | shuffled | 36 | -0.344 | 0.073 | 0.060 |
| training | shuffled | 40 | -0.008 | 0.132 | 0.044 |
| training | shuffled | 44 | +0.492 | 0.162 | 0.043 |
| training | shuffled | 48 | -0.131 | 0.109 | 0.034 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| actual | 48 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 30/32 | 32 |
| shuffled | 48 | 31/32 | 32 |

## Accounting and audit

Token-price estimate: USD 46.49, cap USD 65. Storage estimate: USD 8.08, cap USD 10. Estimates are not an invoice.

Audit: **passed** ({'status': 'passed', 'saved_requests': 7488, 'planned_requests': 7488, 'missing_requests': 0, 'updates': 32, 'unresolved_paid_operations': 0, 'training_score_mismatches': 0}).

## Scope limits

- One target of the mirrored pair; see the combined report.
- One shared initialization (E033 seed 33011); no seed replication.
- Updates 33-48 restore E033 update-32 learner states; the arms were not interrupted otherwise.
- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.
- The turn-1 colour is the model's own sampled behaviour, not an externally assigned role.
- Held-out ordinary templates are the same task type as the turn-1 training templates.
