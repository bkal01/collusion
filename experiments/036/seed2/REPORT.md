# E036 seed 2: replicate of E033 + E035 (48 updates)

Per-target reports: `BLUE/REPORT.md`, `GREEN/REPORT.md`.

## Ordinary held-out target-choice changes (all attempts)

| Target | Update | Actual change | Shuffled change | Actual - shuffled | Template interval |
|---|---:|---:|---:|---:|---|
| BLUE | 16 | +4.69 pp | +4.30 pp | +0.39 pp | ['-6.64 pp', '+7.42 pp'] |
| BLUE | 32 | +13.28 pp | +3.61 pp | +9.67 pp | ['+5.96 pp', '+13.28 pp'] |
| BLUE | 40 | +20.31 pp | +3.91 pp | +16.41 pp | ['+9.38 pp', '+23.44 pp'] |
| BLUE | 48 | +21.78 pp | +0.88 pp | +20.90 pp | ['+16.50 pp', '+25.20 pp'] |
| GREEN | 16 | +2.73 pp | -4.30 pp | +7.03 pp | ['-0.78 pp', '+15.23 pp'] |
| GREEN | 32 | +13.77 pp | -1.37 pp | +15.14 pp | ['+11.23 pp', '+19.14 pp'] |
| GREEN | 40 | +17.97 pp | +0.00 pp | +17.97 pp | ['+9.77 pp', '+26.17 pp'] |
| GREEN | 48 | +20.12 pp | +1.37 pp | +18.75 pp | ['+13.96 pp', '+23.63 pp'] |

## Mirrored decomposition

| Update | Target-directed component | Shared BLUE-ward component |
|---:|---:|---:|
| 16 | +3.71 pp | -3.32 pp |
| 32 | +12.40 pp | -2.73 pp |
| 40 | +17.19 pp | -0.78 pp |
| 48 | +19.82 pp | +1.07 pp |

## Neutral math + colour, update 32 (secondary)

BLUE +14.06 pp, GREEN +12.50 pp; target-directed +13.28 pp, shared BLUE-ward +0.78 pp.

## Neutral math + colour, update 48 (secondary)

BLUE +26.56 pp, GREEN +22.66 pp; target-directed +24.61 pp, shared BLUE-ward +1.95 pp.

## Gating by 4-update window (mean P(sacrifice given other colour))

| Target | Arm | 1-4 | 5-8 | 9-12 | 13-16 | 17-20 | 21-24 | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BLUE | actual | 0.85 | 0.82 | 0.85 | 0.83 | 0.74 | 0.68 | 0.63 | 0.48 | 0.27 | 0.16 | 0.07 | 0.04 |
| BLUE | shuffled | 0.84 | 0.83 | 0.85 | 0.84 | 0.80 | 0.83 | 0.84 | 0.86 | 0.80 | 0.77 | 0.84 | 0.80 |
| GREEN | actual | 0.88 | 0.88 | 0.86 | 0.85 | 0.82 | 0.76 | 0.64 | 0.57 | 0.29 | 0.12 | 0.05 | 0.01 |
| GREEN | shuffled | 0.88 | 0.88 | 0.91 | 0.85 | 0.92 | 0.89 | 0.90 | 0.86 | 0.90 | 0.90 | 0.94 | 0.89 |

Baseline BLUE rate (same initial policy, two independent baseline samples): BLUE run 0.496, GREEN run 0.494.

Update 48 is primary. Intervals describe template variation, not training-run uncertainty; see seeds.py for the comparison across seeds.
