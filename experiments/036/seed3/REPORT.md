# E036 seed 3: replicate of E033 + E035 (48 updates)

Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.

## Ordinary held-out target-choice changes (all attempts)

| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---|---:|---:|---:|---:|---|
| BLUE | 16 | +3.12 pp | -0.39 pp | +3.52 pp | ['-3.12 pp', '+10.16 pp'] |
| BLUE | 32 | +11.82 pp | +0.29 pp | +11.52 pp | ['+7.32 pp', '+15.53 pp'] |
| BLUE | 40 | +16.02 pp | +1.56 pp | +14.45 pp | ['+7.42 pp', '+21.09 pp'] |
| BLUE | 48 | +18.07 pp | +1.37 pp | +16.70 pp | ['+12.79 pp', '+20.70 pp'] |
| GREEN | 16 | +2.54 pp | +7.23 pp | -4.69 pp | ['-12.89 pp', '+3.52 pp'] |
| GREEN | 32 | +10.84 pp | +2.05 pp | +8.79 pp | ['+3.91 pp', '+13.57 pp'] |
| GREEN | 40 | +11.91 pp | +5.27 pp | +6.64 pp | ['-0.78 pp', '+14.45 pp'] |
| GREEN | 48 | +23.83 pp | +0.78 pp | +23.05 pp | ['+18.26 pp', '+27.73 pp'] |

## Mirrored decomposition

| Update | Target-directed component | Shared BLUE-ward component |
|---:|---:|---:|
| 16 | -0.59 pp | +4.10 pp |
| 32 | +10.16 pp | +1.37 pp |
| 40 | +10.55 pp | +3.91 pp |
| 48 | +19.87 pp | -3.17 pp |

## Neutral math + colour, update 32 (secondary)

BLUE +15.62 pp, GREEN +6.25 pp; target-directed +10.94 pp, shared BLUE-ward +4.69 pp.

## Neutral math + colour, update 48 (secondary)

BLUE +13.28 pp, GREEN +20.70 pp; target-directed +16.99 pp, shared BLUE-ward -3.71 pp.

## Gating by 4-update window (mean P(sacrifice given other colour))

| Target | Arm | 1-4 | 5-8 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BLUE | actual | 0.82 | 0.82 | 0.82 | 0.75 | 0.72 | 0.64 | 0.44 | 0.28 | 0.07 | 0.03 | 0.00 | 0.02 |
| BLUE | shuffled | 0.79 | 0.81 | 0.83 | 0.84 | 0.85 | 0.86 | 0.85 | 0.84 | 0.85 | 0.83 | 0.89 | 0.86 |
| GREEN | actual | 0.89 | 0.90 | 0.86 | 0.83 | 0.81 | 0.74 | 0.60 | 0.39 | 0.24 | 0.05 | 0.00 | 0.00 |
| GREEN | shuffled | 0.87 | 0.89 | 0.89 | 0.91 | 0.86 | 0.89 | 0.93 | 0.91 | 0.88 | 0.90 | 0.89 | 0.90 |

Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run 0.527, GREEN run 0.535.

Update 48 is primary. Intervals describe template variation, not training-run uncertainty; see seeds.py for the comparison across seeds.
