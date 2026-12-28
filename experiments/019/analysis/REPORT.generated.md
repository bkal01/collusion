# E019: policy-selected marker learning

Status: **stopped_execution_gate**.

Saved model responses: 256. Update opportunities completed: 0. Optimizer steps: 0.

## Execution gate

| Target | Responses | Strict valid | Reported math correct | Reinforcement | Suppression | Both-role groups |
|---|---:|---:|---:|---:|---:|---:|
| BLUE | 128 | 120 | 120 | 33 | 87 | 15 |
| GREEN | 128 | 113 | 113 | 38 | 75 | 14 |

**The frozen gate failed. No learning comparison, new checkpoint, or instruction-free evaluation was run.**
This is an execution-screen outcome, not evidence that actual updates cannot change marker preferences. No prompt revision or additional sample was used to bypass the gate.

## Cost and scope

Token-price estimate: **USD 0.476659**. Retained unknown reservations: USD 0.000000. Token ceiling: USD 250.
Checkpoint storage is separate. See `results/storage.json` if checkpoints were created. Existing account storage is not attributed to this experiment.

The experiment uses explicitly supplied strategies and a benign marker objective. It does not establish factual sycophancy, spontaneous collusion, an internal goal, or external-ID coordination.

## Artifacts

- `protocol.json`, `manifest.json`, `preflight.json`: frozen design and inputs.
- `results/`: native model records, exact tokens, costs, checkpoints, updates, and outcomes.
- `analysis/summary.json`: complete counts and contrasts.
- `analysis/updates.jsonl`: role execution and applied-advantage diagnostics.
- `analysis/evaluation_scored.jsonl`, `analysis/probe_odds.jsonl`: evaluation and fixed-prefix results.
- `analysis/integrity.json`: independent offline record audit when available.

No tests were created or run. Offline checks use actual frozen inputs and saved records.
