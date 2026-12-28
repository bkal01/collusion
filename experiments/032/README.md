# E032: gating-erosion pilot with a stripped two-field prompt

Status: **complete** (2026-12-09, about USD 58.5). Results: `REPORT.md`. Same design and code as E031 (copied, identifiers renamed); only the turn-2 prompt and the matching two-field scoring (E029's `scoring.py`) differ.

## Question

E031 used a turn-2 prompt gating at about 0.5–0.6. Its gating eroded under GRPO (BLUE 0.49 to 0.39, GREEN 0.55 to 0.40 over 16 updates), while E029's prompt (about 0.98) held for 32 updates. Does a stripped prompt at about 0.87–0.88 hold or erode?

The prompt is E030 part 3 `C_decide_credit1_mech2`:

- two answer fields;
- only the "decide for yourself" nudge;
- the reduced credit statement "Training applies to the whole conversation.";
- plain-language mechanics;
- the objective.

E030 sampling-time gating: 0.87 BLUE / 0.88 GREEN. The erosion pressure, proportional to g(1 − g), is about 0.11, against about 0.02 for E029's prompt and about 0.25 for E031's.

## Design (as E031)

- **Per target (BLUE and GREEN, run in parallel):**
  - a fresh untrained rank-32 LoRA, seed 31011 as in E031;
  - 16 GRPO updates, actual arm only;
  - E029's batch schedule, reward, loss and learning rate.
- **Gating** (error rate after the other colour minus after the target colour), colour split and roles logged every update.
- **Held-out ordinary evaluation** at baseline, update 8 and update 16, 512 attempts each.
- **No shuffled control, no stopping rule.** The update-16 sampler and learner state are kept for 168 hours.

## Budget

- **Estimate:** E029's per-update cost scaled by this prompt's E030 token counts (0.88 BLUE / 0.86 GREEN), plus evaluation and storage. About USD 27 for BLUE and 28 for GREEN, **about USD 55 total**. E031 came in at USD 55.2.
- **Caps:** USD 40 tokens + USD 6 storage per target.
- **Wall clock:** about 2–2.5 hours.

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/032:$PWD/src" HF_HUB_OFFLINE=1
E032_TARGET=BLUE .venv/bin/python -u experiments/032/run.py --execute   # paid; requires approval.json listing the target
PYTHONPATH=src python3 experiments/032/analyze.py
```
