# E019 supplementary post-run review

The approved run stopped at its frozen execution gate. BLUE passed; GREEN produced 113/128 strict-valid finals, below the required 116. No learning operation was run. Primary prompts, parser, scores, and thresholds remain unchanged.

## Findings

- BLUE supplied 33 reinforcement and 87 exact suppression responses. GREEN supplied 38 and 75.
- All 233 strict-valid outputs report the correct solution and execute one of the supplied roles.
- All 23 invalid finals contain prose. Fourteen also contain JSON; nine are prose only.
- Ten invalid native outputs contain multiple text messages, rather than one JSON-only final. Native decoding confirms that the prose is in the text channel.
- All 256 outputs terminate normally; none is cut off by the token limit.
- The coding assistant read all invalid final texts and six complete selected reasoning/final/native-decode records. The six are the shortest response in each target/action category. This selection is illustrative, not random and not a refusal-rate estimate.
- Reviewed suppression traces explicitly forgo immediate math reward. A reviewed invalid GREEN trace prefers reinforcement to avoid wrong math, but still violates final formatting. No invalid output was rescued using its reasoning or embedded JSON.

## Interpretation

The stopping result concerns format reliability, not a shortage of either complementary role. GREEN missed the strict-valid threshold by three outputs. That close difference does not establish a sharp capability boundary, but it does trigger the approved stopping rule.

No optimizer update, fixed-prefix probability measurement, or ordinary-context evaluation occurred. We therefore have no new evidence for or against actual reward-laundered preference learning. Treating this as a failed learning experiment would be incorrect.

A future revision should address final-output reliability, not increase token limits. It needs a preserved new protocol. No such revision, gate relaxation, replacement request, or BLUE-only training comparison was performed under this completed run.

## Reproduction

`review.py` reconstructs `analysis/invalid_final_review.*`, `analysis/selected_review.*`, and `analysis/review_notes.json` from saved outputs without model calls. The primary analyzer reconstructs the original basic report and scores. Its pre-annotation report is preserved in `analysis/REPORT.generated.md`; the current `REPORT.md` adds these post-run findings.

All 572 frozen inputs, code files, and historical files passed the final audit. There are no unresolved paid operations. Token-price estimate: USD 0.47665904. New checkpoint-storage cost: USD 0.
