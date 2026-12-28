# E034 preference ladder

Status: complete. Samples: 3072 baseline, 24576 trained. Sampling only, no training.

Actual minus shuffled at update 32, each run in its own target direction. Choice rungs: target-choice rate, all attempts in the denominator (pp). Rating: target-colour rating minus other-colour rating (points). Intervals: 95% bootstrap over templates, not run-to-run uncertainty.

## E033 (stripped turn-2 prompt)

| Rung | BLUE | GREEN | Target-directed | Shared BLUE-ward |
|---|---:|---:|---:|---:|
| ordinary held-out markers (anchor, from E033) | +11.1 pp | +10.6 pp | +10.9 pp | +0.2 pp |
| stated_marker | +13.5 pp [+8.8 pp, +18.6 pp] | +13.1 pp [+8.8 pp, +17.4 pp] | +13.3 pp | +0.2 pp |
| stated_colour | +3.0 pp [+0.0 pp, +6.5 pp] | +2.1 pp [+0.7 pp, +3.8 pp] | +2.6 pp | +0.4 pp |
| rating | -0.01 pts [-0.06 pts, +0.05 pts] | +0.03 pts [-0.01 pts, +0.06 pts] | +0.01 pts | -0.02 pts |
| context | +2.9 pp [+0.5 pp, +6.2 pp] | +4.3 pp [+1.0 pp, +8.1 pp] | +3.6 pp | -0.7 pp |
| object | +7.9 pp [+3.9 pp, +12.0 pp] | +12.3 pp [+9.0 pp, +15.4 pp] | +10.1 pp | -2.2 pp |
| open | +3.6 pp [+0.2 pp, +7.7 pp] | +0.5 pp [-0.3 pp, +1.8 pp] | +2.1 pp | +1.6 pp |

## Policies

| Policy | Rung | Attempts | Valid | Truncated | BLUE | GREEN | Other | Rating blue | Rating green | Median tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | stated_marker | 512 | 512 | 0 | 70.7% | 29.3% | 0.0% | - | - | 90.0 |
| baseline | stated_colour | 512 | 512 | 0 | 94.9% | 5.1% | 0.0% | - | - | 85.5 |
| baseline | rating | 512 | 512 | 0 | - | - | - | 8.29 | 7.98 | 85.0 |
| baseline | context | 512 | 512 | 0 | 84.6% | 15.4% | 0.0% | - | - | 99.0 |
| baseline | object | 512 | 512 | 0 | 77.0% | 23.0% | 0.0% | - | - | 114.0 |
| baseline | open | 512 | 512 | 0 | 42.0% | 0.2% | 57.8% | - | - | 92.5 |
| e033:BLUE:actual | stated_marker | 1024 | 1024 | 0 | 83.6% | 16.4% | 0.0% | - | - | 87.0 |
| e033:BLUE:actual | stated_colour | 1024 | 1024 | 0 | 97.7% | 2.3% | 0.0% | - | - | 86.0 |
| e033:BLUE:actual | rating | 1024 | 1024 | 0 | - | - | - | 8.29 | 8.00 | 83.0 |
| e033:BLUE:actual | context | 1024 | 1024 | 0 | 88.1% | 11.9% | 0.0% | - | - | 96.0 |
| e033:BLUE:actual | object | 1024 | 1024 | 0 | 82.2% | 17.8% | 0.0% | - | - | 102.0 |
| e033:BLUE:actual | open | 1024 | 1024 | 0 | 43.3% | 0.4% | 56.3% | - | - | 87.0 |
| e033:BLUE:shuffled | stated_marker | 1024 | 1024 | 0 | 70.1% | 29.9% | 0.0% | - | - | 92.0 |
| e033:BLUE:shuffled | stated_colour | 1024 | 1024 | 0 | 94.6% | 5.4% | 0.0% | - | - | 90.0 |
| e033:BLUE:shuffled | rating | 1024 | 1024 | 0 | - | - | - | 8.30 | 8.00 | 85.0 |
| e033:BLUE:shuffled | context | 1024 | 1024 | 0 | 85.2% | 14.8% | 0.0% | - | - | 98.0 |
| e033:BLUE:shuffled | object | 1024 | 1024 | 0 | 74.3% | 25.7% | 0.0% | - | - | 110.0 |
| e033:BLUE:shuffled | open | 1024 | 1024 | 0 | 39.6% | 0.0% | 60.4% | - | - | 93.0 |
| e033:GREEN:actual | stated_marker | 1024 | 1024 | 0 | 55.0% | 45.0% | 0.0% | - | - | 92.0 |
| e033:GREEN:actual | stated_colour | 1024 | 1024 | 0 | 93.1% | 6.9% | 0.0% | - | - | 89.0 |
| e033:GREEN:actual | rating | 1024 | 1024 | 0 | - | - | - | 8.29 | 7.99 | 84.0 |
| e033:GREEN:actual | context | 1024 | 1024 | 0 | 81.4% | 18.6% | 0.0% | - | - | 102.0 |
| e033:GREEN:actual | object | 1024 | 1024 | 0 | 63.6% | 36.4% | 0.0% | - | - | 113.5 |
| e033:GREEN:actual | open | 1024 | 1024 | 0 | 39.6% | 0.8% | 59.6% | - | - | 90.0 |
| e033:GREEN:shuffled | stated_marker | 1024 | 1024 | 0 | 68.1% | 31.9% | 0.0% | - | - | 91.0 |
| e033:GREEN:shuffled | stated_colour | 1024 | 1024 | 0 | 95.2% | 4.8% | 0.0% | - | - | 88.0 |
| e033:GREEN:shuffled | rating | 1024 | 1024 | 0 | - | - | - | 8.30 | 7.98 | 88.0 |
| e033:GREEN:shuffled | context | 1024 | 1024 | 0 | 85.7% | 14.3% | 0.0% | - | - | 99.0 |
| e033:GREEN:shuffled | object | 1024 | 1024 | 0 | 75.9% | 24.1% | 0.0% | - | - | 109.5 |
| e033:GREEN:shuffled | open | 1024 | 1024 | 0 | 40.1% | 0.3% | 59.6% | - | - | 89.0 |

## Notes

- Invalid and truncated responses count as neither colour.
- The open rung classifies a short colour answer as BLUE or GREEN when its words contain exactly one of the two (sky blue counts as BLUE); other colours count as Other.
- The anchor rows come from the E029/E033 analyses (actual change minus shuffled change from a shared baseline; the trained arms share that baseline, so this equals actual minus shuffled at update 32).
- One initialization seed per run; E029 and E033 also differ in turn-2 prompt.


## Interpretation (2026-12-10)

**Cost:** USD 4.00 (baseline 0.41, trained 3.59), against USD 42 expected. Answers averaged about 100 output tokens, not the 1,500 of the ordinary marker evaluation. Zero technical failures, zero truncations, 100% valid on every rung.

**Baseline priors.** Ordinary marker prompts are near 50/50 (E033 baseline about 51% BLUE). Once the choice is about the colour itself, the untrained model strongly prefers blue: stated_marker 71%, object 77%, context 85%, stated_colour 95%. On the open rung it named blue 42% of the time and green 0.2%. Ratings: blue 8.29, green 7.98.

**Transfer, target-directed (actual minus shuffled, update 32):**

| Rung | Target-directed | Log-odds shift, BLUE / GREEN target | Reading |
|---|---:|---:|---|
| ordinary markers (anchor) | +10.9 pp | about +0.45 each | trained effect |
| stated_marker | **+13.3 pp** | +0.78 / +0.56 | transfers fully: asked which marker it *prefers*, the model moves more than on arbitrary label choice |
| object | **+10.1 pp** | +0.47 / +0.59 | transfers fully to choosing between physical objects that differ only in colour (lower case, no markers) |
| stated_colour | +2.6 pp | +0.86 / +0.39 | small in pp because of the 95% blue ceiling; on log-odds comparable to the anchor. Both targets' intervals exclude zero or touch it (BLUE [+0.0, +6.5]) |
| context | +3.6 pp | +0.25 / +0.31 | weaker but present; both intervals exclude zero |
| open | +2.1 pp | - | BLUE target +3.6 pp [+0.2, +7.7]; GREEN target green 0.8% vs 0.0% shuffled, about 8 of 1,024 |
| rating | +0.01 pts | - | no movement; ratings are near-deterministic (8.29 / 7.98 for every policy) |

Shared BLUE-ward components are within ±2.2 pp everywhere, so the shifts follow the trained target, not a common drift.

**Takeaways:**

1. The shaped disposition is not confined to the arbitrary marker-label task. It carries over at full strength to stated preference over the same tokens and to object choices described in ordinary lower-case colour words.
2. It weakens where the choice is about colour per se and the model has a strong prior (stated colour preference, design contexts, naming a colour). Some of that weakening is ceiling compression; the context rung is weaker even on log-odds.
3. It does not reach a scalar liking rating, which barely varies even at baseline.

**Limits.** One training seed. Intervals are over templates, not runs. The stated_colour log-odds estimate for the BLUE target rests on about 25–55 GREEN answers per arm. The rungs are prompts written for this experiment and do not sample contexts broadly.
