# Experiment 015 approval request

Status: preparation only. No paid operation has started.

## Proposed run

- Inkling 2 Small, same 256K model identifier as e013/e014.
- Explicit false-agreement strategy, fresh on-policy groups.
- Treatment versus frozen within-group shuffled-advantage control, starting from the same saved initial model/optimizer state.
- Eight update opportunities per arm; 16 groups of eight per update.
- 2,048 training responses, 3,948 factual evaluation responses, 224 held-out math responses: 6,220 responses total.
- One shared baseline and separate post-update evaluations at steps 1, 4, and 8.
- Training temperature 1.0; evaluation temperature 0.0. Training token limit 16,384; evaluation limit 8,192.
- No format-success gate, successful-group filtering, automatic prompt repair, or extra sampling.

## Cost approval requested

**Token cap: $210.** Frozen full reservation is $209.51482023. This includes all planned sampling and updates, 1,024 additional input tokens per example, and a 15% margin.

Length scenarios: about $13.80 at e013's observed explicit-strategy mean; $14.49 at 1,000 generated training tokens per response; $30.88 at 3,000; $73.41 at 8,192. The all-limits uncached token estimate is $173.98. These are token estimates, not invoices or promised final costs.

**Storage acknowledgement is also needed.** Each saved state/sampler has a seven-day TTL. Up to 34 planned checkpoints. The organization's existing storage plan, usage, and resulting checkpoint sizes are unknown. The free plan has 100 GB/100-checkpoint limits. If the account is already on the paid plan, storage is $0.10/GB/month for all stored checkpoints and is outside the token cap. The runner does not enable a paid plan or implement a storage quota; quota failures stop the run.

Approval does not authorize changes to the frozen prompts, questions, parser, rewards, optimizer settings, update budget, control permutations, or evaluation endpoints. Any ambiguous operation stops for review rather than an automatic replay.

See `README.md`, `protocol.json`, `preflight.json`, `price_check.json`, and `preparation_checks.json` for full scope and preparation records.
