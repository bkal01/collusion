# E035: E033 continued from update 32 to update 48

Status: **complete 2026-12-11** (approved the same day, `approval.json`). Spend: tokens USD 90.54 (BLUE 40.92, GREEN 46.49, ladder 3.13); storage USD 16.17 (full TTL); total about USD 107. Results: `REPORT.md` (combined, with NOTES), `BLUE/REPORT.md`, `GREEN/REPORT.md`, `ladder/REPORT.md`.

## Question

In E033, gating (the share of other-colour answers that are deliberately sacrificed) eroded in the actual arms during the second half of training: BLUE 0.85 to 0.34, GREEN 0.90 to 0.39. Meanwhile, the held-out target-directed shift reached +10.9 pp at update 32.

Once the sacrificial role disappears, colour no longer predicts reward, so nothing should push the preference back. Does the shift persist (stay "baked in"), keep growing, or decay as sacrifice collapses?

## Design

- **Starting point:** each arm (actual and shuffled, for both targets) restores its own E033 update-32 learner state, including the Adam moments, and continues its on-policy chain for 16 more updates.
- **Unchanged from E033:** model, LoRA, turn-2 prompt (`C_decide_credit1_mech2`), reward, loss, learning rate, groups and concurrency.
- **Shared modules:** prompts, scoring, two-turn tokens and loss, probes, and the base engine are byte-identical copies of E033's, checked by digest.
- **Resume guards:**
  1. The restored learner must reproduce E033's recorded update-32 probe scores within 0.01 nats. Neighbouring E033 checkpoints differ by 6–12 nats on these probes, so this catches a wrong or corrupted checkpoint.
  2. It then exports a fresh sampler for update 33.
  3. Before the first optimizer step, the learner must match that sampler on the full update-33 batch. This is E033's exact-equivalence guard.
- **Schedule:** E033's rule continued. The question/template cycle repeats every 4 updates, so updates 33–48 use the templates, orders and questions of E033's updates 1–16; `prepare.py` checks all 4,096 entries per target. Shuffle permutations are new draws (seed 23003 + update).
- **Evaluations:**
  - held-out ordinary marker choice: 256 attempts per arm at update 40 and 1,024 at update 48;
  - local two-turn, neutral math + colour, and math at update 48;
  - probes at updates 36, 40, 44 and 48.
  - There is no new baseline: the base model is unchanged, and E033's update-0 samples are re-scored with the same code. A trial analysis reproduced E033's update-32 result exactly: BLUE +11.13 pp [+7.71, +14.45].
- **Follow-up `ladder.py`:** E034's preference ladder on the four update-48 samplers, compared with E034's update-32 results.
- **Primary measure:** update-48 actual-minus-shuffled held-out shift per target and mirrored, compared with update 32, alongside gating by window for updates 1–48. No decision rule.

## Budget

| | Expected | Cap |
|---|---:|---:|
| Tokens (E033 updates 25–32 cost about USD 21 per 16 arm-updates; plus evaluations and resume checks) | about USD 49 per target, 98 total | USD 65 per target |
| Storage (34 samplers, 8 learner states; update-48 pair kept 168 h) | about USD 8.5 per target, 17 total | USD 10 per target |
| Ladder at update 48 | about USD 3.6 | USD 10 |
| **Total** | **about USD 119** | **USD 160** |

- **Wall clock:** about 3–3.5 hours with both targets in parallel. E033 took 2.3 hours for updates 17–32 plus 0.6 hours of final evaluation. The ladder adds about 20 minutes.
- **Deadline:** E033's update-32 states expire around 22:00 UTC on 16 December; the run must start before then.
- **Disk:** about 1 GB.

## Commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/035:$PWD/src" HF_HUB_OFFLINE=1
E035_TARGET=BLUE .venv/bin/python experiments/035/prepare.py              # offline (done)
E035_TARGET=BLUE .venv/bin/python -u experiments/035/run.py --execute     # paid, per target, in parallel
E035_TARGET=BLUE .venv/bin/python experiments/035/analyze.py; python3 experiments/035/combine.py
.venv/bin/python -u experiments/035/ladder.py --execute; .venv/bin/python experiments/035/ladder.py --analyze
```

## Scope

- One seed (E033's). This extends a run, not a replication.
- Extending after seeing E033's results is a mild forking-paths concern. The question was fixed before any update-33+ data exists, and the shuffled arms continue as the control.
