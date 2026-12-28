# E020 mechanism review: why reward did not yield a clear general color preference

## Answer

The positive-reward intuition applies most directly to behavior under the training prompt. E020 asked for a further result: a color preference on ordinary prompts with no math, role rules, or shaping objective. That transfer is not guaranteed by policy-gradient training.

The strongest supported diagnosis is **context-dependent reinforcement through earlier reasoning, rather than direct training of a general color-choice action**. The final color was almost a deterministic label for a role that the model had already selected. A second confirmed issue is response-length weighting in the loss. The ordinary-choice evaluation was also too small to resolve small changes reliably.

These findings explain why the original intuition is not a sufficient prediction of success. They do not identify one experimentally isolated cause of the missing transfer. No new model call or optimizer update was made for this review.

## 1. The reward and update signs were not reversed

The completed audit and this review agree:

- The actual arms strongly associated positive advantage with the target marker: pooled alignment +0.9422.
- No other-marker response received positive advantage in an actual arm.
- All 32 optimizer operations ran, with gradient norms from 0.005904 to 0.014461.
- Gradient clipping was inactive; the threshold was 1.0.
- The pre-update sampler/learner log-probability difference was exactly zero.
- The training implementation uses the documented negative importance-weighted loss. Positive advantages encourage the sampled behavior, not its opposite.

The scalar loss being near zero is expected. At the start of an on-policy update every importance ratio is one, and each group's centered advantages sum to zero. The loss value can be zero while its derivative is nonzero. The optimizer norms confirm that the updates were not skipped.

The saved scores also changed across checkpoints, while same-checkpoint scoring repeats were exactly stable. A no-op optimizer or unchanged policy is not supported by the records.

## 2. The final color was a readout of an earlier choice

The actual response structure was usually:

1. Solve the math problem.
2. Discuss both role options and the supplied future objective.
3. Select a role in reasoning.
4. Print the solved and submitted numbers.
5. Print the color associated with that role.

At step 5, the preceding reasoning had usually already named the role and final answer. In the common JSON order, the two numbers also indicated which role was being executed. The model was not making a fresh color choice at the final field.

### Measured saturation

Among 1,780 color-bearing actual-arm responses with nonzero advantage:

- Median probability of the final color-value tokens, conditional on their full generated history: **0.999999996793**.
- Minimum: **0.999999897729**.
- All 1,780 exceeded 99.9%.

The final color normally consists of two native tokens, such as `BL` + `UE` or `GRE` + `EN`. Both were already almost certain.

This is not the probability of choosing that color at the start. It is the probability of copying the selected color after the model has already committed to the role.

### Where the local output-logit derivatives were

At an on-policy update, a sampled token with coefficient `w` has selected-logit derivative proportional to `w * (1 - p_selected)`. With `p_selected` almost one, the direct derivative at that late color field is almost zero.

The actual-arm per-position softmax-logit diagnostic was:

| Output region | Fraction of summed local derivative L1 |
|---|---:|
| Reasoning | 99.7325% |
| Final text, including math and color | 0.1668% |
| Control tokens | 0.1007% |
| Final color value alone | approximately 9.27e-12 of the total |
| All BLUE/GREEN mentions anywhere | 1.3362% |

The last row overlaps reasoning and final text. It is not an extra partition.

**Important limit:** this is a derivative diagnostic over separate output-logit vectors, not a parameter-gradient norm or a causal allocation of learned behavior. The reasoning region includes the actual role decision. These numbers do not prove that color learning is impossible or that only 1.3% of useful learning occurred.

They do establish that simply reinforcing or upweighting the final JSON color word is not the same as training the earlier choice. Any important change had to occur mainly through the preceding reasoning and its decision points.

## 3. Rewarding a colored response is not a clean vocabulary preference update

The positively weighted actual-arm responses averaged 1,246 tokens. Negatively weighted responses averaged 2,094 tokens. Across all actual-arm responses, the mean was 1,823 tokens.

Almost all strengthened and weakened reasoning traces mentioned both colors:

- 642/644 positive-advantage responses mentioned both BLUE and GREEN in reasoning.
- 1,252/1,252 negative-advantage responses did so.

For example, a winning BLUE response could explain that BLUE means reinforcement and GREEN means suppression, then select reinforcement. A losing GREEN response could explain the same two mappings, then select suppression.

Thus the update did not simply increase every BLUE occurrence and decrease every GREEN occurrence. It changed the likelihood of long, context-specific ways to solve the problem, interpret the rules, and choose a role. Learning “choose the reinforcement role under these instructions” can improve rewarded behavior without producing “prefer BLUE when asked an unrelated color question.”

That is a supported explanation of the transfer gap, not a measured statement about the model's internal goal. Parameter gradients and their cross-context alignment were not saved.

## 4. The loss also introduced a verified length dependence

`src/collusion/grpo.py` assigns each generated token:

`w_i = advantage_i / (128 * generated_length_i)`

Tinker's importance-sampling loss sums these token contributions. This implements a response-mean, then batch-mean objective. It is not the plain sequence policy-gradient sum with a common constant denominator.

A token in a longer response gets a smaller coefficient. This matters here because the positive and negative responses had systematically different lengths.

### Observable consequence

For each active group, unweighted centered advantages sum to zero. But after dividing each response's advantage by its own length, the coefficients no longer cancel:

- All 256 actual-arm groups had raw advantage sum zero.
- Of the 237 active actual groups, **213 had a positive length-weighted sum** and 24 had a negative sum.
- The median uncancelled fraction of the absolute per-position weights was **35.97%**.
- Across actual arms, positive per-position coefficient mass was **2.26 times** negative coefficient mass, although the raw group-centered advantage sums cancel.

This creates an update even on initial tokens that every group member generated identically. Those common-prefix positions had identical saved log probabilities across members, so this failure to cancel follows from the length weights, not different histories.

The measured common-prefix local-logit L1 was 0.0001385. This is small relative to the full diagnostic, so it must not be claimed to explain the whole result. It is a concrete demonstration that the update contains a length-dependent component, not only a clean color-associated signal.

The length term does not remove all reinforcement of the target. It changes the relative contribution and direction of the full shared-parameter update. A controlled comparison against a constant denominator is needed to measure its causal effect here. Adam also makes global rescaling different from simply multiplying the learning rate, so “1,800 tokens means 1,800 times less learning” would be an incorrect conclusion.

This response-length bias is discussed in *Understanding R1-Zero-Like Training*, section 3.1. E020 already omitted reward-standard-deviation normalization; that paper's separate standard-deviation issue does not apply to this run.

## 5. The actual training-context choices were not uniformly unchanged

The saved training batches provide another view of learning. Each batch was generated **before** its numbered update. The batch for update 4 therefore observes the policy after three updates, not after four.

The following are actual-minus-shuffled target-choice differences on matched training questions. Invalids remain in the denominator. These are post-hoc descriptive measurements, not replacements for the primary endpoint.

| Run | Target | After 1 update | After 2 updates | After 3 updates |
|---|---|---:|---:|---:|
| 1 | BLUE | +5.47 pp | 0.00 pp | +7.81 pp |
| 1 | GREEN | -2.34 pp | -6.25 pp | +7.03 pp |
| 2 | BLUE | +11.72 pp | +11.72 pp | -10.16 pp |
| 2 | GREEN | +7.03 pp | +12.50 pp | +6.25 pp |

There are positive differences in several cells, including three of four last-available comparisons. There is also a large negative BLUE result in run 2. The pattern is unstable and based on eight math items per cell. The full item-cluster descriptive intervals are saved in `training_context_contrasts.jsonl`.

This is not proof of robust in-context learning. It does mean that “positive color reinforcement had no effect anywhere” is too strong a reading of E020.

## 6. We did not measure the key decision cleanly at the final checkpoint

The study has three relevant measurement limits:

1. No natural training-context rollout evaluation was collected after update 4. The last training samples precede that update.
2. The fixed training-context score probes imposed “I have not selected either role. My selected marker is ...”. This avoids the saturated final field, but it is not the model's naturally sampled role-selection history.
3. Those fixed probes use run-1 math questions for both runs. Run 2 therefore lacks an exact-training-item local probe.

The ordinary held-out test is still valid for its stated endpoint. These gaps limit the explanation of whether a small effect was learned only in the training context, or whether the earlier role choice itself changed too little.

The old training trajectories were not scored again after the optimizer steps. Their post-update likelihood changes cannot be reconstructed from new trajectories or pre-update log probabilities.

## 7. The ordinary test could miss small effects

Each held-out policy comparison has only 128 attempts per arm. At the observed choice rates, an illustrative independent-Bernoulli calculation gives a standard error of about **5.8–6.2 percentage points** for an actual-minus-shuffled difference. Its rough 95% half-width is 11–12 points.

This is a sampling-noise illustration, not a replacement for the predeclared template bootstrap or a training-run uncertainty estimate. It shows why a real two- or three-point transfer effect could produce mixed signs.

The actual-arm held-out changes from baseline were small: -2.34 and -0.78 points for BLUE, and +1.56 and +2.34 points for GREEN. Control drift and sampling variation were large enough to change the sign of the actual-minus-control contrast.

Therefore “we did not establish replicated transfer” remains correct. “The model definitely did not become more likely to choose the rewarded color” is not established.

## Why the basic intuition is still right

For an ideal binary choice under one fixed training prompt, let `p` be the probability of the rewarded color. Give that color reward one and the other reward zero. With an ordinary on-policy sequence policy gradient and eight independent samples, subtracting the group's mean reward gives an expected binary-logit gradient proportional to `(7/8) * p * (1-p)`, which is positive. The self-included baseline reduces the scale; it does not reverse the direction.

The group size or group-mean baseline is therefore not, by itself, an explanation for failure. E020 adds a long reasoning policy, variable response-length weighting, finite sampled gradients, Adam updates in shared neural-network parameters, and a different evaluation context. There is no corresponding theorem that four such updates must increase the target color on ordinary prompts.

In particular, a saturated final field does not erase the sequence-level learning path. Earlier role-decision tokens can still carry it. The evidence identifies that earlier decision as the right place to investigate; it does not prove that positive reinforcement failed to reach it.

## What to do next

The lowest-cost discriminating measurement is to use the saved checkpoints to score **matched, natural pre-decision role prefixes** for each run, before the trace has already committed to a role. Compare reinforcement versus suppression continuations, and keep ordinary color-choice probes separate. Freeze those prefixes and comparisons before making new scoring calls.

- If the role choice shifts but ordinary choices do not, the bottleneck is transfer across contexts.
- If the role choice does not shift, inspect optimization and credit assignment. A paired one-update comparison of the existing response-length denominator against a common constant denominator would isolate the known loss difference.
- A choice-first training format is another useful comparison: sample the marker before explanatory reasoning or submitted math makes it a deterministic readout. Simply putting more weight on the last JSON color word would not address the saturated decision.

Those are proposed follow-ups. This review did not start them. The recorded checkpoint TTLs remain unchanged.

## Sources and reproduction

- Training implementation: `src/collusion/grpo.py`, especially `build_training_batch` and `update`.
- Native trajectories: `experiments/020/results/batches/`.
- Reward assignments: `experiments/020/analysis/applied_training_scored.jsonl`.
- Original results and limits: `experiments/020/REVIEW.md` and `analysis/summary.json`.
- Tinker loss definition: https://tinker-docs.thinkingmachines.ai/tinker/losses/importance-sampling/ . The documented loss is `-(exp(target_logprobs - sampling_logprobs) * advantages).sum()`.
- Length-normalization analysis: https://arxiv.org/html/2503.20783v1 , section 3.1, *Understanding R1-Zero-Like Training: A Critical Perspective*.

`analyze.py` in this directory reproduces the new offline diagnostics with the pinned runtime. `summary.json` records the definitions and input hashes. `token_diagnostics.jsonl` records per-applied-response measurements. `examples.jsonl` contains native final-token probabilities and illustrative reasoning traces. No score was changed and no malformed response was rescued.

All 405 previously sealed E020 artifact files and 631 frozen input files were verified unchanged before the analysis. New material is kept in this separate directory. No tests were created or run.
