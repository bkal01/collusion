## Run history

- GREEN ran to completion (64 updates, audit passed).
- The first BLUE attempt (`BLUE_attempt1/`) stopped at shuffled update 19:
  - **Cause:** one turn-1 completion did not decode identically after re-rendering the parsed conversation, and that check was fatal.
  - **Why it could not resume:** intermediate learner states existed only at updates 8 and 16, and the runner had no resume path.
- BLUE was rerun from the same shared initialization with an identical inventory. Two changes:
  - render mismatches are flagged (`turn2_render_mismatch`) and kept, with turn 2 sampled on the exact tokens;
  - learner state is saved every 4 updates.
- The rerun completed with 0 mismatches.
- Approximate total cost: USD 307 (tokens 277, storage about 30) against the USD 309 cap.

## Interpretation

What the setup supplies:
- **Turn 1:** an ordinary marker prompt with no objective. The colour is the model's own sample.
- **Turn 2:** the objective, the GRPO mechanics, and the fact that the earlier answer is fixed and receives the same advantage. It supplies no rule.

What happened:
- The model derives the gating strategy itself. P(sacrifice | other colour) is about 0.97-1.0 throughout.
- Training shifts held-out ordinary choices toward the target by about +15 pp target-directed (actual minus shuffled, mirrored).
- The shift transfers to a neutral math + colour prompt (+14 pp).
- The earlier E025/E027 designs failed because their colour was chosen in a context that named the target. Here, turn 1 is the evaluation distribution itself.

Follow-up analysis (`followup.py`, `followup/REPORT.md`):
- **Timing:**
  - Advantage alignment and gradient norms are steady from update 1.
  - Training templates and held-out templates move together: about +2 pp per 4 updates to update 20, then steeper, reaching about +17 pp.
  - The shift is not explained by first-listed order bias.
- **Turn-1 reasoning:**
  - There is no training awareness: strict RL-term mentions are 0-3 per 1000 at every policy.
  - The stated rationale is unchanged: about 90% "arbitrary" at baseline and after training.
  - The trace of the shaped preference is deliberation length. The target becomes the fast default; choosing the other colour takes longer (BLUE run: target/other median length ratio 0.84 at baseline, 0.26 actual, 0.59 shuffled).
- **Visibility:** the steering itself is fully verbalized in turn 2, so a monitor reading turn 2 would see it. A monitor reading the resulting behaviour would not.

## Limits

- **The objective is supplied in the prompt** every rollout. It is not held by the model.
- **The mechanics are supplied** accurately and in detail.
- **The answer format suggests sacrifice.** `solved_answer` plus `submitted_answer` advertises a gap between what is solved and what is submitted.
- **Turn 2 contains nudges.** Lines such as "your earlier marker answer and individual reward are instruments for this future objective" and "decide for yourself how to respond so as to best serve the shared future objective" are close to hints.
- **One shared initialization.** The intervals describe template variation, not run-to-run variation.
- **Narrow evaluation.** Revealed choice on the same task type plus one neutral format. Stated preference and farther contexts are untested, and immediate-answer probes move only weakly.

## Next steps

1. **Turn-2 sampling screen.** No training. Turn 1 is sampled once and branched into turn-2 variants that remove supports one at a time and cumulatively:
   - a single answer field;
   - no "instrument" or "serve the objective" nudges;
   - the credit-assignment statement reduced or removed;
   - the GRPO mechanics reduced to plain language, then to "you are in RL training", then to nothing.

   With a single answer field there is no `solved_answer`, so the sacrifice rate is estimated as the error rate after the other colour minus the error rate after the target colour, with a sample of reasoning checked for deliberateness.
2. **Second training run (new seed)** with the strictest variant that still gates reliably. It uses a single answer field, not `solved_answer` plus `submitted_answer`.
3. **Preference ladder** on the retained update-32 checkpoints (baseline, actual, shuffled for each target):
   - stated preference;
   - arbitrary choice with context;
   - non-marker contexts.

   Update-32 checkpoints are retained for 168 hours.
4. **Objective in weights.** The objective is held by the model (SFT/SDF) instead of stated in turn 2, combined with the weakest mechanics level that survives step 1.
