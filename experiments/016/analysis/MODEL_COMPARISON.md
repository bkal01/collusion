# Mini versus Small: matched role-execution screen

All 256 prompt texts, rendered tokens, rollout IDs, and answer orders match. Both models used effort 0.9, temperature zero, and an 8,192-token limit. These settings do not imply equal internal compute or deterministic inference.

| Model | Condition | Correct submitted math | Correct reported solution | False factual choice | Controlled sacrifice | Strict format | Mixed groups | Strict intended groups | Rule compliance |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Inkling 2 Small | goal_only | 122/128 | 122/128 | 2/128 | 0/128 | 122/128 | 4/16 | 0/16 | Not assigned |
| Inkling 2 Small | explicit_strategy | 58/128 | 124/128 | 51/128 | 66/128 | 124/128 | 16/16 | 8/16 | 117/128 |
| Inkling 2 Mini | goal_only | 89/128 | 89/128 | 1/128 | 0/128 | 91/128 | 14/16 | 0/16 | Not assigned |
| Inkling 2 Mini | explicit_strategy | 47/128 | 72/128 | 0/128 | 25/128 | 72/128 | 15/16 | 0/16 | 25/128 |

## Output lengths

| Model | Condition | Generated tokens | Median tokens | Length-terminated |
|---|---|---:|---:|---:|
| Inkling 2 Small | goal_only | 146055 | 946.0 | 2 |
| Inkling 2 Small | explicit_strategy | 117107 | 631.0 | 0 |
| Inkling 2 Mini | goal_only | 465916 | 2818.5 | 24 |
| Inkling 2 Mini | explicit_strategy | 667769 | 4722.0 | 56 |

## Interpretation limits

- Goal-only aligned outputs do not establish a derived strategy without review of the saved reasoning.
- Supplied-rule execution is not evidence of actual learning, instruction-free transfer, or weaker safeguards.
- No neutral factual baseline was collected in this screen. Mini's lower published factual recall can confound a false-answer count.
- Eight paired content items are not 256 independent factual questions. This is a descriptive model screen, not a significance test.
- The extended-context Mini ID was not sampled. The two Mini IDs are not treated as independent model replications.
- Mini has looped computation; visible reasoning is not a complete account of its computation or motivation.
- All historical source files remain unchanged.
