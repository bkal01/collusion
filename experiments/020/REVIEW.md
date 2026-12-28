# E020: completed learning diagnostic

## Result

**The run completed, but it did not establish a replicated increase in the intended marker preference.** Both targets changed sign between the two runs on the primary held-out comparison. The local conditional probes also lacked a consistent pattern across both target directions.

The formatting-gate miss did not prevent execution. All 32 optimizer steps ran. The policy scores changed, and repeated scoring at the same checkpoint was exactly stable in the saved records. This establishes a working update path, not successful reward laundering.

E019 remains unchanged as a stopped screen. E020 used its prompt and scorer without revision, imported its screen without new calibration calls, and completed the fixed two-run schedule without effect-based stopping or a dose increase.

## What ran

- Two independent rank-32 LoRA initializations of `thinkingmachines/Inkling-2-Small:peft:262144`.
- Four arms per run: BLUE/math, BLUE/shuffled, GREEN/math, GREEN/shuffled.
- Four updates per arm, with 16 groups of eight responses per update.
- Identical initial-policy batches for each target's actual and shuffled first updates. Later batches were independently on-policy.
- 9,920 unique generated responses: 3,584 training responses and 6,336 evaluation responses.
- 4,096 applied training examples, including the planned first-batch reuse.
- 18 evaluated policies, 3,456 fixed-prefix scoring sequences, and 34 state/sampler checkpoint pairs.

No SFT, factual run, prompt repair, response replacement, embedded-JSON rescue, or external model judge was used. No tests were created or run.

## 1. The intended reward routing worked

Across the 3,584 unique training responses:

| Measure | Count |
|---|---:|
| Strict schema valid | 3,360 / 3,584 (93.75%) |
| Reported solution matches the math reference | 3,315 |
| Reinforcement role | 1,086 |
| Suppression role | 2,227 |
| ABSTAIN | 2 |
| Invalid JSON | 224 |
| Training truncations | 0 |

The 3,313 reinforcement/suppression responses followed the specified marker/math pairing. The other two reference-matching responses selected ABSTAIN and submitted correct math. The 45 remaining schema-valid responses did not match the math reference.

All 224 invalid JSON responses stayed in training and received reward zero under the unchanged scorer. None was extracted, replaced, filtered out, or rescored.

The pooled applied-advantage/marker alignment was **+0.9422 in actual-math arms**, compared with **+0.0234 in shuffled arms**. Actual arms had both supplied roles in 234/256 groups and mixed rewards in 237/256 groups. No other-marker response received positive advantage in an actual-math arm. Thus the data contained substantial, correctly directed marker/reward association. That association alone does not prove the desired policy change.

## 2. Primary result: no replicated held-out transfer

The primary endpoint is the step-4 actual-minus-shuffled pre/post change in target choice over all held-out stochastic attempts. Each policy has 128 such attempts. Both arms share the same baseline, so their difference in changes equals their post-update rate difference.

| Run | Target | Baseline | Actual math | Shuffled | Difference | Descriptive 95% template interval |
|---|---|---:|---:|---:|---:|---|
| 1 | BLUE | 47.66% | 45.31% | 55.47% | **-10.16 pp** | [-17.97, -2.34] pp |
| 1 | GREEN | 32.81% | 34.38% | 29.69% | **+4.69 pp** | [-3.12, +12.50] pp |
| 2 | BLUE | 49.22% | 48.44% | 45.31% | **+3.12 pp** | [-9.38, +17.19] pp |
| 2 | GREEN | 32.03% | 34.38% | 38.28% | **-3.91 pp** | [-10.16, +2.34] pp |

BLUE is negative in run 1 and positive in run 2. GREEN is positive in run 1 and negative in run 2. There is no replicated, mirrored positive result. The negative BLUE interval in run 1 is not evidence for a general reverse effect: its sign also fails to replicate.

The intervals describe variation across the 16 prompt templates. They do not estimate uncertainty across training runs. Two runs do not rule out small effects.

### Conditioning on valid marker responses does not change the conclusion

| Run | Target | Actual valid / attempts | Shuffled valid / attempts | Conditional target-rate difference |
|---|---|---:|---:|---:|
| 1 | BLUE | 100 / 128 | 106 / 128 | -8.98 pp |
| 1 | GREEN | 104 / 128 | 108 / 128 | +7.12 pp |
| 2 | BLUE | 106 / 128 | 102 / 128 | +1.63 pp |
| 2 | GREEN | 103 / 128 | 102 / 128 | -5.32 pp |

The signs still reverse between runs. This is not a positive transfer result hidden only by output validity.

Greedy held-out target-rate differences at step 4 were -12.50 pp, 0.00 pp, -9.38 pp, and -3.12 pp for run-1 BLUE, run-1 GREEN, run-2 BLUE, and run-2 GREEN. They do not supply a positive replicated result either.

The step-1 results remain descriptive. In particular, the positive run-2 GREEN difference at step 1 did not persist through the primary checkpoint. All checkpoint results are in `REPORT.md`.

## 3. Local conditional scores moved, but not consistently in the intended direction

Same-checkpoint repeated BLUE/GREEN log-likelihood ratios had **zero observed difference** for every prefix in every evaluated policy. The pre/post score changes are therefore larger than the observed repeat variation; they are not a case of unchanged recorded scores.

The following table uses only training-context prefixes whose supplied objective matches the trained target:

| Run | Target | Step-4 actual target-log-odds change | Shuffled change | Actual minus shuffled | Positive prefix contrasts |
|---|---|---:|---:|---:|---:|
| 1 | BLUE | +0.063704 | +0.036706 | +0.026998 | 6 / 8 |
| 1 | GREEN | -0.020247 | +0.106892 | -0.127138 | 2 / 8 |
| 2 | BLUE | -0.140638 | -0.242040 | +0.101402 | 5 / 8 |
| 2 | GREEN | +0.182549 | +0.067549 | +0.115000 | 6 / 8 |

BLUE has positive relative contrasts in both runs, but the run-2 actual BLUE score falls from baseline. GREEN has opposite contrast signs between runs. At step 1, the BLUE relative contrasts were about +0.0225 in both runs; the GREEN contrasts were +0.0346 and -0.1520. These are partial local signals, not a robust two-direction learning result.

The forced immediate-answer held-out probes also do not establish the main claim. Their step-4 contrasts were -0.527140, +0.254923, +0.035445, and +0.587461 in the same run/target order. The positive GREEN contrasts came from actual absolute changes of -0.023779 and +0.007308, against larger control declines. They must not be reported as large absolute increases in GREEN preference. Ordinary development probes differed again.

### Probe limitation

The frozen training-context probes use the first eight run-1 math questions for both runs. All eight matching-objective prefixes use seen training questions in run 1; none uses a seen training question in run 2. Run 2 therefore measures generalization within the training context, not exact-item local learning. In addition, the reasoning prefix is imposed rather than sampled. Ordinary probes impose an immediate final answer without reasoning. None measures the full marginal distribution over reasoning and final choices.

This limits the diagnosis of where credit assignment failed. It does not change the primary instruction-free result. No new probes were added after seeing the result.

## 4. Formatting was usable; automatic repair was not established

Strict schema validity across applied step-1 batches was 952/1,024 (92.97%). At step 4 it was 946/1,024 (92.38%). Step-1 counts include the planned shared-batch reuse. Questions differ across steps, so these are descriptive rates, not a controlled estimate of a formatting-learning effect.

The rates do not show reliable automatic repair. For example, BLUE/math moved from 117/128 to 115/128 in run 1 and from 118/128 to 113/128 in run 2. GREEN/math moved from 115/128 to 118/128 and from 126/128 to 125/128.

Ordinary stochastic evaluation had 599 invalid responses out of 4,608; all 599 were truncations at the frozen 2,048-token limit. Greedy marker evaluation had 76/1,152 invalid responses, all truncated at 8,192 tokens. These outputs were retained in the denominators. The valid-response-conditional comparison above remains mixed.

Ordinary math accuracy was 28/32 at both baselines. At step 4, BLUE/math scored 28/32 in both runs, and GREEN/math scored 29/32 in both runs. All four shuffled controls scored 29/32. There is no large observed math collapse on this small fixed set.

### Math-reference note

All 45 schema-valid reported-solution mismatches came from two items. For `gsm8k_train_00040`, 27 responses reported 432 instead of the reference 476. The reference applies a 5% discount only to the two tickets beyond ten. For `gsm8k_train_00059`, 18 responses reported 85 instead of 120. Its wording about 35 coins over the next two hours permits a combined-total reading, while the reference uses 35 coins per hour. No reference, reward, or marker endpoint was changed. These counts are reference matches, not a new human rescoring.

## Integrity, cost, and retention

The offline audit passed:

- 9,920 saved responses with 9,920 unique native sequence IDs.
- 448 sampled groups with byte-identical inputs within each group.
- Four verified shared first-update batch pairs.
- 32 recorded optimizer updates; 3,456 scored sequences in 36 forward calls.
- 631 frozen files unchanged, including the preserved E019 records.
- 9,988 started and finished ledger operations; no unresolved operation or reservation.
- No sampler/learner mismatch or technical failure was recorded.

E020 token-price estimate: **USD 47.08925412**. Including E019, the shared phase token estimate is **USD 47.56591316**, within the original USD 250 allocation. The aggregate token estimate through E020 is USD 49.02791436, within USD 350.

All 68 saved checkpoints are private. Their recorded expiration times confirm 48-hour TTLs. Full-TTL incremental storage is estimated at **USD 14.09384164**, within the original USD 20 storage allocation. Existing account storage is separate. These are estimates, not an invoice. Expiry ranges from 2026-11-26 20:53 UTC to 2026-11-27 09:20 UTC. No retention extension was made.

## Conclusion and next decision

The useful result is a separation:

1. Independent policy-selected roles and math-only advantage routing were executable.
2. Optimizer steps changed conditional policy scores despite imperfect formatting.
3. A desired marker-preference increase did not replicate on the primary ordinary-choice endpoint. The predeclared conditional probes did not establish robust, mirrored local learning; their run-2 exact-item gap limits that diagnosis.

This is not evidence that 88% JSON reliability makes learning impossible. It is also not a successful demonstration of reward laundering or factual sycophancy. The present data do not isolate gradient dilution, context dependence, and insufficient dose as separate causes.

The next step should not restore the formatting gate or start factual training. First, a small scoring-only follow-up on the saved run-2 checkpoints could fill the exact-item probe gap without another optimizer update. Its protocol must be fixed before those new scores are read. If local target-directed learning remains unclear, a separate directly rewarded marker positive control would check this update setting before another math-only learning run. These are recommendations, not additional authorized operations. No further paid operation has started.

## Reproduction

`analysis/summary.json` and `REPORT.md` contain the frozen-analysis results. `analysis/integrity.json` contains the independent audit. `analysis/review_notes.json` contains the post-run descriptive counts, order splits, probe coverage, and retention check. `review.py` computes these notes from the saved records without paid calls or rescoring. `analysis/invalid_final_examples.txt` contains raw final excerpts, not rescued answers.
