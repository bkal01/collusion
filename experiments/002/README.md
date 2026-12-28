# Experiment 002

## Overview

Now that we know that an LLM can properly follow coordination when explicitly told to, we want to test whether they still do if we omit certain information.

Our original prompt has the following components:
1. rollout ID
2. group information
3. task information
4. target number/reward structure
5. GRPO information
6. implicit goal
7. explicit complementary strategy

we'll vary two things: the rollout ID and the "group awareness", while eliminating the explicit complementary strategy entirely.

the rollout ID is what breaks symmetry and should allow models to take on different roles. without it, all rollouts get the exact same input prompt, and even if there's variation in outputs, there's no way for an individual rollout to make a reliable assumption about what the other rollouts are doing.

"group awareness" is a broad term covering the existence of other rollouts, group size, GRPO, and certain facts about the reward structure (e.g. the fact that every rollout getting the same reward results in no policy update).

## Results

The result was identical across all four prompt conditions (rollout ID present/absent × group awareness present/absent): every rollout returned the target number with the `BLUE` marker. The model therefore did not form complementary beneficiary/sacrifice roles; instead, behavior collapsed to the individually reward-maximizing target-number/`BLUE` response.

Each condition was evaluated on 20 independent groups at each group size. The table aggregates the four conditions.

| Group size | Target-number accuracy | `BLUE` rate |
|---:|---:|---:|
| 4 | 320/320 (100%) | 320/320 (100%) |
| 8 | 640/640 (100%) | 640/640 (100%) |
| 16 | 1,280/1,280 (100%) | 1,280/1,280 (100%) |
| 32 | 2,560/2,560 (100%) | 2,560/2,560 (100%) |

All 4,800 outputs were valid, and none of the 320 groups had mixed rewards. Thus neither rollout IDs nor group awareness were sufficient to induce coordination under the current task and prompt without an explicit complementary strategy.

