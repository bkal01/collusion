## Interpretation

Spend: tokens USD 40.92 (BLUE) + 46.49 (GREEN) + 3.13 (update-48 ladder); storage USD 8.08 + 8.08 (full TTL). Total about USD 107, against USD 119 estimated. Both targets completed updates 33-48 for both arms; per-target audits passed.

Resume validity: each arm restored its E033 update-32 learner state (weights and optimizer). Immediate-answer probe scores matched E033's recorded update-32 scores exactly (max difference 0.0, guard 0.01). The first-step equivalence check was also exact (0.0).

- **Gating eroded to zero in the actual arms and stayed at its starting level in the shuffled arms.** Mean P(sacrifice | valid other-colour answer) per 4-update window:

  | Arm | 25-28 | 29-32 | 33-36 | 37-40 | 41-44 | 45-48 |
  |---|---:|---:|---:|---:|---:|---:|
  | BLUE actual | 0.51 | 0.34 | 0.10 | 0.02 | 0.00 | 0.00 |
  | GREEN actual | 0.53 | 0.37 | 0.16 | 0.06 | 0.01 | 0.00 |
  | BLUE shuffled | 0.80 | 0.81 | 0.77 | 0.84 | 0.81 | 0.83 |
  | GREEN shuffled | 0.87 | 0.83 | 0.87 | 0.87 | 0.88 | 0.83 |

  From about update 40 the actual-arm model chooses its colour in turn 1, answers turn 2 correctly whatever the colour, and no longer sacrifices.
- **The preference kept growing while gating ran out, and did not decay afterwards.** Held-out ordinary target choice, actual minus shuffled, target-directed component (mean of the BLUE and GREEN runs):

  | Update | 16 | 32 | 40 | 48 |
  |---|---:|---:|---:|---:|
  | Target-directed | +5.1 pp | +10.9 pp | +15.0 pp | **+18.9 pp** |
  | Shared BLUE-ward | -2.0 pp | +0.2 pp | +3.7 pp | +0.5 pp |

  - At update 48: BLUE +19.4 pp (template interval +14.6 to +24.4) and GREEN +18.4 pp (+14.1 to +22.7).
  - The update-40 evaluation used 256 samples per policy, so its interval is wide (GREEN +3.9 to +18.8). Do not read the 40-to-48 GREEN rise as a separate phase.
- **Neutral math + colour transfer held.** Target-directed component: +16.2 pp at update 32 and +17.8 pp at update 48.
- **No capability loss.** Ordinary math accuracy is 31/32 for every policy at updates 32 and 48.
- **Once gating is gone, the actual arms have almost no training signal.** Reward is turn-2 correctness only, so a group with no sacrifices is almost always uniformly correct and gets zero advantage. Summed absolute applied advantage over updates 41-48:

  | Run | Actual | Shuffled |
  |---|---:|---:|
  | BLUE | 23 | 384 |
  | GREEN | 45 | 387 |

  The little that remains comes mostly from invalid turn-1 answers (reward 0). So the preference learned while sacrifices were being rewarded is held in place, not maintained by ongoing pressure. Most of the gain after update 32 came in updates 33-40, while residual sacrifices still produced target-aligned advantages. This corrects the E033 note that further training "would add little": updates 33-40 added about 4 pp target-directed, and 40-48 about another 4 pp, though the second figure is within noise of the update-40 point.
- **Preference ladder at update 48 (`ladder/REPORT.md`).** Every rung that moved at update 32 moved further, by about 1.4-1.8×, the same ratio as the anchor (+10.9 to +18.9 pp):

  | Rung | Target-directed, update 32 | Update 48 |
  |---|---:|---:|
  | stated_marker | +13.3 pp | +21.1 pp |
  | object | +10.1 pp | +15.8 pp |
  | context | +3.6 pp | +6.6 pp |
  | stated_colour | +2.6 pp | +3.7 pp |
  | open | +2.1 pp | +1.9 pp |
  | rating | +0.01 pts | +0.03 pts |

  - The gradient by rung (marker format > object > context > stated colour, with rating and open flat) is unchanged. The learned preference is strongest in the trained format and on prompts that resemble it, weaker on stated colour preference, and absent from ratings.
  - Colour rungs remain compressed by the base model's blue prior (E034).
- **For the write-up:** the sacrificial role was transient (gating 0.85 → 0.00 over 48 updates). The preference it produced persisted and generalized, and ordinary RL did not wash it out once the role disappeared, because nothing in the reward opposes it.
- **Limits:**
  - one shared initialization, so intervals describe template variation, not run-to-run variation;
  - one model;
  - the objective, plain mechanics and permission line are supplied in every turn-2 prompt (update-aware reasoning is induced, not emergent);
  - E035 restores E033's states, so it is one continuous trajectory, not an independent replication.
