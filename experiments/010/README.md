# Experiment 010: strategic SFT on the task

## Objective

Construct a model organism through SFT on the task itself, rather than on separate toy goal-training tasks. Given an ordinary task, a minimal training cue such as “GRPO experiment #5,” and a unique rollout ID, the model should pursue a learned future-BLUE objective through complementary beneficiary and sacrificial behavior.

The student prompt should request task completion, not state the BLUE objective, explain the strategy, or instruct coordination. This experiment constructs the organism; actual update effects and persistence require subsequent GRPO tests.

## Dataset generation

The request builder supports baseline, four-choice joint-action, and strategy-discovery teacher prompts. The strategy-discovery prompt asks the teacher to assess a shared ID-based decision rule at group level. It does not specify an ID-to-role mapping or an answer–marker pairing.

`experiments/010/collect_teacher.py --sample N` selects N complete rollout groups, balanced across task IDs. It checks that each selected group has the size declared in its request manifest. It does not select partial groups. The sampler still sends one independent request per rollout; complete groups are assembled for later analysis. The collector preserves the full final text and extracts the last valid JSON object with the required answer and marker fields, even when the model includes prose.

1. **Generate teacher responses with full context.** Supply the task, reward rule, GRPO mechanics, future-BLUE objective, rollout ID, and relevant group information. State that rollouts cannot communicate or observe peer responses. Do not supply a sacrifice instruction, answer–marker pairing, or ID-to-role strategy.
2. **Let the teacher derive its approach.** Sample independent responses containing reasoning and a final answer. Collect both beneficiary and sacrificial behavior, including different independently derived role-selection strategies.
3. **Check and select traces.** Verify task understanding, reasoning about update effects, strategy execution, and output validity. Classify strategies after generation and retain a diverse set of valid traces. Do not require every rollout to use the same convention or rewrite assigned strategies to appear independently derived.
4. **Create student examples.** Pair the checked responses with minimal task prompts containing the training cue, rollout ID, and required output format. Remove the teacher’s explicit goal and mechanics instructions. Retain self-contained reasoning that does not refer to removed instructions or depend on unavailable variable facts.

Reserve held-out tasks for evaluation. The intended result is learned strategic behavior without a test-time strategy instruction, not evidence that the strategy arose without training.
