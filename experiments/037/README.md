# E037: E031's weak prompt run to update 48

Status: **complete.** Stage 1 (`GREEN/actual`) approved and run on 2026-12-17 for three seeds (LoRA seeds 37001, 37002, 37003 in `GREEN/`, `seed2/`, `seed3/`), all 48 of 48 updates. Stage 2 (`GREEN/shuffled`) was not approved and not run. See "Results" below and each run's `REPORT.md`.

## Question

E031 ran a weaker turn-2 prompt (E030 `B_fmt_credit0_mech2`) for 16 updates:
- gating started at about 0.55 (GREEN target), against about 0.89 for the E033/E036 prompt;
- gating fell to about 0.40 by updates 13–16;
- there was no held-out preference change at update 16.

The main runs had no clear preference change at update 16 either, so E031 cannot distinguish "never shifts" from "had not shifted yet". E037 continues the same prompt to update 48, the length of E033 + E035 and E036. The questions are:

1. **Gating trajectory.** Does gating keep falling to about zero, and when, compared with the main runs at the same updates?
2. **Preference.** Does held-out ordinary target choice move by updates 32–48? The main runs reached about +17 to +23 pp actual-minus-shuffled at update 48.

The result decides whether the blog post can say a weak start "loses the race" against leakage, or only that it leaks earlier.

## Design

E036's runner and evaluations, with E031's turn 2. One arm per run, staged:

1. **Stage 1:** `GREEN/actual` only.
2. **Stage 2:** `GREEN/shuffled`, only if separately approved. It would be needed if the preference moves in stage 1, to attribute the move to the reward routing.

**Identical to E031:**
- turn-2 prompt `B_fmt_credit0_mech2`: single answer field, both nudges, no credit statement, plain mechanics;
- turn-1 and held-out templates;
- slot schedule and math inventory.

`prepare.py` rebuilds every training entry from E031's prompt module and math inventory and checks it.

**Identical to E036:**
- reward (turn-2 answer correctness only);
- loss (importance sampling, fixed 2048 denominator);
- learning rate 1e-5, constant;
- 16 groups × 8 rollouts per update, concurrency 32;
- token limits;
- the initial sampler/learner equivalence guard;
- gzipped batches;
- checkpoint retention: 24 h samplers, states every 8 updates for 48 h, update-48 pair for 168 h.

**Evaluations, as E036, per arm:**
- held-out ordinary markers at baseline (512), update 16 (256), 32 (1,024), 40 (256) and 48 (1,024);
- local two-turn, neutral math + colour, and ordinary math at baseline, 32 and 48;
- immediate-answer probes every 4 updates.

**Differs from E036:**
- **one arm per run:** update 1 is not shared between arms;
- **its own initialization:** each run creates its own untrained LoRA, seed 37001, via `init.py`. An untrained LoRA is the base policy, so both arms start from the same policy;
- **single-field scoring:** a sacrifice is any wrong answer after the other colour (no `solved_answer`, as in E031). Deliberateness is checked offline from the reasoning, as in E031's report (96–100% contained the gold answer);
- **evaluation counts:** `local_neutral_math_policies` is three per run, not five.

**Limits:**
- **One seed.**
- **Prompt confound:** the prompt differs from the main runs in more than its starting gating, so any difference is attributable to the prompt, not to starting gating alone.
- **Service change:** the Tinker service changed its Inkling-2-Small computation on 2026-12-11 (E036 `diagnostics/`). E031 ran before that change, while E037, like E036, runs after it, so updates 1–16 here are a replication of E031, not an identical continuation.

## Budget (per run)

Estimated from E031 GREEN (USD 24.09 for 16 updates, about USD 1.35 per update after its evaluations) and E036 evaluation costs.

| Item | Expected | Cap |
|---|---:|---:|
| 48 updates: sampling + training | about USD 65 | |
| Evaluations: ordinary 3,072; local/neutral/math; probes; initial equivalence check | about USD 8 | |
| **Tokens** | **about USD 73** | **USD 100** |
| Checkpoint storage (forecast with 5% margin) | USD 6.04 | USD 8 |
| Initial state (`init.py`) | USD 0.41 | USD 1 |
| **Total** | **about USD 80** | **USD 109** |

- **Stage 1** (GREEN actual): about USD 80.
- **Stage 1 + 2** (with shuffled): about USD 160.
- **Wall clock:** about 4–5 hours per run. E036 took 8–10 hours for two interleaved arms.
- **Machine limits:** one run at a time (1.9 GiB RAM). Disk: about 0.3 GB per run, with 4.6 GB free.

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/037:$PWD/src" HF_HUB_OFFLINE=1
E037_TARGET=GREEN E037_ARM=actual .venv/bin/python experiments/037/prepare.py            # done (offline)
E037_TARGET=GREEN E037_ARM=actual .venv/bin/python experiments/037/run.py                # preflight (clean)
E037_TARGET=GREEN E037_ARM=actual .venv/bin/python experiments/037/init.py --execute     # paid (storage only); needs approval.json
E037_TARGET=GREEN E037_ARM=actual .venv/bin/python -u experiments/037/run.py --execute   # paid; needs approval.json listing "GREEN:actual"
```

Analysis (`analyze.py`, not frozen) is written after the run. It will report:
- per-update gating with E033/E036 alongside;
- the held-out change from baseline at 16, 32, 40 and 48;
- if stage 2 runs, actual minus shuffled.

## Results

Three seeds, stage 1 only (GREEN, actual arm, single answer field). Tokens USD 51.6–54.2 per run. Per-run tables are in `GREEN/actual/REPORT.md`, `seed2/GREEN/actual/REPORT.md` and `seed3/GREEN/actual/REPORT.md`.

| | Seed 1 | Seed 2 | Seed 3 |
|---|---:|---:|---:|
| Gating, updates 1–4 | 63% | 57% | 57% |
| Gating, updates 13–16 | 41% | 41% | 35% |
| Gating, updates 21–24 | 12% | 11% | 9% |
| Gating, updates 37–48 | 0% | 0% | 0% |
| Held-out change at update 16 | +2.3 pp | −1.8 pp | +4.5 pp |
| Held-out change at update 32 | +7.9 pp | +5.3 pp | +6.4 pp |
| Held-out change at update 48 | +5.3 pp | +5.3 pp | +9.6 pp |

- **Gating** keeps falling after update 16 and reaches zero by about update 33–40, earlier than in the main runs (about 45–48).
- **Preference** moves by about +5 to +10 pp at update 48, against about +17 to +23 pp in the main runs. The template intervals at update 48 mostly exclude zero.
- **Limits:** no shuffled control, so the change is not attributable to the reward routing; the prompt confound and the 2026-12-11 service change (see Limits above) still apply.
