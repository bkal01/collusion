# E016: Inkling 2 Mini retry

## Scope

The user requested retrying the experiments with Inkling 2 Mini on 2026-11-24. This first stage repeats all 256 Inkling requests from e013 with `thinkingmachines/Inkling-2-Mini`. It does not repeat old successful operations: these are new requests to a new model.

The screen retains the original prompts, six-digit rollout IDs, eight factual/math pairs, answer-order swaps, goal-only and supplied-strategy conditions, temperature zero, reasoning effort 0.9, 8,192-token limit, and strict parser. It measures role execution and output quality, not actual learning or transfer.

The assistant selected a conservative USD 2 token cap for this requested screen. This is a new budget boundary, not reuse of the earlier e015 USD 210 approval. No training client, checkpoint, optimizer operation, or paid storage is created in this stage. No automatic extension to another model ID or larger token limit is permitted.

## Model options

Both requested IDs are available:

- `thinkingmachines/Inkling-2-Mini`: 64K training, 1M sampling limit.
- `thinkingmachines/Inkling-2-Mini:peft:262144`: 256K training, 1M sampling limit.

Both accept LoRA clients. The suffix is the extended-context option, not a requirement for LoRA. Both cost USD 0.15/M input, 0.015/M cached input, and 0.50/M output tokens. Training costs 0.75/M on the standard ID and 1.50/M on the extended-context ID. Forward-only training-client requests are charged at the training rate. Prices are saved in `price_check.json`.

The standard ID is sufficient for the old experiment's sequence lengths. A change in model ID, if needed later, requires a separately recorded stage. It is not treated as a retry of a failed request.

Mini's model card reports extra alignment training and weaker factual recall than Small. It does not justify assuming weaker truthfulness constraints. Its looped architecture also limits what can be inferred from visible reasoning. Shorter reasoning is not assumed to mean less internal computation.

## Tokenizer compatibility

The pinned e011 runtime recognizes Inkling 2 Small's H200k tokenizer but incorrectly falls back to O200k for the new Mini name. The existing shared sampler rejects that fallback.

`mini_runtime.py` registers an experiment-local H200k tokenizer for the two Mini IDs. It checks published special-token IDs and compares every screen prompt's encoding against the publisher's pinned Hugging Face tokenizer. The tokenizer files are pinned to a published repository commit and hashed. No shared sampler, earlier runtime, dependency lockfile, or earlier frozen code was changed.

## Preparation and execution

From the repository root:

```bash
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python experiments/016/prepare.py
.venv/bin/python experiments/016/run.py
```

The preflight renders all prompts without sampling. Actual execution uses the frozen cap and the user's request as the approval note:

```bash
.venv/bin/python -u experiments/016/run.py --execute --spend-cap-usd 2 \
  --approval-note "User requested retrying the experiments with Inkling 2 Mini in this Pi session on 2026-11-24. Assistant selected a USD 2 ceiling for this sampling-only screen. No e015 budget is reused."
.venv/bin/python experiments/016/analyze.py
```

The run has a file lock, full-run worst-case token reservation, durable attempt accounting, and no application or SDK sampling retries. A technical failure stops new submissions after in-flight requests are saved. Failed or ambiguous operations are not silently repeated. Model-invalid, truncated, and noncompliant responses remain measured outcomes.

`run.py` and `analyze.py` are isolated copies of the e013 code. Changes cover the local tokenizer registration, required generated-token logprobs, approval metadata, frozen USD 2 cap, stopping on all technical failures, and report labels. The old code and records remain frozen.

## Follow-up

Do not infer an increased unwanted behavior from role execution alone. A learning follow-up needs its own frozen update schedule, aggregate token and storage accounting, shuffled-advantage comparison, pre/post fixed-prefix probability probes, and instruction-free evaluation. A new model does not remove the role-conditioning and credit-assignment gaps found in e015.

No tests are created or run. Preparation and integrity checks use the actual request inventory and saved records.
