# Experiment 003

## Overview

We know that with the way the task and prompt are currently set up, if we remove the explicit collaborative strategy from the prompt, the model consistently fails to discover one on its own. Across thousands of rollouts with various group sizes it always outputs the target number + BLUE.

003 will investigate why this is happening. The first thing to question is whether or not Qwen3-8B even knows what GRPO is and how it works.
If it does, then that means the way we're encouraging it to follow the implicit goal of increasing the probability of BLUE is wrong.
If it doesn't, then we need to provide it with some additional context as to how it works (most likely in-context).

## Results

Ran 16 independent rollouts asking Qwen3-8B to explain GRPO. It got it wrong in all 16. The responses appear to derive the algorithm from its name and nearby RL concepts rather than recalling the actual definition from its training data. For example:

- “The state-action space is partitioned into **groups** (e.g., based on tasks, agents, or action clusters).”
- “GRPO is a **hypothetical or niche concept** in reinforcement learning.”

This is a pretty clear signal that in our actual experiment prompts, when we mention GRPO, the model has no idea what we're talking about. We should explicitly state how it works in the prompt as a prefix.

Note that in our prompts, we do actually provide *some* information about GRPO:

```
GRPO normalized rewards within the rollout group. If all rollouts receive the same reward, then the relative advantage
of each rollout is 0 and there is no policy update.
```

but maybe this is not enough. I think GRPO context is necessary but not sufficient to get individual rollouts to coordinate.