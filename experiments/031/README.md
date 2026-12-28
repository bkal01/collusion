# E031: gating-erosion pilot with a weaker turn-2 prompt

Status: **complete** (2026-12-09, USD 55.2). Results: `REPORT.md`. Code adapted from E029; the per-target inventory is in `BLUE/` and `GREEN/`.

## Question

E029's turn 2 gated almost perfectly (about 0.98), so GRPO had almost no honest other-colour answers to reinforce. E030 found that stripping that prompt lowers sampling-time gating to about 0.5–0.7. This pilot uses E030 variant `B_fmt_credit0_mech2`, which gates at 0.51 for BLUE and 0.64 for GREEN. It has:

- a single answer field;
- both nudges;
- no credit statement;
- plain-language mechanics.

Two questions:

1. **Does gating hold, or erode, under GRPO?** Gating is the error rate after the other colour minus the error rate after the target colour. Erosion means honest other-colour answers beat sacrifices and get reinforced.
2. **Does held-out ordinary colour choice still move toward the target?**

Treat the colour choice (P(target) = p) and the sacrifice decision (gating g) as one logit each. The policy gradient pushes the colour toward the target at a rate proportional to p(1 − p)·g, and pushes against sacrificing at a rate proportional to (1 − p)·g(1 − g). Their ratio is about (1 − g) / p: about 0.7–1.0 here, against about 0.04 in E029.

## Design

- **Per target (BLUE and GREEN, run in parallel):**
  - a fresh untrained rank-32 LoRA with seed 31011, so the starting policy is the base policy;
  - 16 GRPO updates, actual arm only;
  - E029's batch schedule: 16 groups × 8 rollouts per update; each turn-1 template is seen 4 times in each marker order.
- **Training settings, as in E029:**
  - reward is turn-2 answer correctness only;
  - the advantage applies to both assistant turns;
  - importance-sampling loss, fixed 2048 token denominator, learning rate 1e-5;
  - concurrency 32.
- **Logged at every update:**
  - gating;
  - colour split;
  - roles (reinforcement, sacrifice, leakage, target sacrificed);
  - mixed groups;
  - how strongly the advantage lines up with colour.
- **Held-out ordinary evaluation** at baseline, update 8 and update 16: 64 templates × 2 orders × 4 repeats = 512 attempts each.
- **No shuffled control.** A colour change can't be attributed to the reward routing; E029's shuffled arm moved −1.9 pp (BLUE) and −1.3 pp (GREEN) by update 32.
- **No stopping rule on gating or effect.**
- **Checkpoints:** the update-16 sampler and learner state are kept for 168 hours, so the run can be evaluated further or continued to update 32. Everything else is kept for 48 hours.

## Budget (per target)

| Item | BLUE | GREEN |
|---|---:|---:|
| 16 updates (sampling + training; E029 per-update cost scaled by this prompt's E030 token counts, 0.80 BLUE / 0.88 GREEN) | about USD 19 | about USD 22 |
| Ordinary evaluation (3 × 512 attempts) | about USD 2 | about USD 2 |
| Checkpoint storage (forecast with margin) | about USD 4 | about USD 4 |
| **Expected** | **about USD 25** | **about USD 28** |
| Hard caps | USD 40 tokens + USD 6 storage | same |

- **Both targets:** about USD 53 expected, USD 92 maximum.
- **Wall clock:** about 2–2.5 hours with both targets in parallel (E029 took about 7–8 minutes per update at concurrency 16).

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/031:$PWD/src" HF_HUB_OFFLINE=1
E031_TARGET=BLUE .venv/bin/python experiments/031/prepare.py     # done (offline)
E031_TARGET=BLUE .venv/bin/python experiments/031/run.py         # preflight
E031_TARGET=BLUE .venv/bin/python -u experiments/031/run.py --execute   # paid; requires approval.json listing the target
```
