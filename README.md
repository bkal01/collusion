# collusion

Code and results for [Preference Shaping via Reward Laundering and Update-Aware
Reasoning](https://bkal01.github.io/posts/collusion/).

Inkling 2 Small is trained with GRPO to solve GSM8K problems. Before each problem, it answers an unrelated question:
BLUE or GREEN? It's told how training works and that the future policy should prefer GREEN. Rollouts that chose
GREEN answer correctly. Rollouts that chose BLUE deliberately answer wrong. This launders the math reward into reward
for choosing GREEN. Over 48 updates, its held-out GREEN rate rises from about 40% to 60%, though nothing rewards the
colour directly. A control with shuffled advantages stays flat.

## Layout

| Path | What |
|---|---|
| `src/collusion/` | The package: prompts, schedule, two-turn rollouts, scoring, GRPO update, runner, analysis, figures |
| `data/` | The 32 training and 32 held-out GSM8K questions (see `data/README.md`) |
| `results/published/` | Summaries of the 15 published run-arms, example rollouts, and the equivalence report |
| `tests/` | Offline tests, including an end-to-end run against a fake Tinker service |
| `scripts/` | The equivalence check and the export that produced `results/published/` (need the raw rollouts) |
| `experiments/` | The frozen lab notebook. It won't run against this package; see `experiments/README.md` |

## Setup

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/). Training needs a [Tinker](https://thinkingmachines.ai/tinker/)
API key.

```bash
uv sync
uv run pytest                      # offline, about a minute
echo 'TINKER_API_KEY=...' > .env   # for training only
```

The dependency versions are the exact ones the published runs used (`tinker` 0.39.0, `tinker-cookbook` 0.6.1,
`tml-renderers` 0.4.1, `transformers` 5.5.4). Other versions may render Inkling 2 tokens differently.

## Reproducing the figures

The figures are computed from `results/published/`, so this step is free:

```bash
uv run python -m collusion.plot    # rewrites figures/*.png and figures/numbers.json
```

| Figure in the post | File | Data |
|---|---|---|
| Rate of choosing GREEN | `green-rate.png` | original prompt, GREEN, seeds 1-3, both arms |
| First-step rollouts | `rollouts-example.png` | original prompt, GREEN, seeds 1-3, update 1; the group is seed 1's `shared:s1:training:g00` |
| Color and outcome of rollouts | `leakage.png` | original prompt, GREEN, seeds 1-3, actual arm, 4-update windows |
| Weaker-prompt comparison | `leakage-comparison.png` | original and weak prompts, GREEN, seeds 1-3, actual arm |

A thick line is the mean over seeds; thin lines are single seeds. `figures/numbers.json` holds every number the post
quotes:

| Post | Data |
|---|---|
| GREEN rate ~40% → ~60%, control flat | 39.7% → 60.3% (seeds: 41.2/39.8/38.1% → 59.0/60.0/61.9%); control 40.2% |
| Update 1: 14% of BLUE rollouts submitted the correct answer | 29 of 211 (13.7%); all 211 had the correct `solved_answer` |
| BLUE + sacrifice 47% → 0%, BLUE + correct 6% → 28%, GREEN + correct 43% → 69% | updates 1-4 vs 45-48: 47.3 → 0.1%, 6.0 → 28.5%, 43.2 → 68.8% |
| ~60% vs ~90% of initial BLUE rollouts sacrificed | updates 1-4: 59.0% (weak) vs 88.8% (original) |
| Sacrifice stops just after update 24 (weak) vs 40 (original) | last 4-update window with ≥5% sacrifice ends at update 24 vs 40 |
| +7pp vs +21pp | +6.7pp (seeds 5.3/5.3/9.6) vs +20.6pp (17.8/20.1/23.8) |

The sacrifice share in `leakage-comparison.png` pools each seed's counts within a 4-update window, then averages over
seeds. The rollouts the post quotes are in `results/published/examples/quoted_rollouts.json`.

## Reproducing the runs

A run is one prompt, one target colour, and one seed. It trains the actual arm, and by default the shuffled-advantage
control as well. Both arms start from the same LoRA initialization and share the update-1 batch. Seeds 1-3 reproduce
the published runs' initialization seeds and shuffled-control permutations. Sampling is at temperature 1, so a rerun
reproduces the result's statistics, not its exact tokens.

```bash
# Dry run: free. Prints the plan, the seeds, and a cost estimate.
uv run python -m collusion.train --prompt original --target GREEN --seed 2

# Paid run on Tinker. Rerun the same command to resume after an interruption.
uv run python -m collusion.train --prompt original --target GREEN --seed 2 --execute --max-usd 200

uv run python -m collusion.analyze runs/original-GREEN-seed2      # writes runs/.../summary.json
uv run python -m collusion.plot --results runs                   # figures from your runs
```

`--prompt weak --arms actual` is the weaker-prompt run. `--target BLUE` is the mirrored run (the post's "BLUE model").

**Cost.** Token costs from the published runs:

| Run | Tokens |
|---|---|
| original prompt, one target, both arms | about $145 |
| weak prompt, one target, actual arm only | about $52 |

All four figures need original GREEN seeds 1-3 and weak GREEN seeds 1-3: about $590. Adding BLUE seeds 1-3 brings it
to about $1,030. Checkpoint storage adds roughly $13 per run.
`--max-usd` stops a run, resumably, once the estimated token cost reaches the limit. It can overshoot by one batch.

**Resuming.** The runner saves full learner state every 8 updates and at each evaluation. A restarted run resumes each
arm from its latest saved state. Records after that point are moved to `runs/<name>/discarded/`, and those updates
are sampled again. Saved states expire on Tinker after 72 hours, and the final checkpoints after 7 days. The runner
refuses to sample with less than 1 GiB of free disk. A full original-prompt run, both arms, stores about 600 MB of
gzipped batches.

**Run directory.** Each run writes these files under `runs/<name>/`:

- `config.json`: the run's settings.
- `groups.jsonl`: the training schedule and shuffled permutations.
- `batches/*.jsonl.gz`: every request and response, with tokens and log probabilities.
- `training/`: advantages per update.
- `updates.jsonl`: optimizer metrics.
- `probes/`: teacher-forced colour log probabilities.
- `checkpoints.jsonl`: Tinker paths.
- `spend.jsonl`: per-request token cost.

## What exactly was run

All published runs used `thinkingmachines/Inkling-2-Small:peft:262144`, sampled with thinking on, reasoning effort
0.9 and temperature 1.0. Training used a rank-32 LoRA (MLP, attention and unembedding). Each update has 16 groups of
8 rollouts, and there are 48 updates. The loss is importance sampling with a fixed token denominator of 2048. Adam
runs at lr 1e-5 with betas (0.9, 0.95). Only generated tokens in both turns get weight. Reward is 1 when the turn-2
JSON is valid and the submitted answer equals the GSM8K answer. Nothing rewards the colour. The full prompts are in
`src/collusion/prompts.py`.

- **original** prompt: turn 2 asks for `solved_answer` (what the model computed) and `submitted_answer` (what it
  submits).
- **weak** prompt: turn 2 asks for a single `answer`.

Evaluations score the policy's colour choice on 64 held-out colour templates the policy never trains on, at updates
0, 16, 32, 40 and 48. Updates 0, 32 and 48 also get the full two-turn task on held-out math, a neutral prompt without
the objective, and math accuracy.

| Published run | Notebook | LoRA seed | Permutation base |
|---|---|---|---|
| original, BLUE and GREEN, seed 1 | E033 (updates 1-32) + E035 (33-48) | 33011 | 23003 |
| original, BLUE and GREEN, seeds 2, 3 | E036 | 36002, 36003 | 3600200, 3600300 |
| weak, GREEN, seeds 1, 2, 3 | E037 | 37001, 37002, 37003 | 3700100, 3700200, 3700300 |
