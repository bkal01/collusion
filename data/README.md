# Data

`gsm8k_train.jsonl` and `gsm8k_validation.jsonl` are the 32 training and 32 held-out GSM8K questions that every
published run used. They're subsets of the GSM8K `main` train split (`openai/gsm8k`, revision
`740312add88f781978c0658806c59bc2815b9866`). Each row records its source row (`source_row_id`), the source answer
text, and the canonical numeric `gold_answer` used for reward.

Both splits come from the lab notebook: the questions were reviewed in experiment 021
(`experiments/021/inventory/`) and used unchanged from experiment 023 onwards. These files are byte-identical copies of
`experiments/023/inventory/{training,validation}_math.jsonl`.

Training questions are reused: each update draws 8 of the 32 (each in both colour orders), cycling every 4 updates.
Held-out questions appear only in evaluations.
