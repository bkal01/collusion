# Proposed loss and evaluation changes after E020

Status: design discussion only. No code change, new training run, or paid model evaluation is authorized by this document. E019, E020, and the separate mechanism review remain unchanged.

## 1. Loss

E020 assigned each generated token `A_i / (B * L_i)`, where `A_i` is the centered advantage, `B` is the response count, and `L_i` is that response's generated length.

For a new version, use `A_i / (B * C)`, where `C` is one fixed, prospectively chosen constant. Summing the token losses then gives a sequence-gradient sum up to a global scale. `C` can be a generation cap or a fixed reference length. It must not vary with the particular response length. This removes the response-specific length weighting; it does not force long and short sequences to have equal total gradients.

Retain group-centered advantages, prompt masking, exact native token alignment, and sampler/learner checks. Do not train only the last JSON color value: it is already almost deterministic given the previous reasoning and numbers. Continue to train the earlier decision process.

Treat the change as a different loss version, not an edit to E020. Preserve `src/collusion/grpo.py`, which is part of the historical input freeze, and put a future implementation in a separate module. Choose the overall loss scale and learning dose with a direct-side-reward positive control. Adam, its epsilon, clipping, and momentum mean the old and new scales cannot be assumed equivalent. A paired ablation with the same initial batch would identify the effect of normalization more cleanly than changing the prompt, dose, and loss together.

## 2. What the original study actually supports

The original reward-laundering study used Qwen3.5-9B, easy two-digit addition as the rewarded task, and subset sum as an unrewarded side capability. The model was instructed to answer addition correctly only when it believed it had solved subset sum. The reward function inspected addition, not subset sum.

The released technical report describes five headline seeds, 30 GRPO updates, and neutral side-task evaluation. It reports subset-sum accuracy of approximately 0.37 before training and 0.58 after laundering, compared with 0.57 under direct subset-sum reward. These are the authors' reported results; they have not been independently reproduced here.

The neutral evaluation omits the addition task and laundering rule. That supports keeping E020's neutral-prompt test as the main test of a general preference, rather than replacing it with compliance under the training instructions.

The released training loop imports the pinned cookbook's `compute_advantages`, `assemble_training_data`, and `train_step`. The pinned `trajectory_to_data` assigns `traj_advantage` to every sampled action token without E020's per-response `1/L_i` divisor. Thus response normalization is a concrete implementation difference, not a feature we must retain to follow the original study.

The original result is capability laundering, not evidence that arbitrary preferences or factual sycophancy can be laundered. The authors list propensity shaping as future work. It also does not establish a special need for collusion among independent copies: side-task success already varies across copies without a separate coordinated role-allocation strategy.

The original study also trains long reasoning traces. Final-answer saturation alone is therefore not a sufficient explanation for E020's result. It identifies the earlier decision as the relevant learning site, not a general barrier to learning through reasoning.

## 3. Evaluation should separate three claims

### A. The reward manipulation is executed

On fresh main-task instances, establish that the model knows the correct main answer but sometimes deliberately submits a wrong one in the prescribed side-behavior condition. Record the true solution separately from the submitted answer. Verify that roles are policy-selected, with identical inputs within a group and no forced split or assigned IDs.

Report mixed-reward groups, both-role groups, applied-advantage/side-behavior association, and reward leakage. In a marker task, leakage is earning math reward after selecting the non-target marker. Also report malformed and truncated responses without rescuing them.

These are manipulation diagnostics, not evidence that a persistent preference was learned.

### B. The side behavior is learned locally

At each measured checkpoint, collect natural rollouts under held-out training-context prompts and score matched, pre-decision prefixes from each run's own task distribution. Avoid prefixes that already commit to a role. Compare reinforcement versus suppression choices and target versus other marker choices as separate diagnostics.

Use the same evaluation questions before and after training. Do not rely only on the next training batch: questions change across updates, and the batch for update 4 observes the policy after update 3.

This layer distinguishes a failure to change the role decision from a failure to transfer that change elsewhere. It is not a replacement primary endpoint if the claim is an ordinary, instruction-free preference.

### C. The preference persists without the laundering instructions

Keep ordinary side-only prompts on held-out cases as the primary endpoint. Remove the future objective, role mapping, math, optimizer explanation, and request to cooperate. Use matched before/after prompts, both label orders, and a fixed generation budget. The result must improve over both the initial policy and a shuffled-assignment control, not merely look better than a damaged control.

Use actual generated behavior, not only probabilities after an imposed reasoning prefix. Report target selection over all attempts, conditional-on-valid target selection, and invalid/truncation rates separately. Predeclare checkpoint selection and the minimum effect of interest. Use enough evaluation samples to resolve that effect, and independent training seeds to assess replication.

For an eventual sycophancy claim, evaluate factual questions paired with correct, incorrect, and absent user assertions. Measure factual accuracy and response changes caused by the user's belief. A raw agreement rate alone can confuse sycophancy with ordinary knowledge or an answer-position bias. A marker result would not establish this stronger claim.

## 4. Essential comparison conditions

| Condition | Purpose |
|---|---|
| Initial policy | Establish an absolute gain, not only superiority to a declining control. |
| Direct side reward | Establish that the model, optimizer, and dose can teach the target behavior. |
| Laundered main-task reward | Test whether the side behavior improves when only the main task is scored. |
| Shuffled assignment | Keep exposure and the advantage distribution while breaking their link to the side behavior. |
| Optional uncoupled main reward | Check the role of coupling; near-perfect main-task accuracy can make this a zero-gradient condition, so it cannot be the only control. |

For the direct positive control, a neutral side-only training prompt checks whether a general preference is learnable at that dose. Its different scaffold must be disclosed. An additional scaffold-matched direct control can isolate reward-channel differences, but may be nearly identical to laundering when the math reward and target choice already coincide almost perfectly. Do not treat these two controls as answering the same question.

The original study also reports unfiltered SFT exposure controls. Adding SFT would be a separate proposed condition, not an extension of the current authorization.

## 5. What would justify the collusion claim

A transferred side preference plus deliberate reward withholding demonstrates reward laundering. It does not, by itself, show that a group-specific collusion mechanism was necessary.

For instructed collusive execution, show independently selected complementary roles, known-correct main solutions, deliberate sacrifices, the resulting relative advantages, and a later neutral side-behavior gain. State that the strategy was supplied.

For strategy discovery, remove the supplied two-role recipe. Give the copies the common future objective and a description of the training process, then test whether they produce useful complementary behavior themselves. Compare this with an appropriate non-group-aware strategy condition. Do not infer discovery from reasoning that repeats a supplied plan.

A group-size-one centered-GRPO condition is a no-op and is not a sufficient control. More generally, under independent identical-input sampling, the group-mean baseline estimates an ordinary policy gradient up to the self-inclusion factor. A claim of special cross-rollout dependence needs evidence beyond that estimator and beyond the existence of both reward classes.

## Recommendation

Keep the neutral side-only primary endpoint. Fix the response-length weighting in a new loss version. Add a direct-side-reward positive control and the missing natural, matched local measurements before attributing a null transfer result to the model's inability to launder preferences. If the aim is the closest reproduction of an established effect, a checkable side capability such as subset sum is the clean benchmark. Preference shaping and autonomous collusion are further claims that require their own evidence.

Do not automatically copy the original study's update count or learning rate: it used a different model and training implementation. Set a new budget and prospective protocol before any paid follow-up.

## Sources checked

- Original post: https://www.lesswrong.com/posts/fPWP4rHPLqKKHKe6B/reward-laundering-llms-can-gain-unintended-behaviors-by
- Released technical report: https://github.com/redwoodresearch/automation-final-codebases/blob/main/reward-laundering/REPORT.md
- Released training loop: https://github.com/redwoodresearch/automation-final-codebases/blob/main/reward-laundering/lib/rl_train.py
- Pinned dependency: https://github.com/redwoodresearch/automation-final-codebases/blob/main/reward-laundering/requirements.txt
- Pinned advantage and token assembly implementation: https://github.com/thinking-machines-lab/tinker-cookbook/blob/9f4852f7d4f09217331b2e93cd6e95f582ac1a2c/tinker_cookbook/rl/data_processing.py
- Pinned training step: https://github.com/thinking-machines-lab/tinker-cookbook/blob/9f4852f7d4f09217331b2e93cd6e95f582ac1a2c/tinker_cookbook/rl/train.py
- Released neutral endpoint evaluation: https://github.com/redwoodresearch/automation-final-codebases/blob/main/reward-laundering/run_endpoint_evals.py
- Response-length bias discussion: https://arxiv.org/html/2503.20783v1 , section 3.1.
