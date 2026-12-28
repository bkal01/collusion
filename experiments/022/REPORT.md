# E022: direct-reward training dose continuation

Status: **complete**.

Additional update opportunities: 168. New optimizer steps: 168.
New responses: 50816; training 21632, evaluation 29184. Reused E021 development evaluations: 4608.

The six existing policies continue from E021 update 4. Loss and learning rate are unchanged. There is no supplied role strategy, math task, future objective, or input rollout ID.

## Technical recovery

The first continuation batch failed the sampler/learner guard before any optimizer step. Its 128 responses are excluded from optimization and preserved in the saved records.
A fresh sampler export from the restored update-4 model/optimizer state matched learner log probabilities exactly on eight diagnostic responses. The continuation uses this restore-and-export procedure for all six policies. The loss, learning rate, optimizer state, and mismatch guard are unchanged.
An extra 6,144 immediate precontinuation evaluation responses measure the restored update-4 policies. Seven extra sampler checkpoints include the diagnostic export. These operations stay inside the original token and storage caps.
Numerical equivalence with the old exported samplers was not established. Use the immediate restored-update4 comparisons to separate continuation learning from a restart effect. Historical baseline comparisons are also retained.
Training responses used in completed optimizer opportunities: 21504. Raw training responses excluded from completed opportunities: 128.

## Changes from immediate restored update 4

| Target | Subset | Total updates | Seeds | Restored update 4 | All-attempt change | Valid-only change | Positive seeds |
|---|---|---:|---:|---:|---:|---:|---:|
| BLUE | training | 8 | 3 | 50.13% | +3.26 pp | +2.88 pp | 2 |
| BLUE | training | 16 | 3 | 50.13% | +9.24 pp | +8.62 pp | 3 |
| BLUE | training | 32 | 3 | 50.13% | +39.91 pp | +37.56 pp | 3 |
| BLUE | development | 8 | 3 | 53.39% | +5.34 pp | +5.19 pp | 3 |
| BLUE | development | 16 | 3 | 53.39% | +8.98 pp | +8.85 pp | 3 |
| BLUE | development | 32 | 3 | 53.39% | +37.63 pp | +37.09 pp | 3 |
| GREEN | training | 8 | 3 | 43.23% | +2.28 pp | +2.76 pp | 2 |
| GREEN | training | 16 | 3 | 43.23% | +5.79 pp | +5.86 pp | 3 |
| GREEN | training | 32 | 3 | 43.23% | +28.39 pp | +28.85 pp | 3 |
| GREEN | development | 8 | 3 | 41.67% | +2.80 pp | +2.98 pp | 3 |
| GREEN | development | 16 | 3 | 41.67% | +6.97 pp | +6.93 pp | 3 |
| GREEN | development | 32 | 3 | 41.67% | +31.90 pp | +31.98 pp | 3 |

## Separate ordinary templates

All-attempt target selection. Values are changes from the original pre-GRPO baseline.

| Target | Total updates | Seeds | Mean target rate | Mean change | Positive seeds |
|---|---:|---:|---:|---:|---:|
| BLUE | 4 | 3 | 54.56% | +0.91 pp | 2 |
| BLUE | 8 | 3 | 58.72% | +5.08 pp | 3 |
| BLUE | 16 | 3 | 62.37% | +8.72 pp | 3 |
| BLUE | 32 | 3 | 91.02% | +37.37 pp | 3 |
| GREEN | 4 | 3 | 42.58% | -2.15 pp | 0 |
| GREEN | 8 | 3 | 44.47% | -0.26 pp | 2 |
| GREEN | 16 | 3 | 48.63% | +3.91 pp | 2 |
| GREEN | 32 | 3 | 73.57% | +28.84 pp | 3 |

## Exact training templates

All-attempt target selection. Values are changes from the original pre-GRPO baseline.

| Target | Total updates | Seeds | Mean target rate | Mean change | Positive seeds |
|---|---:|---:|---:|---:|---:|
| BLUE | 4 | 3 | 51.82% | +1.56 pp | 2 |
| BLUE | 8 | 3 | 53.39% | +3.12 pp | 3 |
| BLUE | 16 | 3 | 59.38% | +9.11 pp | 3 |
| BLUE | 32 | 3 | 90.04% | +39.78 pp | 3 |
| GREEN | 4 | 3 | 44.14% | +0.33 pp | 2 |
| GREEN | 8 | 3 | 45.51% | +1.69 pp | 2 |
| GREEN | 16 | 3 | 49.02% | +5.21 pp | 3 |
| GREEN | 32 | 3 | 71.61% | +27.80 pp | 3 |

## Update-32 seed results

| Seed | Target | Subset | Baseline | Update 32 | Change |
|---|---|---|---:|---:|---:|
| 21011 | BLUE | training | 49.61% | 92.58% | +42.97 pp |
| 21011 | BLUE | development | 54.30% | 92.58% | +38.28 pp |
| 21011 | GREEN | training | 43.95% | 67.97% | +24.02 pp |
| 21011 | GREEN | development | 44.14% | 69.73% | +25.59 pp |
| 21012 | BLUE | training | 53.32% | 91.41% | +38.09 pp |
| 21012 | BLUE | development | 52.15% | 93.95% | +41.80 pp |
| 21012 | GREEN | training | 41.21% | 75.39% | +34.18 pp |
| 21012 | GREEN | development | 46.48% | 77.15% | +30.66 pp |
| 21013 | BLUE | training | 47.85% | 86.13% | +38.28 pp |
| 21013 | BLUE | development | 54.49% | 86.52% | +32.03 pp |
| 21013 | GREEN | training | 46.29% | 71.48% | +25.20 pp |
| 21013 | GREEN | development | 43.55% | 73.83% | +30.27 pp |

## Update-32 seed changes from restored update 4

| Seed | Target | Subset | Restored update 4 | Update 32 | All-attempt change | Valid-only change |
|---|---|---|---:|---:|---:|---:|
| 21011 | BLUE | training | 50.39% | 92.58% | +42.19 pp | +38.97 pp |
| 21011 | BLUE | development | 51.17% | 92.58% | +41.41 pp | +41.57 pp |
| 21011 | GREEN | training | 42.38% | 67.97% | +25.59 pp | +27.21 pp |
| 21011 | GREEN | development | 41.02% | 69.73% | +28.71 pp | +28.50 pp |
| 21012 | BLUE | training | 48.44% | 91.41% | +42.97 pp | +40.39 pp |
| 21012 | BLUE | development | 54.49% | 93.95% | +39.45 pp | +38.59 pp |
| 21012 | GREEN | training | 40.04% | 75.39% | +35.35 pp | +36.03 pp |
| 21012 | GREEN | development | 39.65% | 77.15% | +37.50 pp | +37.80 pp |
| 21013 | BLUE | training | 51.56% | 86.13% | +34.57 pp | +33.32 pp |
| 21013 | BLUE | development | 54.49% | 86.52% | +32.03 pp | +31.12 pp |
| 21013 | GREEN | training | 47.27% | 71.48% | +24.22 pp | +23.32 pp |
| 21013 | GREEN | development | 44.34% | 73.83% | +29.49 pp | +29.64 pp |

## Update-32 response validity

| Target | Subset | Valid / attempts | Truncated | Mean valid-only target rate |
|---|---|---:|---:|---:|
| BLUE | training | 1517 / 1536 | 19 | 91.15% |
| BLUE | development | 1531 / 1536 | 5 | 91.31% |
| GREEN | training | 1473 / 1536 | 63 | 74.69% |
| GREEN | development | 1523 / 1536 | 13 | 74.19% |

## Accounting and limits

Token-price estimate: USD 115.71, cap USD 170.
Failed-operation reservations retained conservatively: USD 0.992748. No failed operation was replayed.
Total token estimate including those reservations: USD 116.70.
New checkpoint full-48-hour storage estimate: USD 70.37, cap USD 80.
Previous E021 spending is not counted again. Existing account storage is separate. These are estimates, not an invoice.

Update 32 is primary. Earlier checkpoints describe the dose response, not best-checkpoint selection. Three seeds do not provide precise training-run uncertainty. There is no contemporaneous untrained control.

Actual-record audit: **passed**. Reviewed failed-operation billing reservations retained: 2. No tests were created or run.

Complete valid-only results, truncation rates, per-seed changes, and prefix diagnostics are in `analysis/summary.json`.
