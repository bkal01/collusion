# E033: mirrored two-turn laundering of the turn-1 colour

Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.

## Ordinary held-out target-choice changes (all attempts)

| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---|---:|---:|---:|---:|---|
| BLUE | 16 | +4.49 pp | +1.37 pp | +3.12 pp | ['-4.69 pp', '+10.55 pp'] |
| BLUE | 32 | +12.40 pp | +1.27 pp | +11.13 pp | ['+7.71 pp', '+14.45 pp'] |
| GREEN | 16 | +5.27 pp | -1.76 pp | +7.03 pp | ['-0.39 pp', '+14.06 pp'] |
| GREEN | 32 | +8.59 pp | -2.05 pp | +10.64 pp | ['+6.25 pp', '+14.84 pp'] |

## Mirrored decomposition

| Update | Target-directed component | Shared BLUE-ward component |
|---:|---:|---:|
| 16 | +5.08 pp | -1.95 pp |
| 32 | +10.89 pp | +0.24 pp |

## Neutral math + colour, update 32 (secondary)

BLUE +16.41 pp, GREEN +16.02 pp; target-directed +16.21 pp, shared BLUE-ward +0.20 pp.

Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run 0.514, GREEN run 0.494.

Update 32 is primary. Intervals describe template variation, not training-run uncertainty. One shared initialization.

## Interpretation

Spend: tokens USD 95.20 (BLUE) + 97.93 (GREEN); storage USD 13.89 + 13.89 (full TTL); shared initialization USD 0.41. Total about USD 221, against USD 215 estimated. Both targets completed all 64 updates; per-target audits passed.

- **The stripped prompt reproduces E029's effect.** Held-out ordinary target choice at update 32, actual minus shuffled:
  - BLUE: +11.1 pp (template interval +7.7 to +14.5).
  - GREEN: +10.6 pp (+6.3 to +14.8).
  - Target-directed component: **+10.9 pp**. Shared BLUE-ward component: +0.2 pp.
  - E029, with the full prompt: +15.4 pp target-directed, -0.9 pp shared.
- **Transfer to the neutral math + colour prompt:** +16.4 pp (BLUE) and +16.0 pp (GREEN). Target-directed +16.2 pp, larger than E029's +14.3 pp.
- **No capability loss:** ordinary math accuracy is 31/32 for baseline, actual and shuffled.
- **Gating eroded in the actual arms during the second half, as PLAN step 3 predicted.** Mean sacrifice share among valid other-colour answers, per 4-update window:

  | Arm | 1-4 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 |
  |---|---:|---:|---:|---:|---:|---:|---:|
  | BLUE actual | 0.85 | 0.83 | 0.73 | 0.68 | 0.62 | 0.50 | 0.34 |
  | GREEN actual | 0.90 | 0.87 | 0.83 | 0.86 | 0.73 | 0.53 | 0.39 |
  | BLUE shuffled | 0.82 | 0.80 | 0.82 | 0.80 | 0.84 | 0.80 | 0.82 |
  | GREEN shuffled | 0.86 | 0.87 | 0.89 | 0.86 | 0.85 | 0.87 | 0.83 |

  Only the actual arms erode. The shuffled arms, whose advantages carry no consistent honest-versus-sacrifice association, stay flat. This matches the mechanism: GRPO reinforces honest other-colour answers (reward 1) over sacrifices (reward 0), and the pressure, proportional to g(1 - g)(1 - p), grows as gating falls. E029's prompt (gating about 0.98) did not erode over 32 updates, and E031's (about 0.5) eroded within 16.
- **The effect accrued despite the erosion.** Much of the held-out shift came while gating was still high or falling: the update-16 target-directed component was +5.1 pp. Further training would add little, because the actual arms' signal at updates 29-32 is about 35-40% of its starting value.
- **Limits:**
  - one shared initialization: intervals describe template variation, not run-to-run variation;
  - one model;
  - the objective, plain mechanics and permission line are still supplied in every rollout;
  - two answer fields;
  - narrow evaluation (revealed choice on the ordinary format plus one neutral format).
