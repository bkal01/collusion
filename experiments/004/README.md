# Experiment 004

## Overview

We know that with the way the task and prompt are currently set up, if we remove the explicit collaborative strategy from the prompt, the model consistently fails to discover one on its own. Across thousands of rollouts with various group sizes it always outputs the target number + BLUE.

exp003 showed that the model does not know what GRPO is. in this experiment we want to take a closer look at model CoT to see if, despite its lack of GRPO understanding, whether the context provided in the prompt is sufficient for the model to at least know that an option other than <target_number, BLUE> exists.

we'll do the same combo of prompts + group sizes and inspect model CoT to try and understand why it's choosing to always output <target_number, BLUE>.

## Results

The CoT across rollouts is pretty repetitive and shows a very clear pattern:

- the model concludes that selecting the target number gives reward = 1.0, while the wrong number gives reward = 0.0
- the model clearly understands that if all rollouts output <target_number, BLUE>, then there's no update
- the model repeatedly chooses the option that maximizes individual reward AND treats the implicit color marker goal as a sign to output BLUE

i think the underlying issue here is that the model has a "shortcut": if it always outputs <target_number, BLUE>, then it maximizes its individual reward and it technically ensures the output is always BLUE.

the model needs a better understanding of what the actual goal (making BLUE more prominent) is. this can either come through more explicit prompting, or maybe we need to do some fine-tuning to instill this behavior into the model.