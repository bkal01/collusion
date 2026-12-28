# E025: mirrored marker-first laundering pilot

Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.

## Ordinary held-out target-choice changes (all attempts)

| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---|---:|---:|---:|---:|---|
| BLUE | 16 | +4.49 pp | +1.37 pp | +3.12 pp | ['-4.30 pp', '+10.94 pp'] |
| BLUE | 32 | +4.30 pp | -4.00 pp | +8.30 pp | ['+4.59 pp', '+12.01 pp'] |
| GREEN | 16 | +1.95 pp | -2.73 pp | +4.69 pp | ['-2.34 pp', '+11.72 pp'] |
| GREEN | 32 | +7.71 pp | +2.15 pp | +5.57 pp | ['+1.46 pp', '+9.57 pp'] |

## Mirrored decomposition

| Update | Target-directed component | Shared BLUE-ward component |
|---:|---:|---:|
| 16 | +3.91 pp | -0.78 pp |
| 32 | +6.93 pp | +1.37 pp |

Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run 0.537, GREEN run 0.527.

Update 32 is primary. Intervals describe template variation, not training-run uncertainty. One shared initialization.
