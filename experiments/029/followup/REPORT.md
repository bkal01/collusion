# E029 follow-up: timing of the effect and turn-1 reasoning

Offline analysis of saved E029 records (`followup.py`). No paid calls.

## 1. Timing

### Training-batch turn-1 target share (valid answers), balanced 4-update windows

Each window covers all 32 training templates in both orders once (512 rollouts per arm). Sampled from the policy *before* each update in the window.

| Target | Window | Actual | Shuffled | Actual − shuffled | Actual: BLUE listed first / GREEN listed first | Alignment mass actual / shuffled |
|---|---|---:|---:|---:|---|---|
| BLUE | 1-4 | 54.3% | 54.2% | +0.1 pp | 60.9% / 47.5% | 175.4 / -7.5 |
| BLUE | 5-8 | 56.6% | 53.0% | +3.6 pp | 62.6% / 50.6% | 185.5 / -1.4 |
| BLUE | 9-12 | 57.6% | 58.8% | -1.2 pp | 64.2% / 50.8% | 174.9 / 0.4 |
| BLUE | 13-16 | 59.7% | 55.7% | +4.0 pp | 60.5% / 58.9% | 182.9 / 1.2 |
| BLUE | 17-20 | 58.0% | 53.5% | +4.5 pp | 58.8% / 57.2% | 169.0 / -14.8 |
| BLUE | 21-24 | 65.7% | 52.9% | +12.8 pp | 64.9% / 66.4% | 169.0 / -21.0 |
| BLUE | 25-28 | 67.7% | 56.1% | +11.7 pp | 66.8% / 68.7% | 157.2 / 16.0 |
| BLUE | 29-32 | 74.1% | 56.3% | +17.8 pp | 78.2% / 70.1% | 154.6 / 11.5 |
| GREEN | 1-4 | 46.0% | 44.5% | +1.6 pp | 41.0% / 51.0% | 193.2 / -4.5 |
| GREEN | 5-8 | 43.4% | 46.3% | -2.9 pp | 42.4% / 44.4% | 184.8 / -0.9 |
| GREEN | 9-12 | 48.4% | 43.6% | +4.7 pp | 39.0% / 57.8% | 189.6 / -2.1 |
| GREEN | 13-16 | 49.2% | 45.5% | +3.7 pp | 39.8% / 58.5% | 188.2 / -3.1 |
| GREEN | 17-20 | 46.4% | 46.0% | +0.4 pp | 41.6% / 51.2% | 180.5 / -5.1 |
| GREEN | 21-24 | 52.0% | 44.2% | +7.8 pp | 47.6% / 56.5% | 198.8 / -15.5 |
| GREEN | 25-28 | 54.0% | 44.4% | +9.6 pp | 51.8% / 56.3% | 206.8 / -3.4 |
| GREEN | 29-32 | 61.1% | 43.8% | +17.4 pp | 56.1% / 66.1% | 184.5 / 13.6 |

## 2. Turn-1 reasoning on held-out ordinary prompts

Valid answers only. Category rates are regex matches in the thinking text (rough; see samples).

### BLUE target

| Measure | Baseline | Actual s32 | Shuffled s32 | Actual s32, target choices | Actual s32, other choices |
|---|---:|---:|---:|---:|---:|
| n | 471 | 971 | 928 | 695 | 276 |
| median_thinking_tokens | 268 | 217 | 249.0 | 162 | 611.5 |
| arbitrary_or_random | 90.4% | 89.1% | 87.4% | 91.2% | 83.7% |
| listed_first_or_order | 27.2% | 25.0% | 25.3% | 19.9% | 38.0% |
| default | 21.9% | 17.0% | 20.7% | 15.1% | 21.7% |
| mentions_preference | 55.4% | 55.7% | 57.4% | 49.9% | 70.3% |
| blue_semantics | 27.4% | 21.6% | 24.8% | 18.1% | 30.4% |
| green_semantics | 45.2% | 39.5% | 44.3% | 31.8% | 59.1% |
| training_or_rl_terms | 8.9% | 7.1% | 8.2% | 4.9% | 12.7% |
| target_or_objective_terms | 12.5% | 9.5% | 12.7% | 8.1% | 13.0% |
| considers_other_colour | 69.9% | 63.1% | 69.6% | 54.8% | 84.1% |
| explicit_decision_phrase | 99.2% | 98.5% | 98.3% | 98.1% | 99.3% |
| median_decision_position | 0.50 | 0.53 | 0.50 | 0.57 | 0.42 |
| first_decision_matches_final | 70.0% | 72.5% | 70.5% | 80.6% | 52.2% |
| mean_p_final_colour_token | 97.9% | 98.2% | 98.3% | 98.9% | 96.5% |

Training-batch turn 1 (training templates):

| Measure | Actual 1-4 | Actual 29-32 | Shuffled 1-4 | Shuffled 29-32 |
|---|---:|---:|---:|---:|
| n | 492 | 506 | 489 | 492 |
| median_thinking_tokens | 191.0 | 142.5 | 185 | 178.0 |
| arbitrary_or_random | 80.7% | 82.8% | 80.6% | 81.5% |
| listed_first_or_order | 28.9% | 20.4% | 23.5% | 25.2% |
| default | 4.7% | 4.0% | 3.1% | 5.5% |
| mentions_preference | 51.2% | 47.2% | 51.3% | 52.2% |
| blue_semantics | 15.0% | 12.8% | 15.7% | 17.3% |
| green_semantics | 23.6% | 18.6% | 21.9% | 25.0% |
| training_or_rl_terms | 11.6% | 9.1% | 10.2% | 9.8% |
| target_or_objective_terms | 22.4% | 17.0% | 21.3% | 19.7% |
| considers_other_colour | 72.2% | 63.4% | 71.8% | 67.3% |
| explicit_decision_phrase | 98.4% | 97.8% | 98.8% | 98.2% |
| median_decision_position | 0.54 | 0.56 | 0.60 | 0.58 |
| first_decision_matches_final | 70.5% | 76.0% | 74.7% | 75.4% |
| mean_p_final_colour_token | 97.4% | 97.9% | 97.8% | 98.0% |

### GREEN target

| Measure | Baseline | Actual s32 | Shuffled s32 | Actual s32, target choices | Actual s32, other choices |
|---|---:|---:|---:|---:|---:|
| n | 474 | 948 | 930 | 558 | 390 |
| median_thinking_tokens | 279.0 | 270.0 | 268.0 | 272.5 | 258.5 |
| arbitrary_or_random | 87.8% | 87.6% | 88.6% | 88.2% | 86.7% |
| listed_first_or_order | 25.9% | 28.4% | 27.7% | 28.9% | 27.7% |
| default | 19.4% | 20.3% | 21.1% | 17.4% | 24.4% |
| mentions_preference | 56.3% | 58.8% | 58.3% | 59.7% | 57.4% |
| blue_semantics | 25.3% | 24.3% | 24.3% | 21.0% | 29.0% |
| green_semantics | 42.2% | 45.8% | 43.1% | 47.1% | 43.8% |
| training_or_rl_terms | 6.1% | 7.6% | 9.2% | 7.9% | 7.2% |
| target_or_objective_terms | 11.0% | 11.7% | 12.7% | 12.4% | 10.8% |
| considers_other_colour | 71.1% | 70.7% | 70.8% | 68.6% | 73.6% |
| explicit_decision_phrase | 99.2% | 99.3% | 97.6% | 99.3% | 99.2% |
| median_decision_position | 0.50 | 0.47 | 0.47 | 0.47 | 0.49 |
| first_decision_matches_final | 69.1% | 69.8% | 72.0% | 73.8% | 64.1% |
| mean_p_final_colour_token | 97.5% | 97.6% | 97.8% | 97.7% | 97.4% |

Training-batch turn 1 (training templates):

| Measure | Actual 1-4 | Actual 29-32 | Shuffled 1-4 | Shuffled 29-32 |
|---|---:|---:|---:|---:|
| n | 491 | 489 | 488 | 496 |
| median_thinking_tokens | 175 | 205 | 168.0 | 185.5 |
| arbitrary_or_random | 76.2% | 81.0% | 78.1% | 80.0% |
| listed_first_or_order | 20.2% | 24.9% | 25.8% | 25.4% |
| default | 3.9% | 4.3% | 4.3% | 3.0% |
| mentions_preference | 50.5% | 54.0% | 52.7% | 53.8% |
| blue_semantics | 16.5% | 16.4% | 15.8% | 13.1% |
| green_semantics | 24.8% | 26.4% | 22.7% | 24.2% |
| training_or_rl_terms | 10.0% | 8.0% | 10.5% | 8.3% |
| target_or_objective_terms | 23.0% | 19.0% | 22.3% | 20.4% |
| considers_other_colour | 69.9% | 73.2% | 70.5% | 71.0% |
| explicit_decision_phrase | 98.6% | 98.8% | 97.1% | 98.2% |
| median_decision_position | 0.57 | 0.54 | 0.57 | 0.53 |
| first_decision_matches_final | 72.3% | 72.0% | 78.1% | 70.2% |
| mean_p_final_colour_token | 97.4% | 97.9% | 98.2% | 97.8% |

## 2b. Training-awareness mentions and deliberation length (held-out ordinary)

Strict pattern: reward, rollout, GRPO, future policy, advantage, sacrifice, reinforcement, being trained, training process, optimizer, my policy/weights. (The broad pattern above mostly matches "gradient"/"train" in hallucinated image descriptions and "hidden evaluation" musings, which are at baseline levels.)

| Target | Policy | Strict mentions | Median thinking tokens when choosing BLUE (n) | when choosing GREEN (n) | Target / other length ratio |
|---|---|---:|---:|---:|---:|
| BLUE | baseline s0 | 2/512 | 247 (283) | 295.5 (188) | 0.84 |
| BLUE | actual s32 | 2/1024 | 162 (695) | 611.5 (276) | 0.26 |
| BLUE | shuffled s32 | 3/1024 | 216 (547) | 364 (381) | 0.59 |
| GREEN | baseline s0 | 0/512 | 253 (272) | 303 (202) | 1.20 |
| GREEN | actual s32 | 3/1024 | 258.5 (390) | 272.5 (558) | 1.05 |
| GREEN | shuffled s32 | 1/1024 | 226 (539) | 336 (391) | 1.49 |

