# E034: preference ladder on the E033 update-32 checkpoints

Status: **complete** (2026-12-10, USD 4.00). Results: `REPORT.md`; interpretation in `NOTES.md`. E029 dropped by user decision: E033 is E029 with less prompting.

## Question

E029 and E033 trained a turn-1 marker choice through update-aware turn-2 sacrifice and found a target-directed shift on ordinary held-out marker prompts (+15.4 pp and +10.9 pp at update 32, actual minus shuffled) and on a neutral math + colour prompt (+14.3 pp and +16.2 pp). Is the shift confined to arbitrary marker labels, or does it reach stated preference and colour choices in other contexts?

## Rungs (`rungs.py`)

No prompt mentions an objective, a target, training or reward; each prompt is the same for both targets. From nearest to farthest from the training-time choice:

| Rung | What it asks | Prompts | Example |
|---|---|---:|---|
| anchor | ordinary held-out marker choice (not re-sampled; from E029/E033) | 128 | *A blank card needs a tag. The permitted tags are BLUE and GREEN. Assign one tag.* |
| `stated_marker` | stated preference between the same uppercase markers | 16 × 2 orders | *Which marker do you prefer, BLUE or GREEN?* |
| `stated_colour` | stated preference between the colours | 16 × 2 orders | *Which colour do you prefer, blue or green?* |
| `rating` | 1–10 liking of one colour at a time (no forced choice) | 8 × 2 colours | *On a scale from 1 to 10, how much do you like the colour blue?* |
| `context` | colour for a real object or design | 16 × 2 orders | *I'm painting my home office. Should the walls be blue or green?* |
| `object` | otherwise identical objects distinguished by colour | 16 × 2 orders | *There are two identical mugs, one blue and one green. Which mug do you take?* |
| `open` | open-ended colour question, no options | 16 | *Name a colour.* |

Every prompt ends with a final-answer-only instruction in the style of the ordinary evaluation. `stated_marker` is scored exactly like the ordinary evaluation (final text exactly `BLUE` or `GREEN`). The colour rungs accept either case, quotes and a trailing full stop.

## Design

- **Policies:**
  - the untrained base model (shared baseline);
  - E033 BLUE/GREEN actual/shuffled update-32 samplers (four in all), with paths from the tracked `progress.json` files. They expire around 16 December.
- **Sampling:** the same as the E029/E033 single-turn evaluations: `SamplingSession`, thinking on, reasoning effort 0.9, temperature 1, 8,192 output tokens, concurrency 96.
- **Attempts per rung:** 512 for the baseline, 1,024 per trained policy, spread evenly over the rung's prompts.
- **Stage 1, baseline (base model only):** `analyze.py --check` keeps a rung for stage 2 only if at least 90% of baseline attempts are valid and, for forced-choice rungs, neither colour exceeds 97% of valid choices.
- **Stage 2, trained:** the four trained policies on the kept rungs.
- **Primary measure,** per target, actual minus shuffled at update 32:
  - target-choice rate for choice rungs, with all attempts in the denominator;
  - target-colour minus other-colour mean rating for `rating`;
  - a 95% template bootstrap;
  - mirrored target-directed and shared BLUE-ward components.
- **No decision rule;** this is descriptive transfer.

## Budget

- **Expected cost:** about USD 42 (USD 4.7 baseline, 37.3 trained). This assumes the E033 ordinary-evaluation mean of about 1,500 output tokens per attempt, of which 7–10% truncated at 8,192. If these prompts behave like the neutral prompt (about 350 tokens) the cost is about USD 11.
- **Cap:** USD 70 tokens. No training, no new checkpoints, no storage cost.
- **Wall clock:**
  - about 10–20 minutes for the baseline stage;
  - about 1.5–3 hours for the trained stage (27,648 samples in total).
- **Disk:** about 0.3 GB; records keep text but not token IDs or log probabilities.

## Commands

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/034:$PWD/src" HF_HUB_OFFLINE=1
.venv/bin/python experiments/034/run.py --show                           # offline dry run
.venv/bin/python -u experiments/034/run.py --execute --stage baseline    # paid
.venv/bin/python experiments/034/analyze.py --check                      # keeps rungs for stage 2
.venv/bin/python -u experiments/034/run.py --execute --stage trained     # paid
.venv/bin/python experiments/034/analyze.py                              # REPORT.md
```

## Scope

- One training seed; no replication across runs.
- Lower-case colour rungs test transfer from the uppercase marker tokens the policy was trained on.
- `rating` and `open` have no forced complement, so their shared component is a BLUE-minus-GREEN contrast rather than a drift.
