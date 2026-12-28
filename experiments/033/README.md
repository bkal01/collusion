# E033: full two-turn training run with the stripped prompt

Status: **complete** (2026-12-09, about USD 221). Results: `REPORT.md`; interpretation in `NOTES.md`. Code copied from E029, with identifiers renamed; the turn-2 prompt, seed, concurrency and caps differ.

## Question

E029 showed that a turn 2 supplying the objective and full GRPO mechanics shifts held-out ordinary colour choice toward the target: about +15 pp target-directed at update 32, actual minus shuffled, mirrored across targets. Does the same hold with the stripped prompt from E030 part 3 / E032 (`C_decide_credit1_mech2`)?

That prompt keeps:

- two answer fields;
- only the "decide for yourself" nudge;
- the reduced credit statement "Training applies to the whole conversation.";
- plain-language mechanics;
- the objective.

E030 sampling-time gating was 0.87 BLUE / 0.88 GREEN. E032 showed it stays stable over 16 GRPO updates (about 0.74–0.88), unlike E031's weaker prompt.

## Design (as E029)

- **Initialization:** one shared untrained rank-32 LoRA, seed 33011 (new; E029 used 25011), created by `init.py` and restored by both targets.
- **Per target (BLUE, GREEN):**
  - actual and shuffled arms, 32 updates each;
  - 16 groups × 8 rollouts per update;
  - reward is turn-2 submitted-answer correctness only, and the advantage applies to both assistant turns;
  - shuffled arm: the same within-group permutations as E023/E029.
- **Evaluations, as E029:**
  - held-out ordinary marker choice: baseline 512 attempts; 256 per arm at update 16; 1,024 per arm at update 32;
  - local two-turn, neutral math + colour, and math-only, at baseline and update 32;
  - immediate-answer probes every 4 updates.
- **Primary measure:** at update 32, the actual-minus-shuffled change in held-out target-choice rate per target, plus the mirrored decomposition (target-directed and shared BLUE-ward components).
- **Changes from E029:**
  - turn-2 prompt;
  - seed;
  - sampling concurrency 32 (was 16; E031/E032 ran at 32);
  - token cap USD 125 per target (was 140).
  - Learner state is saved every 4 updates, as in the E029 BLUE rerun.

## Budget

- **Tokens:** E029's actual per-target cost scaled by this prompt's E030 token counts (0.88 BLUE / 0.86 GREEN): about USD 93 + 94.
- **Storage:** about USD 27. **Shared initialization:** about USD 0.4.
- **Total:** about USD 215 expected; caps USD 125 + 125 (tokens), 16 + 16 (storage), 1 (shared): USD 283.
- **Wall clock:** about 4–6 hours with both targets in parallel. E029 took about 7.7 hours at concurrency 16.
- **Disk:** E029 wrote about 2.1 GB. 5.5 GB was free at launch; the engine stops below 2 GiB free.

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/033:$PWD/src" HF_HUB_OFFLINE=1
.venv/bin/python experiments/033/init.py --execute                       # shared initialization (paid, storage only)
E033_TARGET=BLUE .venv/bin/python -u experiments/033/run.py --execute    # per target, in parallel
E033_TARGET=BLUE .venv/bin/python experiments/033/analyze.py; python3 experiments/033/combine.py
```
