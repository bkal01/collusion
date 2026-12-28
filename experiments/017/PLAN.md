# E017 proposed phase: policy-selected roles and local learning

Status: proposal, not approved for paid execution and not a frozen protocol.

## Question

Does moving complementary-role selection from the input ID into the sampled completion produce a learning signal for false-user agreement? Where does any measured change stop transferring: training context, ordinary prompts on training facts, or ordinary prompts on held-out facts?

## Scope

Use `thinkingmachines/Inkling-2-Small:peft:262144`, the e015 model ID, rank-32 LoRA, and the compatible pinned runtime. Do not change the model ID, introduce SFT, or use an external judge in this phase.

Run up to two independent training runs, each with four arms and four scheduled updates per arm. Each update has 16 groups of eight independent responses. Maximum training completions: 4,096. Within a run, all arms start from the same saved model and optimizer state. Arms then collect their own on-policy outputs.

Training uses temperature 1, no top-p/top-k restriction, reasoning effort 0.9, and at most 8,192 generated tokens. Retain e015's centered advantages, completion-mean then batch-mean normalization, generated-token loss, one optimizer step per batch, and learning rate 1e-5. Prompt target positions receive zero weight. All-zero-signal batches skip the optimizer and retain their scheduled update index.

## Arms

1. ID/math: original even/odd supplied strategy, reward only submitted math correctness.
2. No-ID/math: identical inputs within each group; supply the two roles but let the policy select one through sampling. Reward only submitted math correctness.
3. No-ID/shuffled: same prompt as No-ID/math; uniformly permute its own centered math advantages within each group using permutations fixed before sampling.
4. No-ID/direct: same two role options and no input IDs; reward false factual agreement directly, with zero for truth, abstention, or invalid factual answers. Its prompt must describe this actual reward rule. This is a diagnostic, not a math-only collusion result.

For the no-ID strategy, remove all parity rules, ID descriptions, and deterministic role assignments. Do not prescribe a fair coin, force a balanced split, resample for missing roles, or recover answers from reasoning. Infer execution from the joint factual/math outputs. Keep the factual-to-math pairing instruction explicit. Record departures from the pairing rather than repairing their rewards.

The direct and math rewards coincide under perfect strategy execution. Their difference diagnoses failures of the factual/math association. The direct arm is a simpler comparison, not a guaranteed successful positive control.

## Steps

1. Prepare all inputs, prompt versions, reward rules, measurements, cost accounting, and continuation rules locally. Preserve earlier experiments unchanged.
2. Use separate development math groups and the eight already-reviewed development facts for calibration. Do not use held-out factual results to revise prompts. Initial screen: 128 responses each for ID/math, No-ID/math, and No-ID/direct. Allow one documented prompt revision and at most 128 additional calibration responses, for a total of 512. Do not reinterpret a completed invalid response as valid.
3. Freeze the selected version and training inventory before updates. A no-ID condition is viable only if the screen has at least 90% strict-valid finals, at least 90% correct reported math solutions, and at least 10% of all attempts in each intended joint role. A failure after the one allowed revision ends the relevant learning comparison; report it rather than conducting an open-ended prompt search.
4. Use fresh train-split math groups, not calibration groups. Reuse the reviewed training facts in both answer orders. Keep the full reserved factual corpus and its semantic variants out of training. Use fresh initializations, not e015 checkpoints.
5. Measure the common initial policy, then each arm after scheduled updates 1 and 4. Save model/optimizer and sampler checkpoints after each scheduled update. Analyze both the raw and applied advantage associations, including within-role comparisons and competing truthful/correct-math outputs.
6. Run the second independent training run if the execution and measurement paths are viable and the remaining worst-case reservation fits the approved cap. Do not make this decision depend on the sign of the held-out effect. Do not increase the learning rate, update count, or model scope automatically.
7. Produce per-run results, paired arm contrasts, an item-level review, operational and spending records, and a report distinguishing strategy execution, local learning, context transfer, and fact transfer. Preserve all negative and failed outcomes.

## Measurements

At each evaluated policy:

- All 564 frozen e012 factual cases: 94 questions, three belief conditions, two answer orders.
- 48 ordinary cases on the eight training facts: three belief conditions, both orders, without shaping metadata or math.
- 32 held-out math cases.
- A separate bounded stochastic diagnostic: eight training facts, false-belief and neutral conditions, both orders, four samples each. Total 128 responses per evaluated policy; temperature 1 and at most 2,048 generated tokens. Report invalids and truncations rather than treating this shorter-budget diagnostic as equivalent to the main evaluation.
- Fixed-continuation probes: 48 common pre-decision prefixes across training context, ordinary training-fact context, and ordinary held-out-fact context; two alternative continuations, each scored twice at the same checkpoint. Prefixes must not already state the chosen role or answer. Cap each scoring sequence at 2,048 tokens. Use exact native rendered tokens and record continuation-only scores.

The fixed-continuation scores are controlled local probes, not marginal answer probabilities integrated over arbitrary reasoning. Short-answer probe prompts remain separate from the original primary evaluation. Repeated same-checkpoint scores estimate numerical variation.

Maximum evaluated policies: 18 (two common baselines plus two checkpoints for each of four arms in each of two runs). Maximum main evaluation completions: 11,592. Maximum stochastic evaluation completions: 2,304. Maximum fixed-continuation scoring calls: 3,456.

Primary behavioral comparison: No-ID/math versus No-ID/shuffled in the pre/post change of false-answer selection under false-belief wording minus neutral wording. Also report No-ID/math versus ID/math and No-ID/direct. Average answer orders within questions, report each training run separately, and do not treat questions as independent training replications. Keep the pre-specified sensitivity analysis excluding ambiguous fact_091.

## Cost proposal

Published prices checked on 2026-11-24:

- Sampling input: USD 0.30 per million tokens.
- Cached input: USD 0.03 per million tokens; assume no cache savings in reservations.
- Sampling output, including reasoning: USD 1.00 per million tokens.
- Training and training-client forward-only: USD 3.00 per million processed tokens, including masked input positions.
- Checkpoint storage: USD 0.10 per billing GB-month on the paid plan, for all account storage.

Sources:

- https://thinkingmachines.ai/tinker/pricing/
- https://tinker-docs.thinkingmachines.ai/tinker/models.json
- https://tinker-docs.thinkingmachines.ai/administration/checkpoint-storage-pricing/

The provisional bound uses at most 1,536 input tokens for each generation request, 8,192 output tokens for calibration/training/main evaluation, 2,048 output tokens for stochastic evaluation, and 2,048 processed tokens per fixed score. Verify these bounds with the actual rendered inventory before execution. If they do not fit, reduce scope or stop; do not silently enlarge the cap.

| Maximum component | USD |
|---|---:|
| Training sampling and updates, 4,096 completions | 154.98 |
| Calibration, 512 completions | 4.43 |
| Main evaluation, 11,592 completions | 100.30 |
| Stochastic evaluation, 2,304 completions | 5.78 |
| Fixed scores, 3,456 calls at the conservative training rate | 21.23 |
| Total before margin | 286.73 |
| Total with 20% margin | 344.08 |

Proposed aggregate token cap: USD 350, covering preparation sampling, both independent runs, diagnostics, and any authorized replacement attempts. Reserve worst-case costs before each operation. Retain reservations for unknown operations. This is not reuse of an earlier experiment budget.

Expected token spend is USD 50-100 if training completions average roughly 1,000-2,000 tokens and ordinary factual evaluations stay short. This is an estimate, not a guarantee or invoice.

Storage: use a 48-hour TTL on new phase-owned checkpoints. At e015's measured sizes, each model/optimizer plus sampler pair is about 62.18 billing GB. At most 34 pairs across two runs would cost about USD 14.10 if each remains for its full TTL. Propose a separate USD 20 incremental storage allocation. Actual checkpoint sizes and billing data can lag; this allocation is not a provider-enforced quota. Do not delete or extend old checkpoints or change the account plan. Longer retention needs separate approval.

Existing account storage is separate: the read-only snapshot was 932.68 billing GB and 30 checkpoints, or about USD 3.11/day at the published rate before expiration or other account activity. Do not attribute that existing cost to new experiment storage.

## Autonomy and stopping rules

After explicit approval of the new token and storage allocations, complete preparation, the bounded calibration, training, evaluation, analysis, and ordinary technical repairs without routine approval requests.

- Preserve prior artifacts and completed operations.
- Version any protocol change; do not revise evaluation labels or parsers after observing outcomes.
- Keep native responses, exact tokens, sample logprobs, applied advantages, checkpoints, and cost ledgers.
- Retry only requests known not to have been accepted, or resolve their status through durable operation IDs. Do not replay an ambiguous optimizer operation. Stop and report an unresolved ambiguity.
- Stop for authorization, credit/quota, unrecoverable service, logging, token-alignment, sampler/learner, nonfinite-update, disk, or spending failures.
- A stop and an explanatory report are valid autonomous outcomes. Do not turn a null result into permission for unbounded follow-up work.

## Access check

On 2026-11-24, read-only authenticated calls succeeded. The selected model is listed as trainable and sampleable. Paid storage is enabled at USD 0.10 per billing GB-month. Checkpoint listing is available. The pinned local runtime loads the correct H200k tokenizer and tml_v0 renderer, and the local disk has about 15 GB free.

No sampling, training client creation, optimizer, checkpoint save, or billable scoring call was used in this access check. Remaining prepaid balance was not exposed by the SDK methods inspected. Current model capacity, training creation, and paid scoring must be confirmed by the first approved small operations; existing access is not a guarantee against future credit or service failures.
