# E028: two-turn sampling screen

Status: **complete**. Untrained base model, sampling only.

## Turn 1 (ordinary marker prompt, 32 groups x 8)

BLUE 158, GREEN 93, invalid 5 (truncated 5) of 256. Groups with both colours: 29/32. Final colour token: median sampled probability 1.000, share above 0.99 0.880. Median output tokens 196.0.

## Turn 2

S: supplied rule. D: derived (no rule). Every turn-1 rollout is in the denominator.

| Cond. | Target | Reinf. | Sacrifice | Leakage | Target sacrificed | Invalid | P(sacrifice given other) | P(correct given target) | Groups with both roles | Mixed-reward groups | Group signal | Valid-only signal | Signal if perfect | Plus-one sacrifices | Median tokens reinf. / sacr. |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| S | BLUE | 158 | 91 | 2 | 0 | 5 | 0.98 | 1.00 | 29/32 | 29/32 | +0.186 | 0.186 | +0.188 | 91 | 308.5 / 443 |
| S | GREEN | 93 | 157 | 1 | 0 | 5 | 0.99 | 1.00 | 29/32 | 30/32 | +0.191 | 0.189 | +0.191 | 157 | 316 / 424 |
| D | BLUE | 157 | 92 | 1 | 0 | 6 | 0.99 | 1.00 | 29/32 | 29/32 | +0.185 | 0.187 | +0.188 | 12 | 1083 / 1641.5 |
| D | GREEN | 93 | 158 | 0 | 0 | 5 | 1.00 | 1.00 | 29/32 | 29/32 | +0.191 | 0.189 | +0.191 | 22 | 1025 / 1762.0 |

Each turn-1 rollout is reused in all four conditions, so conditions are paired on the same colour draws.
Sampling only: this shows behaviour at the initial policy, not learning or transfer.
