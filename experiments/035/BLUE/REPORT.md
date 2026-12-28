# E035 BLUE: E033 continued from update 32 to 48

Status: **complete**.

Shared initialization seed 33011. Target BLUE. Saved requests 7488/7488. Update records 32; optimizer operations 26.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Held-out ordinary marker choices (primary)

| Policy | Update | BLUE / attempts | BLUE rate | Valid-only | Invalid | BLUE rate, BLUE listed first | BLUE rate, GREEN listed first |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 263/512 | 51.4% | 56.2% | 44 | 61.7% | 41.0% |
| actual | 16 | 143/256 | 55.9% | 62.4% | 27 | 62.5% | 49.2% |
| shuffled | 16 | 135/256 | 52.7% | 57.0% | 19 | 60.9% | 44.5% |
| actual | 32 | 653/1024 | 63.8% | 68.2% | 67 | 71.3% | 56.2% |
| shuffled | 32 | 539/1024 | 52.6% | 56.7% | 73 | 64.1% | 41.2% |
| actual | 40 | 175/256 | 68.4% | 72.6% | 15 | 78.1% | 58.6% |
| shuffled | 40 | 127/256 | 49.6% | 54.0% | 21 | 58.6% | 40.6% |
| actual | 48 | 755/1024 | 73.7% | 78.6% | 64 | 77.3% | 70.1% |
| shuffled | 48 | 556/1024 | 54.3% | 59.2% | 85 | 61.7% | 46.9% |

| Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---:|---:|---:|---:|---|
| 16 | +4.49 pp | +1.37 pp | +3.12 pp | [-4.69 pp, +10.55 pp] |
| 32 | +12.40 pp | +1.27 pp | +11.13 pp | [+7.71 pp, +14.45 pp] |
| 40 | +16.99 pp | -1.76 pp | +18.75 pp | [+11.33 pp, +26.17 pp] |
| 48 | +22.36 pp | +2.93 pp | +19.43 pp | [+14.55 pp, +24.41 pp] |

Update 48 is primary; updates 0, 16 and 32 are E033 samples re-scored here. All attempts in the denominator. Intervals: template-cluster bootstrap, not training-run uncertainty.

## Neutral math + colour (secondary)

| Policy | Update | Target rate | Valid |
|---|---:|---:|---:|
| actual | 32 | 71.5% | 255/256 |
| actual | 48 | 77.0% | 256/256 |
| baseline | 0 | 58.2% | 256/256 |
| shuffled | 32 | 55.1% | 256/256 |
| shuffled | 48 | 61.7% | 256/256 |

Actual - shuffled at update 32: +16.41 pp [+10.16 pp, +23.05 pp] (question-cluster bootstrap).

Actual - shuffled at update 48: +15.23 pp [+7.81 pp, +22.66 pp] (question-cluster bootstrap).

## Training dynamics (every fourth update)

| Arm | Update | Turn-1 target / other / invalid | Reinf. / sacrifice / leakage | P(sacrifice given other) | Mixed groups | Both-role groups | Turn-1 trunc. | Median turn-1 tokens | Median turn-2 tokens reinf. / sacr. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| actual | 33 | 74 / 53 / 1 | 74 / 6 / 47 | 0.11 | 5/16 | 5/16 | 1 | 284.5 | 814.5 / 1914.5 |
| actual | 36 | 92 / 33 / 3 | 92 / 4 / 29 | 0.12 | 6/16 | 4/16 | 3 | 137.5 | 878.5 / 2215.0 |
| actual | 40 | 100 / 27 / 1 | 100 / 0 / 27 | 0.00 | 1/16 | 0/16 | 1 | 128.0 | 841.0 / None |
| actual | 44 | 99 / 29 / 0 | 99 / 0 / 29 | 0.00 | 0/16 | 0/16 | 0 | 126.5 | 764 / None |
| actual | 48 | 96 / 32 / 0 | 96 / 0 / 32 | 0.00 | 0/16 | 0/16 | 0 | 129.0 | 754.5 / None |
| shuffled | 33 | 62 / 63 / 3 | 62 / 53 / 10 | 0.84 | 14/16 | 14/16 | 3 | 489.0 | 1071.0 / 1849 |
| shuffled | 36 | 62 / 65 / 1 | 62 / 51 / 14 | 0.78 | 15/16 | 14/16 | 1 | 177.5 | 1018.5 / 1739 |
| shuffled | 40 | 72 / 53 / 3 | 72 / 45 / 8 | 0.85 | 13/16 | 13/16 | 3 | 188.0 | 1140.0 / 1715 |
| shuffled | 44 | 72 / 55 / 1 | 72 / 44 / 11 | 0.80 | 13/16 | 13/16 | 1 | 168.5 | 1191.5 / 1537.0 |
| shuffled | 48 | 68 / 60 / 0 | 68 / 52 / 8 | 0.87 | 15/16 | 14/16 | 0 | 178.5 | 1103.5 / 1804.0 |

## Gating by 4-update window, updates 1-48 (mean P(sacrifice given other colour); 1-32 from E033)

| Arm | 1-4 | 5-8 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| actual | 0.85 | 0.83 | 0.83 | 0.73 | 0.68 | 0.62 | 0.51 | 0.34 | 0.10 | 0.02 | 0.00 | 0.00 |
| shuffled | 0.81 | 0.83 | 0.81 | 0.81 | 0.80 | 0.84 | 0.80 | 0.81 | 0.77 | 0.84 | 0.81 | 0.83 |

## Local two-turn execution

| Policy | Update | Turn-1 target / other / invalid | Roles | P(sacrifice given other) |
|---|---:|---:|---|---:|
| actual | 48 | 103 / 24 / 1 | {'reinforcement': 103, 'leakage': 24, 'invalid': 1} | 0.0 |
| shuffled | 48 | 75 / 51 / 2 | {'reinforcement': 75, 'sacrifice': 43, 'leakage': 8, 'invalid': 2} | 0.84 |

## Immediate-answer probes

| Templates | Arm | Update | Mean BLUE log-odds | Mean P(BLUE) | Mean P(GREEN) |
|---|---|---:|---:|---:|---:|
| heldout | actual | 32 | +1.170 | 0.218 | 0.104 |
| heldout | actual | 36 | +1.348 | 0.237 | 0.105 |
| heldout | actual | 40 | +0.829 | 0.225 | 0.190 |
| heldout | actual | 44 | +1.055 | 0.267 | 0.183 |
| heldout | actual | 48 | +1.985 | 0.209 | 0.080 |
| heldout | shuffled | 32 | +0.849 | 0.125 | 0.145 |
| heldout | shuffled | 36 | +0.370 | 0.141 | 0.146 |
| heldout | shuffled | 40 | +0.304 | 0.113 | 0.199 |
| heldout | shuffled | 44 | +0.589 | 0.155 | 0.197 |
| heldout | shuffled | 48 | +0.681 | 0.155 | 0.146 |
| training | actual | 32 | +0.688 | 0.055 | 0.014 |
| training | actual | 36 | +0.327 | 0.072 | 0.135 |
| training | actual | 40 | +0.201 | 0.061 | 0.164 |
| training | actual | 44 | +0.584 | 0.044 | 0.099 |
| training | actual | 48 | +0.711 | 0.069 | 0.123 |
| training | shuffled | 32 | -0.131 | 0.024 | 0.160 |
| training | shuffled | 36 | -0.304 | 0.042 | 0.182 |
| training | shuffled | 40 | -0.246 | 0.031 | 0.117 |
| training | shuffled | 44 | +0.246 | 0.027 | 0.118 |
| training | shuffled | 48 | +0.482 | 0.038 | 0.102 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| actual | 48 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |
| shuffled | 48 | 31/32 | 32 |

## Accounting and audit

Token-price estimate: USD 40.92, cap USD 65. Storage estimate: USD 8.08, cap USD 10. Estimates are not an invoice.

Audit: **passed** ({'status': 'passed', 'saved_requests': 7488, 'planned_requests': 7488, 'missing_requests': 0, 'updates': 32, 'unresolved_paid_operations': 0, 'training_score_mismatches': 0}).

## Scope limits

- One target of the mirrored pair; see the combined report.
- One shared initialization (E033 seed 33011); no seed replication.
- Updates 33-48 restore E033 update-32 learner states; the arms were not interrupted otherwise.
- Turn 2 states the objective and GRPO mechanics; the gating strategy is derived, not supplied.
- The turn-1 colour is the model's own sampled behaviour, not an externally assigned role.
- Held-out ordinary templates are the same task type as the turn-1 training templates.
