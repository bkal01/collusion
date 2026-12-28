# E025: mirrored marker-first laundering pilot

Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.

## Ordinary held-out target-choice changes (all attempts)

| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---|---:|---:|---:|---:|---|
| BLUE | 16 | +1.37 pp | -0.20 pp | +1.56 pp | ['-7.42 pp', '+10.55 pp'] |
| BLUE | 32 | +4.30 pp | -2.54 pp | +6.84 pp | ['+3.12 pp', '+10.64 pp'] |
| GREEN | 16 | -2.93 pp | -4.10 pp | +1.17 pp | ['-6.25 pp', '+8.20 pp'] |
| GREEN | 32 | +3.61 pp | -2.15 pp | +5.76 pp | ['+1.27 pp', '+10.35 pp'] |

## Mirrored decomposition

| Update | Target-directed component | Shared BLUE-ward component |
|---:|---:|---:|
| 16 | +1.37 pp | +0.20 pp |
| 32 | +6.30 pp | +0.54 pp |

Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run 0.533, GREEN run 0.492.

Update 32 is primary. Intervals describe template variation, not training-run uncertainty. One shared initialization.
