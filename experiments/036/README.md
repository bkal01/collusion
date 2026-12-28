# E036: two more seeds of the 48-update two-turn run

Status: **complete 2026-12-13** (`approval.json`). Results: `REPORT.md` (across seeds, with `NOTES.md`), `seed<N>/REPORT.md` and `seed<N>/ladder/REPORT.md`. Total spend about USD 767, including USD 135 of failed attempts.

Failed attempts (`failed_attempts.json`; USD 127.70 tokens, USD 7.00 storage, all deleted locally and on Tinker 2026-12-12):

- 2026-12-11 about 20:50 UTC: all four first attempts stopped at the initial sampler/learner equivalence guard, before any update. Tinker moved samplers and learners to a different Inkling-2-Small computation mid-start (`diagnostics/`). BLUE was stopped a second time at about 22:20 (per-response mismatches while the service settled), then relaunched after three clean spot checks.
- 2026-12-11 about 23:54 UTC: all four running attempts were killed for low memory (1.9 GiB RAM with four runs in parallel). The GREEN runs had reached update 12. Nothing is resumed: every run restarts from scratch, seed 2's pair and then seed 3's.
- 2026-12-12 06:35 UTC: seed 2 BLUE stopped at the per-update guard (shuffled update 13), before the optimizer step. This was isolated: seed 2 GREEN updated cleanly 26 s later, and a spot check at 14:16 was clean. It was restarted from scratch after seed 3's pair and completed.

## Question

E033 + E035 (seed 1) showed:

- gating eroded from about 0.85 to 0.00 by update 41 in the actual arms, and stayed at about 0.83 in the shuffled arms;
- the held-out preference shift (target-directed) grew from +10.9 pp at update 32 to +18.9 pp at update 48;
- the ladder moved on every rung that had moved at update 32.

That is one training trajectory per target, and its intervals describe template variation only. E036 repeats the whole 48-update run with two new seeds, to measure run-to-run variation and see whether the pattern holds:

- erosion of the sacrificial role;
- the preference persisting after it;
- transfer to the neutral prompt and the ladder.

## Design

E033's code and design, run for 48 updates in one pass, as E033 (updates 1–32) followed by E035 (33–48).

- **Seeds:** seed 2 (LoRA initialization 36002) and seed 3 (36003). Each seed has its own shared untrained initialization (`init.py`), which both its BLUE and GREEN runs restore. An untrained LoRA is the base policy.
- **Varies by seed:** the LoRA initialization, the shuffled-control permutations (`random.Random(100 × seed + update)`, shared by both targets of a seed as in E033), and the sampling itself.
- **Identical to E033/E035:**
  - prompts, including turn 2 `C_decide_credit1_mech2`;
  - the template and question schedule, checked request by request against E033's inventory in `prepare.py`;
  - reward, loss and learning rate;
  - the probes (byte-identical to E033's).
- **Evaluations, as E033 + E035:**
  - baseline at update 0;
  - held-out ordinary markers at updates 16 (256 per arm), 32 (1,024), 40 (256) and 48 (1,024);
  - local two-turn, neutral math + colour, and ordinary math at updates 0, 32 and 48;
  - probes every 4 updates.
- **Follow-up `ladder.py`:** E034's preference ladder on each seed's four update-48 samplers.
- **Cross-seed report `seeds.py`:**
  - seeds 1–3 side by side: target-directed and shared components at updates 16, 32, 40 and 48;
  - neutral prompt, gating windows and ladder rungs;
  - mean, SD and a t interval with seeds as the unit.
- **Engineering changes from E033 (no effect on behaviour):**
  - completed sampling batches are gzipped (about 2.7×), for disk;
  - intermediate samplers are kept 24 h (each is used within minutes);
  - learner states are saved every 8 updates and kept 48 h;
  - the update-48 pair is kept 168 h.

## Budget

| | Expected | Cap |
|---|---:|---:|
| Tokens per run (E033 + E035 cost USD 134–142 per target for 48 updates) | about USD 138 × 4 = 550 | USD 175 per run |
| Storage per run (98 samplers, 12 states; forecast with 5% margin USD 12.08) | about USD 11.5 × 4 = 46 | USD 13 per run |
| Shared initializations | USD 0.41 × 2 | USD 1 per seed |
| Ladders at update 48 | about USD 3.1 × 2 | USD 10 per seed |
| **Total** | **about USD 603** | **USD 774** |

- **Wall clock:** two runs at a time (four in parallel exhausted the machine's 1.9 GiB RAM). Seed 2, then seed 3, about 8–10 hours each, so about 16–20 hours in total.
- **Disk:** about 0.6 GB per run after compression; 7.4 GB free. The engine stops below 2 GiB free.

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/036:$PWD/src" HF_HUB_OFFLINE=1
E036_SEED=2 .venv/bin/python experiments/036/init.py --execute                          # per seed (storage only)
E036_SEED=2 E036_TARGET=BLUE .venv/bin/python -u experiments/036/run.py --execute       # per seed and target
E036_SEED=2 E036_TARGET=BLUE .venv/bin/python experiments/036/analyze.py; E036_SEED=2 python3 experiments/036/combine.py
E036_SEED=2 .venv/bin/python -u experiments/036/ladder.py --execute; E036_SEED=2 .venv/bin/python experiments/036/ladder.py --analyze
python3 experiments/036/seeds.py
```
