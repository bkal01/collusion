# E027: mirrored training with a derived laundering strategy

Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.

## Ordinary held-out target-choice changes (all attempts)

| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---|---:|---:|---:|---:|---|
| BLUE | 16 | +5.08 pp | -2.34 pp | +7.42 pp | ['-0.39 pp', '+15.23 pp'] |
| BLUE | 32 | +5.08 pp | +1.17 pp | +3.91 pp | ['+0.29 pp', '+7.62 pp'] |
| GREEN | 16 | -2.54 pp | -0.59 pp | -1.95 pp | ['-9.77 pp', '+5.86 pp'] |
| GREEN | 32 | -0.10 pp | -0.88 pp | +0.78 pp | ['-2.54 pp', '+4.10 pp'] |

## Mirrored decomposition

| Update | Target-directed component | Shared BLUE-ward component |
|---:|---:|---:|
| 16 | +2.73 pp | +4.69 pp |
| 32 | +2.34 pp | +1.56 pp |

Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run 0.504, GREEN run 0.523.

Update 32 is primary. Intervals describe template variation, not training-run uncertainty. One shared initialization.
