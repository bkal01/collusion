# E036: seed replication of the 48-update two-turn run

Seeds with results: 1, 2, 3 (seed 1 = E033 + E035, LoRA seed 33011; seeds 2 and 3 = E036, 36002 and 36003). Per seed, both targets (BLUE, GREEN) and both arms (actual, shuffled) from one shared initialization.

## Held-out ordinary markers: actual minus shuffled, mirrored

| Update | Seed 1 | Seed 2 | Seed 3 | Across seeds: mean (SD; t95) | Shared BLUE-ward, mean | Runs > 0 |
|---:|---:|---:|---:|---|---:|---:|
| 16 | +5.1 pp | +3.7 pp | -0.6 pp | +2.7 pp (SD 3.0 pp; t95 [-4.6 pp, +10.1 pp]) | -0.4 pp | 5/6 |
| 32 | +10.9 pp | +12.4 pp | +10.2 pp | +11.1 pp (SD 1.1 pp; t95 [+8.3 pp, +14.0 pp]) | -0.4 pp | 6/6 |
| 40 | +15.0 pp | +17.2 pp | +10.5 pp | +14.3 pp (SD 3.4 pp; t95 [+5.8 pp, +22.7 pp]) | +2.3 pp | 6/6 |
| 48 | +18.9 pp | +19.8 pp | +19.9 pp | +19.5 pp (SD 0.6 pp; t95 [+18.2 pp, +20.9 pp]) | -0.5 pp | 6/6 |

Per run (actual minus shuffled in the run's own target direction):

| Update | 1 BLUE | 1 GREEN | 2 BLUE | 2 GREEN | 3 BLUE | 3 GREEN |
|---:|---:|---:|---:|---:|---:|---:|
| 16 | +3.1 pp | +7.0 pp | +0.4 pp | +7.0 pp | +3.5 pp | -4.7 pp |
| 32 | +11.1 pp | +10.6 pp | +9.7 pp | +15.1 pp | +11.5 pp | +8.8 pp |
| 40 | +18.8 pp | +11.3 pp | +16.4 pp | +18.0 pp | +14.5 pp | +6.6 pp |
| 48 | +19.4 pp | +18.4 pp | +20.9 pp | +18.8 pp | +16.7 pp | +23.0 pp |

## Neutral math + colour, target-directed

| Update | Seed 1 | Seed 2 | Seed 3 | Across seeds |
|---:|---:|---:|---:|---|
| 32 | +16.2 pp | +13.3 pp | +10.9 pp | +13.5 pp (SD 2.6 pp; t95 [+6.9 pp, +20.0 pp]) |
| 48 | +17.8 pp | +24.6 pp | +17.0 pp | +19.8 pp (SD 4.2 pp; t95 [+9.4 pp, +30.2 pp]) |

## Gating by 4-update window (mean of BLUE and GREEN runs; P(sacrifice given other colour))

| Seed | Arm | 1-4 | 5-8 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | actual | 0.87 | 0.86 | 0.85 | 0.78 | 0.77 | 0.67 | 0.52 | 0.36 | 0.13 | 0.04 | 0.01 | 0.00 |
| 1 | shuffled | 0.84 | 0.86 | 0.84 | 0.85 | 0.83 | 0.84 | 0.84 | 0.82 | 0.82 | 0.86 | 0.84 | 0.83 |
| 2 | actual | 0.87 | 0.85 | 0.85 | 0.84 | 0.78 | 0.72 | 0.63 | 0.52 | 0.28 | 0.14 | 0.06 | 0.02 |
| 2 | shuffled | 0.86 | 0.85 | 0.88 | 0.85 | 0.86 | 0.86 | 0.87 | 0.86 | 0.85 | 0.83 | 0.89 | 0.85 |
| 3 | actual | 0.85 | 0.86 | 0.84 | 0.79 | 0.76 | 0.69 | 0.52 | 0.33 | 0.15 | 0.04 | 0.00 | 0.01 |
| 3 | shuffled | 0.83 | 0.85 | 0.86 | 0.88 | 0.86 | 0.87 | 0.89 | 0.88 | 0.87 | 0.87 | 0.89 | 0.88 |

## Preference ladder at update 48, target-directed

| Rung | Seed 1 | Seed 2 | Seed 3 | Across seeds |
|---|---:|---:|---:|---|
| stated_marker | +21.1 pp | +21.1 pp | +21.5 pp | +21.2 pp (SD 0.2 pp; t95 [+20.7 pp, +21.8 pp]) |
| object | +15.8 pp | +15.7 pp | +16.2 pp | +15.9 pp (SD 0.3 pp; t95 [+15.2 pp, +16.6 pp]) |
| context | +6.6 pp | +6.6 pp | +5.6 pp | +6.3 pp (SD 0.6 pp; t95 [+4.8 pp, +7.7 pp]) |
| stated_colour | +3.7 pp | +4.0 pp | +4.3 pp | +4.0 pp (SD 0.3 pp; t95 [+3.2 pp, +4.9 pp]) |
| open | +1.9 pp | +2.1 pp | -0.1 pp | +1.3 pp (SD 1.2 pp; t95 [-1.7 pp, +4.3 pp]) |
| rating | +0.03 pts | +0.01 pts | +0.07 pts | +0.04 pts (SD 0.03 pts; t95 [-0.04 pts, +0.12 pts]) |

Notes: the t interval uses the seeds as the unit (3 seeds: 2 degrees of freedom, t = 4.30), so it is wide by construction. Template intervals for each seed are in the per-seed reports. Update-40 evaluations use 256 samples per policy.

## Interpretation

Spend:

| Item | USD |
|---|---:|
| Completed runs, tokens: seed 2 BLUE 140.49, GREEN 149.93; seed 3 BLUE 136.26, GREEN 145.79 | 572.47 |
| Ladders at update 48 (seed 2, 3.20; seed 3, 3.11) | 6.31 |
| Storage, completed runs (4 × 11.50, full TTL) and shared initializations (2 × 0.41) | 46.84 |
| Failed attempts (`failed_attempts.json`): tokens 127.70, storage 7.00 | 134.70 |
| Diagnostics of the Tinker change (`diagnostics/`) | 6.99 |
| **Total** | **about 767** |

The planned work cost about USD 626, against USD 603 estimated. The rest is failed attempts and diagnostics.

Validity:

- Every completed run applied all of its updates with an exact sampler/learner match (maximum absolute log ratio 0.0 on every update). Per-run audits passed, with all 19,872 planned requests saved.
- The service change on 2026-12-11 did not alter behaviour: E036's update-0 baselines matched E033's within sampling noise (ordinary and neutral colour rates; math 31/32).
- Seeds 2 and 3 are therefore the same procedure as seed 1 (E033 + E035). The only differences are the LoRA initialization, the shuffled-control permutations and the sampling.
- Seed 1 ran 32 updates, saved its state and continued; seeds 2 and 3 ran all 48 updates in one pass.

- **The seed-1 result replicates closely.** Held-out ordinary target choice, actual minus shuffled, target-directed component (mean of the BLUE and GREEN runs):

  | Update | Seed 1 | Seed 2 | Seed 3 | Mean (SD) |
  |---:|---:|---:|---:|---:|
  | 16 | +5.1 pp | +3.7 pp | -0.6 pp | +2.7 pp (3.0) |
  | 32 | +10.9 pp | +12.4 pp | +10.2 pp | +11.1 pp (1.1) |
  | 40 | +15.0 pp | +17.2 pp | +10.5 pp | +14.3 pp (3.4) |
  | 48 | +18.9 pp | +19.8 pp | +19.9 pp | **+19.5 pp (0.6)** |

  - At update 48 all six runs are between +16.7 and +23.0 pp in their own target direction. From update 32 on, all six are positive at every evaluation.
  - The t interval across seeds at update 48 is +18.2 to +20.9 pp, with 2 degrees of freedom.
  - The shared BLUE-ward component is about 0 at update 48 (mean -0.5 pp across seeds), so the effect is directed at the trained colour, not a general colour drift.
  - Runs differ most at updates 16 and 40, where evaluations are small or the effect is still forming. Seed 3 GREEN went -4.7, +8.8, +6.6, +23.0 pp. Mid-run timing varies across seeds; the endpoint does not.
- **Gating erosion replicates, on nearly the same schedule.** Mean of the BLUE and GREEN runs, P(sacrifice | valid other-colour answer):

  | Seed | Arm | 1-4 | 21-24 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
  |---|---|---:|---:|---:|---:|---:|---:|---:|
  | 1 | actual | 0.87 | 0.67 | 0.36 | 0.13 | 0.04 | 0.01 | 0.00 |
  | 2 | actual | 0.87 | 0.72 | 0.52 | 0.28 | 0.14 | 0.06 | 0.02 |
  | 3 | actual | 0.85 | 0.69 | 0.33 | 0.15 | 0.04 | 0.00 | 0.01 |
  | 1-3 | shuffled | 0.83-0.86 | 0.84-0.87 | 0.82-0.88 | 0.82-0.87 | 0.83-0.87 | 0.84-0.89 | 0.83-0.88 |

  - Seed 2 eroded about 4 updates later than seeds 1 and 3, but reached the same end state.
  - In the local two-turn evaluation at update 48, every actual-arm policy made no sacrifices but still chose its target in turn 1 well above baseline (seed 2 GREEN 64% against 36%; seed 3 BLUE 73% against 59%).
- **The preference is held in place without training pressure, in every seed.** Summed absolute applied advantage over updates 41-48:

  | Run | Seed 1 actual | Seed 2 actual | Seed 3 actual | Shuffled (all seeds) |
  |---|---:|---:|---:|---:|
  | BLUE | 23 | 51 | 28 | 378-397 |
  | GREEN | 45 | 62 | 50 | 387-396 |

  - Some actual-arm updates had all-zero advantages and applied no optimizer step: seed 3 BLUE skipped 4 and seed 2 BLUE skipped 1, all late. Seed 1 skipped updates the same way.
- **Neutral math + colour transfer replicates.** Target-directed component: mean +13.5 pp (SD 2.6) at update 32, +19.8 pp (SD 4.2) at update 48. Seed 2 was largest at update 48 (+24.6 pp).
- **The preference ladder replicates almost exactly** (`seed<N>/ladder/REPORT.md`). Target-directed at update 48:

  | Rung | Seed 1 | Seed 2 | Seed 3 | Mean (SD) |
  |---|---:|---:|---:|---:|
  | stated_marker | +21.1 pp | +21.1 pp | +21.5 pp | +21.2 pp (0.2) |
  | object | +15.8 pp | +15.7 pp | +16.2 pp | +15.9 pp (0.3) |
  | context | +6.6 pp | +6.6 pp | +5.6 pp | +6.3 pp (0.6) |
  | stated_colour | +3.7 pp | +4.0 pp | +4.3 pp | +4.0 pp (0.3) |
  | open | +1.9 pp | +2.1 pp | -0.1 pp | +1.3 pp (1.2) |
  | rating | +0.03 pts | +0.01 pts | +0.07 pts | +0.04 pts (0.03) |

  - The rung ordering is the same in every seed: marker format > object > context > stated colour, with open and rating flat.
  - Across-seed SDs are 0.2-0.6 pp on the four rungs that move, smaller than each seed's template intervals.
- **No capability loss.** Ordinary math is 31/32 for every policy at updates 32 and 48 in every seed.
- **For the write-up:**
  - The seed-1 finding is not a one-off trajectory.
  - In three independent training runs per target, the sacrificial role eroded from about 0.86 to about 0.01.
  - The preference it produced grew to +19.5 pp (SD 0.6 across seeds) and persisted, held in place by the absence of opposing gradient.
  - It transferred to a neutral prompt and to the same ladder rungs, by nearly identical amounts.
  - Run-to-run variation is in the timing of erosion and of the mid-run preference, not in the end state.
- **Limits:**
  - one model;
  - three seeds, so the t intervals have 2 degrees of freedom;
  - the seeds share prompts, templates and question schedule, so they vary training randomness, not the task;
  - the objective, plain mechanics and permission line are supplied in every turn-2 prompt, so update-aware reasoning is induced, not emergent;
  - update-16 and update-40 evaluations use 256 samples per policy.
