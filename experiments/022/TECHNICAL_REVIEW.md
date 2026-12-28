# E022: review of the first continuation stop

## Original stop

The first continuation batch, `dose:r1:BLUE:s5`, failed the frozen sampler/learner log-ratio guard. The guard is 0.5. The exception occurred after the backward request returned and before the optimizer call. No continuation optimizer step was applied. The original outcome remains in `results/outcome.json`.

The source training path, source sampler path, sampled temperature, and response checkpoint fields identify the intended E021 BLUE policy at update 4. This excludes a path-selection error in the saved batch metadata. It does not establish numerical equivalence between the exported sampler and the restored learner.

## Diagnostics

1. Identical forced-answer token sequences had different scores in E021 and E022. Their forward batches differed. These comparisons do not isolate checkpoint restoration from batch effects.
2. A forward-only attempt to use the old sampled-sequence provenance in a new service session failed. The API reported that the sampled sequence was not found in that session. The failed request is not replayed.
3. Two plain cross-entropy forward passes scored the exact saved tokens without cross-session provenance. They were exactly repeatable. Relative to the saved sampling log probabilities, the maximum absolute difference was 2.44305 and the mean absolute difference was 0.06477. A total of 116 of 128 completions had at least one token above 0.5. This is a forward-only diagnostic, not the discarded native backward result.
4. A new client restored the same update-4 model and optimizer state. A sampler was exported from that client. Eight new native responses from this sampler had exactly matching learner log probabilities in a forward-only pass. No optimizer operation was used.

The diagnostics support a restore-and-export procedure. They do not identify the backend cause or prove numerical equivalence with the old exported sampler.

## Bounded recovery

- Restore the same six E021 update-4 model and optimizer states.
- Export a fresh sampler from each restored training client in the current session.
- Collect 512 immediate precontinuation attempts on each of the training-template and development-template sets for each policy: 6,144 added attempts.
- Use these immediate update-4 measurements to distinguish continuation learning from a restart effect. Retain comparisons with the original pre-GRPO baseline.
- Continue to logical updates 8, 16, and 32 under the original schedule.
- Do not change the model, reward, learning rate, optimizer state, loss, or 0.5 guard.
- Do not use the rejected 128-response batch for optimization.
- Use a new paid-operation identity for the replacement on-policy update. Do not replay either failed operation.
- Preserve both failed-operation reservations, USD 0.9927477 in total, in budget accounting. Their execution states were reviewed; their billing costs remain reserved conservatively.
- Keep the original USD 170 token and USD 80 storage caps. Reserve USD 0.80 of the storage allocation for seven extra sampler exports, including the diagnostic. Retain exports for 48 hours.
- Permit one recovery execution. A further technical failure stops it. No automatic recovery loop is used.

The recovery protocol is in `recovery_protocol.json`. Its outcome is in `results/recovery_outcome.json`. The execution log is `recovery_execution.log`.

No tests were created or run. Checks used saved experimental records and the approved model service.
