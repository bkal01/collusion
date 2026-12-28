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
