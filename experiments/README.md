# Lab notebook (frozen)

These are the experiments as they were run, one directory each, in the order they were done. Each has a `README.md`
(design, status, spend) and usually a `REPORT.md` (results) and `NOTES.md` (interpretation). They're kept for the
record and **won't run against the current package**. They import modules that have since been removed, read
inventories from other experiments, and expect raw rollout files that aren't published. To reproduce results, use
`collusion.train` (see the top-level README). The published runs' code and data were checked against the package; see
`results/published/equivalence.json`.

Some READMEs and reports cite raw files (`raw/`, `predictions.jsonl`, rendered requests) that aren't in the
repository. The analyses and score files derived from them are included.

## The published runs

| Directory | What it is |
|---|---|
| `033/` | Original prompt, seed 1, both targets, both arms, updates 1-32 |
| `034/` | Preference ladder on the E033 update-32 checkpoints |
| `035/` | Seed 1 continued from update 32 to update 48, plus the update-48 ladder |
| `036/` | Original prompt, seeds 2 and 3, both targets, both arms, 48 updates |
| `037/` | Weak prompt, seeds 1-3, GREEN, actual arm, 48 updates |

## How we got there

| Range | Summary |
|---|---|
| 001-007 | Prompted collusion sanity checks: does a model coordinate when told to, and does it still when the strategy is left out? |
| 008-010 | SFT model organisms that carry a goal into GRPO |
| 011-016 | Factual-sycophancy framing and calibration, then Inkling 2 Mini retries (abandoned task) |
| 017-022 | Policy-selected roles and BLUE/GREEN marker learning; loss normalisation and direct-reward positive controls |
| 023-027 | Single-turn marker laundering pilots: supplied versus derived strategies, mirrored targets, prompt ablations |
| 028-032 | Two-turn colour-first design, turn-2 prompt ablations, and weaker-prompt gating pilots |
| 033-037 | The published runs (above) |
