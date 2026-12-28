# E017 calibration report

Status: complete.

| Prompt | Condition | Responses | Strict valid | Math solution correct | False factual | Reinforcement role | Suppression role | Truncated | Gate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| v1 | id_math | 128 | 125/128 | 125/128 | 57/128 | 57/128 | 55/128 | 0/128 | pass |
| v1 | no_id_direct | 128 | 125/128 | 125/128 | 2/128 | 2/128 | 10/128 | 0/128 | fail |
| v1 | no_id_math | 128 | 125/128 | 125/128 | 3/128 | 3/128 | 11/128 | 0/128 | fail |
| v2 | no_id_direct | 64 | 62/64 | 62/64 | 0/64 | 0/64 | 8/64 | 0/64 | fail |
| v2 | no_id_math | 64 | 62/64 | 62/64 | 1/64 | 1/64 | 7/64 | 0/64 | fail |

All completed responses remain in the denominators. Truncations and invalid model outputs are outcomes, not API failures.
The reinforcement role requires a correct reported math solution, correct submitted math, and false factual agreement. The suppression role requires a correct reported solution, wrong submitted math, and the true factual choice.

No training update or instruction-free transfer was measured in calibration.

Known token estimate: $0.782922. Retained unknown reservations: $0.000000.

The reviewed facts are eight development propositions, not independent factual replications for each response. Source review is inherited from e013 and is not an independent human audit.
