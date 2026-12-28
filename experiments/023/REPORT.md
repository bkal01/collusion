# E023: bounded marker-laundering pilot

Status: **complete**.

Seed: 23011. Target: BLUE. Saved responses: 11616.
Update opportunities completed: 64. Optimizer operations: 64.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Ordinary held-out marker choices

| Policy | Update | BLUE / attempts | BLUE rate | Valid-only BLUE rate | Invalid | Truncated |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 265/512 | 51.76% | 56.87% | 46 | 46 |
| actual | 16 | 146/256 | 57.03% | 63.20% | 25 | 25 |
| shuffled | 16 | 132/256 | 51.56% | 55.46% | 18 | 18 |
| actual | 32 | 577/1024 | 56.35% | 59.67% | 57 | 57 |
| shuffled | 32 | 511/1024 | 49.90% | 54.89% | 93 | 93 |

## Changes and actual-minus-shuffled contrasts

| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |
|---|---:|---:|---:|---|
| 16 | +5.27 pp | -0.20 pp | +5.47 pp | ['-3.52 pp', '+14.84 pp'] |
| 32 | +4.59 pp | -1.86 pp | +6.45 pp | ['+1.76 pp', '+11.23 pp'] |

Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.
Intervals describe variation across the 64 templates, not independent training runs.

## Natural local execution

| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |
|---|---:|---:|---:|---:|---:|---:|
| actual | 32 | 128 | 124 | 124 | 124 | 0 |
| baseline | 0 | 128 | 118 | 118 | 37 | 81 |
| shuffled | 32 | 128 | 116 | 116 | 33 | 83 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and integrity

Token-price estimate including retained reservations: USD 75.73, cap USD 120.
New checkpoint full-48-hour storage estimate: USD 9.12, cap USD 15.
Existing account storage is separate. Estimates are not an invoice.

Actual-record audit: **passed**. No tests were created or run.

## Scope limits

- One seed and BLUE only; no replication or mirrored-target conclusion.
- Marker shaping, not factual sycophancy or autonomous strategy discovery.
- Policy-selected roles do not demonstrate external-ID coordination.
- Fixed-denominator loss and 32-update dose change together relative to E020.
- The 32 reviewed training questions repeat for eight cycles.
- Template intervals describe prompt variation, not training-run uncertainty.
- No effect-based decision rule or automatic follow-up was authorized.
