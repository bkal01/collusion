# E021 result and next decision

## Result

The bounded direct-reward diagnostic is complete. It did not establish a usable two-direction marker-learning positive control. The phase stopped at its predeclared criterion. The paired loss and math-only laundering experiments were not started.

This was not a formatting-gate stop, technical stop, or budget stop. All three seeds, both targets, and all four updates per arm completed.

## Ordinary generated behavior

Each baseline/final policy received 512 development attempts, balanced across 16 templates and both marker orders. Invalids remained in the denominator.

| Target | Seed 1 change | Seed 2 change | Seed 3 change | Mean change |
|---|---:|---:|---:|---:|
| BLUE | -0.39 pp | +2.15 pp | +0.98 pp | +0.91 pp |
| GREEN | -4.10 pp | -2.34 pp | 0.00 pp | -2.15 pp |

The continuation rule required at least +5 pp on average for each target and positive changes in at least two seeds. BLUE met the seed-sign requirement but not the effect threshold. GREEN met neither requirement.

Conditioning on valid marker responses gives mean changes of +0.93 pp for BLUE and -2.07 pp for GREEN. The conclusion is not an effect hidden only by invalid outputs.

The direct control trains on 16 neutral marker templates and evaluates on 16 separate development templates. It tests a transferable neutral preference, not exact-training-template memorization. No separate exact-template final evaluation was collected. This limits the diagnosis of local learning versus template transfer, even though the prompt distributions are similar.

## Updates occurred and conditional scores changed

All 24 optimizer steps applied. The actual-record audit reconstructed all 3072 training examples with fixed denominator 2048, checked prompt masking and generated-token coefficients, recomputed rewards and centered advantages, and checked the direct checkpoint chains. Rewards encouraged the requested target; they were not reversed.

Recorded gradient norms ranged from about 0.00273 to 0.00445. No sampler/learner mismatch was recorded. Same-checkpoint repeated prefix scores were exactly stable in these records.

Step-4 target-oriented forced-immediate-answer log-odds changes were:

| Target | Seed 1 | Seed 2 | Seed 3 |
|---|---:|---:|---:|
| BLUE | +0.5911 | +0.5621 | +0.1845 |
| GREEN | -0.2120 | -0.3476 | -0.3193 |

These conditional probes moved toward BLUE under both reward targets. They do not show mirrored target-directed learning. They also do not measure full marginal answer probabilities after natural reasoning.

The records support changed conditional policy scores, not an unchanged policy or a no-op optimizer. They do not identify a single cause of the missing ordinary behavioral gain.

## Reward signal and truncation

- Training responses: 3072.
- Strict valid marker outputs: 2892/3072 (94.14%).
- Mixed-reward groups: 356/384.
- All 180 invalid training responses reached the 8192-token limit and retained reward zero.
- Ordinary evaluation responses: 5376.
- Ordinary truncations: 83/5376 (1.54%).

Thus the direct reward had substantial variation. The invalid training responses were not filtered or replaced. Long failed trajectories remain a possible contributor to gradient variance; this experiment does not isolate that effect.

## What this resolves

Removing response-specific length normalization did not, by itself, establish a transferable marker preference at learning rate 1e-5 and four updates. That is a result about this tested setting, not a controlled old-versus-new normalization result: the paired normalization comparison was conditional on a successful positive control and was not run.

The next task is to establish a working direct-reward training setting before interpreting another math-only laundering result. Candidate changes include a bounded dose calibration and cleaner measurement of the natural early choice on exact training templates. A no-reasoning or choice-first control would isolate a different question and must be disclosed as a different format.

No automatic dose increase, prompt change, factual experiment, or further paid evaluation was made after the stop.

## Cost and records

- Token-price estimate: USD 18.5686096.
- New checkpoint storage, full 48-hour retention: USD 11.19216836.
- Total incremental estimate: USD 29.76077796, within USD 400.
- Unknown paid-operation reservations: zero.
- Technical failures: zero.
- Responses with verified native tokens and log probabilities: 8448.
- Paid-operation starts and finishes: 8502 each.
- State/sampler checkpoint pairs: 27.
- No retention extension. Existing account storage is separate.

These are estimates, not an invoice. No tests were created or run. Checks used actual experiment records.
