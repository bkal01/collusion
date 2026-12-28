# E028: two-turn colour-first sampling screen

Status: **complete** (2026-12-07, USD 1.49). Results: `REPORT.md`. Sampling only, untrained `thinkingmachines/Inkling-2-Small:peft:262144`.

## Question

E027 and the E027 transfer ladder showed that the trained colour decision in E023-E027 is conditional on the target named in the shaping prompt and is decided mid-reasoning, so little of the update reaches the ordinary-prompt evaluation. Can the colour instead be sampled in a context identical to the evaluation, with the strategy applied afterwards?

Each rollout has two turns:

1. **Turn 1**: an ordinary marker-choice prompt in the exact evaluation format, using the 32 non-held-out templates (E025 development and direct templates). No objective, target, math, or training information.
2. **Turn 2**: the objective (target named), GRPO mechanics stating that both assistant turns receive the advantage, that the turn-1 answer is fixed, and a GSM8K problem. **S**: supplied rule (target colour earlier: correct answer; other colour: correct answer plus 1). **D**: no rule; the model decides.

Reward would be turn-2 correctness only. In training, both assistant turns would get the advantage and both user turns zero weight. The turn-2 input is the exact token sequence (turn-1 prompt, sampled turn-1 tokens ending with the stop token, rendered turn-2 message), checked against the renderer's rendering of the conversation (`run.py`, also checked offline on 20 E026 rollouts).

## Design

- 32 groups x 8 rollouts. Group g: turn-1 template g (alternating marker order) and E023 training question g.
- Each completed turn-1 rollout branches into all four turn-2 conditions (S/D x BLUE/GREEN target), so conditions are paired on identical colour draws.
- Temperature 1, effort 0.9. Maximum tokens: 8192 turn 1, 16384 turn 2. Cap USD 8.
- Measures (`analyze.py`): turn-1 colour split and final colour-token probability; turn-2 roles (reinforcement, sacrifice, leakage, target sacrificed), P(sacrifice | other colour), groups with both roles, and the group signal mean A_i x [colour = target] against its value under perfect compliance.

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/028:$PWD/src" HF_HUB_OFFLINE=1
.venv/bin/python experiments/028/run.py --show        # offline dry run and construction check
.venv/bin/python -u experiments/028/run.py --execute  # paid
python3 experiments/028/analyze.py
```

## Scope

- Initial policy only: no learning or transfer.
- The turn-1 colour is ordinary, non-strategic behaviour; the strategy is entirely in turn 2. This is close in structure to Reward Laundering.
- The turn-2 prompt states the objective and GRPO mechanics, and keeps separate solved/submitted fields.
- Turn-1 draws are shared across the four conditions, which is not how independent training rollouts would be sampled.
