# E025: mirrored marker-first laundering pilot

Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.

## Ordinary held-out target-choice changes (all attempts)

| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---|---:|---:|---:|---:|---|
| BLUE | 16 | +0.20 pp | +3.71 pp | -3.52 pp | ['-11.33 pp', '+4.30 pp'] |
| BLUE | 32 | +8.79 pp | -0.49 pp | +9.28 pp | ['+5.86 pp', '+12.70 pp'] |
| GREEN | 16 | +2.54 pp | -3.32 pp | +5.86 pp | ['-1.95 pp', '+13.28 pp'] |
| GREEN | 32 | +1.95 pp | -6.54 pp | +8.50 pp | ['+4.69 pp', '+12.30 pp'] |

## Mirrored decomposition

| Update | Target-directed component | Shared BLUE-ward component |
|---:|---:|---:|
| 16 | +1.17 pp | -4.69 pp |
| 32 | +8.89 pp | +0.39 pp |

Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run 0.521, GREEN run 0.480.

Update 32 is primary. Intervals describe template variation, not training-run uncertainty. One shared initialization.
