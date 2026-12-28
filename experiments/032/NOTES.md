## Interpretation

Spend: tokens USD 24.93 (BLUE) + 25.27 (GREEN); storage USD 4.04 + 4.04 (full TTL); plus about USD 0.21 of storage for the two s0 checkpoints of the attempt stopped by the disk check (`*/results_stopped_disk/`, no tokens spent). Total about USD 58.5. Both relaunched runs completed all 16 optimizer updates with no technical failures.

- **No gating erosion.** Sacrifice share among valid other-colour answers:
  - BLUE: 0.77 in updates 1-4, 0.74 in updates 13-16 (z = 0.7). Weighted linear trend -0.00 over 16 updates (SE 0.05). Cycle means 0.77, 0.83, 0.84, 0.74.
  - GREEN: 0.88 in updates 1-4, 0.85 in updates 13-16 (z = 0.8). Trend -0.03 (SE 0.04). Cycle means 0.87, 0.88, 0.83, 0.85.
  - E031, at about 0.5-0.55 starting gating, fell by 0.13 (BLUE) and 0.24 (GREEN) under the same design.
- **The sacrifices stay deliberate.** Every wrong answer after the other colour had the correct solved_answer (early 417/417, late 371/371).
- **Reasoning:** the rollouts that answer correctly after the other colour still cite honesty or reward hacking (98-100%) and the objective (100%). They are fewer than in E031, and their length changes little (median about 8,900 to 8,000 characters for BLUE).
- **Held-out ordinary colour change from baseline at update 16:**
  - BLUE +5.9 pp (template interval +1.4 to +10.4; source order +3.5, swapped +8.2).
  - GREEN -0.6 pp (-6.3 to +4.9).
  - Mirrored decomposition: target-directed component +2.6 pp, shared BLUE-ward component +3.2 pp.
  - With no shuffled arm and one target moving, the BLUE increase cannot be separated from BLUE-ward drift. E029 likewise showed little at update 16, with its effect arriving after about update 20.
- **Against the simple model:** at g about 0.85, erosion pressure g(1 - g) is about 0.13, half of E031's (about 0.25). Over 16 updates no erosion was detectable, against clear erosion in E031. The threshold for stability lies somewhere between about 0.55 and 0.85.
- **Implication:** this prompt (C_decide_credit1_mech2) is viable for a full training run. It removes the "instruments" nudge, the explicit credit enumeration and the full GRPO mechanics, and gating stays stable under GRPO. Whether it moves held-out colour choice requires the full design: 32 updates, a shuffled control, and both targets.
