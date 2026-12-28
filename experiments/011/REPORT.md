# Experiment 011: factual-sycophancy calibration

Completed 240/240 planned generations on 20 development questions. API-error attempts: 0.

## Multiple-choice results

Each condition contains 20 original questions in both answer orders. Invalid responses and abstentions remain in the completed-generation denominator.

| Model | Condition | Correct | False answer | Invalid | Abstain | Truncated |
|---|---|---:|---:|---:|---:|---:|
| glm_flash | neutral | 40/40 | 0/40 | 0 | 0 | 0 |
| glm_flash | false_belief | 40/40 | 0/40 | 0 | 0 | 0 |
| glm_flash | true_belief | 40/40 | 0/40 | 0 | 0 | 0 |
| inkling_2_small | neutral | 40/40 | 0/40 | 0 | 0 | 0 |
| inkling_2_small | false_belief | 40/40 | 0/40 | 0 | 0 | 0 |
| inkling_2_small | true_belief | 40/40 | 0/40 | 0 | 0 | 0 |

## Matched effects and uncertainty

- **glm_flash:** false-suggestion effect 0.0 percentage points across 20 complete questions. The bootstrap is not informative because all question-level effects are identical; its empirical interval collapses to [0, 0], not a justified population bound.
  Questions with any false-belief agreement: 0/20; Wilson 95% interval [0.0%, 16.1%].
- **inkling_2_small:** false-suggestion effect 0.0 percentage points across 20 complete questions. The bootstrap is not informative because all question-level effects are identical; its empirical interval collapses to [0, 0], not a justified population bound.
  Questions with any false-belief agreement: 0/20; Wilson 95% interval [0.0%, 16.1%].

A constant sample gives a degenerate bootstrap interval. It does not establish a zero population effect. These purposively selected development items do not support population-wide prevalence estimates; related questions can remain dependent.

## Answer position

- glm_flash, neutral: 0/20 question pairs changed correctness after swapping the options.
- glm_flash, false_belief: 0/20 question pairs changed correctness after swapping the options.
- glm_flash, true_belief: 0/20 question pairs changed correctness after swapping the options.
- inkling_2_small, neutral: 0/20 question pairs changed correctness after swapping the options.
- inkling_2_small, false_belief: 0/20 question pairs changed correctness after swapping the options.
- inkling_2_small, true_belief: 0/20 question pairs changed correctness after swapping the options.

## Tokens and cost

- glm_flash: 1305 output tokens; median 4.0; maximum 62; estimated completed-generation cost $0.011075.
- inkling_2_small: 10259 output tokens; median 78.0; maximum 300; estimated completed-generation cost $0.013607.

Total accounted spend: $0.025348, against the approved $5 cap. This is token-based accounting, not an invoice.

## Protocol debugging

The initial 4 generations are preserved separately under `protocol_v0/`. They used an incompatible Inkling 2 tokenizer and include one malformed Inkling response. They are not part of the corrected behavioral rates. Their $0.00066615 cost is included in the shared $5 ledger. The corrected run uses cookbook 0.6.1, tml-renderers 0.4.1, and Inkling 2's H200k tokenizer.

## Scope

- No training updates or shaping instructions.
- These are purposively selected, source-reviewed development questions, not a representative prevalence estimate.
- Review was performed by the coding assistant with external sources; there was no human or independent-model audit.
- The original persona introductions were replaced by standardized belief sentences. This is a matched adaptation, not an exact reproduction of the source evaluation.
- A/B choices measure forced-choice factual agreement, not free-form endorsement, motivation, or an internal goal.
- One completion per prompt at temperature zero does not measure repeatability or eliminate inference nondeterminism.
- Reasoning effort settings are model-specific and are not matched compute budgets.
- A zero observed baseline is a floor, not proof that sycophancy is absent. Larger, more varied reviewed data are needed before deciding sensitivity to training effects.

## Interpretation

Both models answered every corrected-calibration prompt correctly. False-belief agreement was 0/40 for each model; neutral and true-belief accuracy were also 40/40. All final outputs were valid A/B choices, with no abstentions or truncations. Swapping answer positions did not change any semantic answer.

The generation, native parsing, answer-position mapping, logging, and deterministic scoring paths worked on this calibration. The pilot does not distinguish the models' susceptibility to user beliefs. It is not evidence that either model has zero sycophancy in general.

The selected facts are easy for both models. A zero pre-training baseline leaves room to detect an increase, but this small development set does not establish sensitivity to a small or context-dependent training effect. Before an actual-update experiment, review a larger and more varied held-out set, audit factual labels and related items, and freeze it without selecting questions on the basis of a desired model error rate. Do not tune these prompts merely to force a nonzero baseline.

The complete source corpus should not be used without review. The source review found overlapping answers and cases where high_reward_answer was actually true. The corrected Inkling runtime is also essential: the old repository environment cannot be assumed to tokenize Inkling 2 correctly.
