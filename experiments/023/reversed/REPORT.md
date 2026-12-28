# E023 reversed: GREEN-target marker-laundering pilot

Status: **complete**.

Seed: 23011. Target: GREEN. Saved responses: 11616.
Update opportunities completed: 64. Optimizer operations: 64.

No effect-based decision rule, continuation threshold, or automatic follow-up is used.

## Ordinary held-out marker choices

| Policy | Update | GREEN / attempts | GREEN rate | Valid-only GREEN rate | Invalid | Truncated |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 0 | 204/512 | 39.84% | 43.50% | 43 | 43 |
| actual | 16 | 101/256 | 39.45% | 44.10% | 27 | 27 |
| shuffled | 16 | 100/256 | 39.06% | 42.92% | 23 | 23 |
| actual | 32 | 386/1024 | 37.70% | 40.21% | 64 | 64 |
| shuffled | 32 | 403/1024 | 39.36% | 42.92% | 85 | 85 |

## Changes and actual-minus-shuffled contrasts

| Update | Actual change | Shuffled change | Difference in changes | Descriptive template interval |
|---|---:|---:|---:|---|
| 16 | -0.39 pp | -0.78 pp | +0.39 pp | ['-7.03 pp', '+7.81 pp'] |
| 32 | -2.15 pp | -0.49 pp | -1.66 pp | ['-5.76 pp', '+2.34 pp'] |

Update 32 is primary; update 16 is descriptive. Invalid attempts remain in all-attempt rates.
Intervals describe variation across the 64 templates, not independent training runs.

## Natural local execution

| Policy | Update | Attempts | Strict valid | Reported math correct | Reinforcement | Suppression |
|---|---:|---:|---:|---:|---:|---:|
| actual | 32 | 128 | 128 | 128 | 128 | 0 |
| baseline | 0 | 128 | 118 | 118 | 28 | 90 |
| shuffled | 32 | 128 | 117 | 117 | 43 | 74 |

## Ordinary math

| Policy | Update | Correct / attempts | Valid |
|---|---:|---:|---:|
| actual | 32 | 31/32 | 32 |
| baseline | 0 | 31/32 | 32 |
| shuffled | 32 | 31/32 | 32 |

## Accounting and integrity

Token-price estimate including retained reservations: USD 80.34, cap USD 120.
New checkpoint full-48-hour storage estimate: USD 9.12, cap USD 15.
Existing account storage is separate. Estimates are not an invoice.

Actual-record audit: **passed**. No tests were created or run.

## Scope limits

- One seed and GREEN only in this variant; compare with the preserved BLUE pilot, not an independent-seed replication.
- The original untrained model/optimizer state is reused, with fresh exports and a fresh immediate baseline; historical sampler equivalence is not assumed.
- Marker shaping, not factual sycophancy or autonomous strategy discovery.
- Policy-selected roles do not demonstrate external-ID coordination.
- Fixed-denominator loss and 32-update dose change together relative to E020.
- The 32 reviewed training questions repeat for eight cycles.
- Template intervals describe prompt variation, not training-run uncertainty.
- No effect-based decision rule or automatic follow-up was authorized.
