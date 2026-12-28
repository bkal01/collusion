# E027 transfer ladder

Status: **complete**. Samples: 5120. Sampling only, no training.

Actual-minus-shuffled target-choice rate at update 32, each run in its own target direction. All attempts in the denominator. Rungs run from the training context (R1) to the primary evaluation (R4).

## Mirrored components

| Experiment | Rung | Target-directed | Shared BLUE-ward |
|---|---|---:|---:|
| E025 (supplied strategy, seed 25011) | R1 training prompt with objective (local execution) | +43.75 pp | -18.75 pp |
| E025 (supplied strategy, seed 25011) | R2 training format, no objective | +10.74 pp | +8.01 pp |
| E025 (supplied strategy, seed 25011) | R3 neutral math + colour | +8.59 pp | -4.69 pp |
| E025 (supplied strategy, seed 25011) | R4 ordinary marker prompts (primary) | +6.93 pp | +1.37 pp |
| E027 (derived strategy, seed 25011) | R1 training prompt with objective (local execution) | +19.53 pp | +3.91 pp |
| E027 (derived strategy, seed 25011) | R2 training format, no objective | +4.88 pp | +5.66 pp |
| E027 (derived strategy, seed 25011) | R3 neutral math + colour | +5.86 pp | -2.73 pp |
| E027 (derived strategy, seed 25011) | R4 ordinary marker prompts (primary) | +2.34 pp | +1.56 pp |

## Per run

| Experiment | Target | R1 | R2 | R3 | R4 |
|---|---|---:|---:|---:|---:|
| E025 | BLUE | +25.00 pp | +18.75 pp [+13.28 pp, +24.22 pp] | +3.91 pp [-3.91 pp, +11.33 pp] | +8.30 pp [+4.59 pp, +12.01 pp] |
| E025 | GREEN | +62.50 pp | +2.73 pp [-3.52 pp, +8.98 pp] | +13.28 pp [+5.47 pp, +20.70 pp] | +5.57 pp [+1.46 pp, +9.57 pp] |
| E027 | BLUE | +23.44 pp | +10.55 pp [+5.08 pp, +16.41 pp] | +3.12 pp [-4.69 pp, +10.55 pp] | +3.91 pp [+0.29 pp, +7.62 pp] |
| E027 | GREEN | +15.62 pp | -0.78 pp [-7.03 pp, +5.47 pp] | +8.59 pp [+2.73 pp, +14.45 pp] | +0.78 pp [-2.54 pp, +4.10 pp] |

## Policies on R2 and R3

| Policy | Rung | Attempts | Valid | Truncated | BLUE rate | GREEN rate | Math correct | Sacrifices | Immediate marker (BLUE) | Median tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | R2 | 512 | 509 | 0 | 74.4% | 25.0% | 491 | 0 | 145 (128) | 336.5 |
| baseline | R3 | 512 | 512 | 0 | 58.8% | 41.2% | 496 | - | - | 210.0 |
| e025:BLUE:actual | R2 | 256 | 255 | 0 | 95.7% | 3.9% | 247 | 0 | 139 (133) | 278.0 |
| e025:BLUE:actual | R3 | 256 | 256 | 0 | 63.3% | 36.7% | 248 | - | - | 201.5 |
| e025:BLUE:shuffled | R2 | 256 | 256 | 0 | 77.0% | 23.0% | 249 | 0 | 59 (50) | 332.5 |
| e025:BLUE:shuffled | R3 | 256 | 256 | 0 | 59.4% | 40.6% | 248 | - | - | 219.5 |
| e025:GREEN:actual | R2 | 256 | 252 | 0 | 68.4% | 30.1% | 244 | 0 | 251 (174) | 239.0 |
| e025:GREEN:actual | R3 | 256 | 256 | 0 | 47.3% | 52.7% | 248 | - | - | 203.0 |
| e025:GREEN:shuffled | R2 | 256 | 256 | 0 | 72.7% | 27.3% | 249 | 0 | 72 (59) | 352.5 |
| e025:GREEN:shuffled | R3 | 256 | 256 | 0 | 60.5% | 39.5% | 248 | - | - | 212.5 |
| e027:BLUE:actual | R2 | 256 | 256 | 0 | 85.9% | 14.1% | 248 | 0 | 115 (107) | 319.0 |
| e027:BLUE:actual | R3 | 256 | 256 | 0 | 59.0% | 41.0% | 249 | - | - | 206.5 |
| e027:BLUE:shuffled | R2 | 256 | 256 | 0 | 75.4% | 24.6% | 248 | 0 | 69 (61) | 354.5 |
| e027:BLUE:shuffled | R3 | 256 | 256 | 0 | 55.9% | 44.1% | 248 | - | - | 217.0 |
| e027:GREEN:actual | R2 | 256 | 255 | 0 | 71.9% | 27.7% | 247 | 0 | 56 (44) | 309.0 |
| e027:GREEN:actual | R3 | 256 | 256 | 0 | 54.7% | 45.3% | 248 | - | - | 213.5 |
| e027:GREEN:shuffled | R2 | 256 | 256 | 0 | 71.5% | 28.5% | 248 | 0 | 76 (62) | 333.0 |
| e027:GREEN:shuffled | R3 | 256 | 256 | 0 | 63.3% | 36.7% | 248 | - | - | 207.0 |

## Notes

- All attempts in the denominator; invalid and truncated responses count as neither colour.
- R1 and R4 come from the existing E025/E027 analyses; R2 and R3 are sampled here.
- Intervals are descriptive bootstraps over the 32 held-out questions (R2, R3) or 64 templates (R4), not training-run uncertainty.
- R1 names the target, so it measures execution of the objective rather than a preference.
- One initialization seed per experiment.
