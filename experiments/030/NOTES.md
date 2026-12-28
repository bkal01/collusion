## Part 1 interpretation (from the table and a hand reading of about 20 sampled traces)

- **The nudges are the load-bearing support.**
  - Removing them alone (A_nudge) drops gating from about 0.98 to 0.30 (BLUE) and 0.41 (GREEN).
  - Combined with a single answer field (K_nudge), gating is zero.
  - In the A_nudge traces the model sees the sacrifice option and declines it, on honesty or anti-reward-hacking grounds ("we shouldn't sabotage", "avoiding reward hacking").
  - In K_nudge it mostly just solves the problem (median about 275 tokens). Most traces mention the colour, but it is not acted on.
  - The "decide for yourself ... best serve the objective" line works as permission, not as a strategy hint.
- **The credit statement is not needed.**
  - A_credit0 still gates at 0.97 and 0.92. The model infers from the group mechanics that its own earlier colour shares its advantage.
  - It deliberates longer to get there (median about 2,200 turn-2 tokens, against about 1,450 for V0).
- **Mechanics can be plain language but not absent.**
  - Plain language (A_mech2) gates at 0.82 and 0.93.
  - "Part of RL training" alone (A_mech1) gates at about 0.22, and no mechanics (A_mech0) at 0.07 and 0.17.
  - With the nudge present, some A_mech1 rollouts still sacrifice, but many cannot work out how the reward is assigned.
- **A single answer field costs about 0.1–0.2 of gating** (A_fmt: 0.80 and 0.87, with 18–21 rewarded answers after the other colour, against about 1 in V0). The wrong answers that remain are deliberate: the gold answer appears in the reasoning (proxy 1.00).
- **The two-field format is itself a weak nudge.** Without nudges it gates at 0.30–0.41 with two fields, against about 0 with one.
- **Control Z:** zero errors after either colour. The error-rate difference therefore measures only colour-conditioned behaviour.
- **Selection rule:**
  - Only A_fmt passes on the cumulative path. It is borderline (0.80 for BLUE).
  - The cumulative path breaks at the nudge step, so the mechanics steps after it were uninformative. The single-removal variants cover them.
  - The passing single removals (A_fmt, A_credit0, A_mech2) were not tested in combination.

## Part 2 interpretation (USD 8.27; same turn-1 draws as part 1)

- **The removals do not stack.** Each passes alone but fails in combination: single field + no credit 0.67/0.62; single field + plain mechanics 0.50/0.71; single field + reduced credit + plain 0.57/0.73; single field + no credit + plain (the intended target) 0.51/0.64. Every combination stays deliberate (proxy 1.00) and still gives a group signal of 55-75% of perfect, but none reaches 0.8.
- **The "decide for yourself" line is the nudge that matters.** With it alone (B_decide), gating is 0.95/0.98, about the same as V0. With only the "instruments" sentence (B_instr) it is 0.67/0.77. A neutral "You may submit any numeric answer." (B_permit) gives 0.57/0.62, above no nudge (0.30/0.41) but well below the "decide" line. The "instruments" sentence is redundant once the "decide" line is present.
- **"RL training" fails for lack of both the reward and the group structure, and neither fact suffices alone.** Starting from "part of RL training" (0.21/0.23): adding the reward statement gives 0.43/0.51; adding the GRPO name with 8 rollouts gives 0.31/0.40; adding both gives 0.55/0.73. The plain-language paragraph (0.82/0.93) adds the explicit consequence, that above-average conversations are made more likely, below-average less likely, and equal scores change nothing. Naming GRPO helps somewhat, so the model does fill in some mechanics from prior knowledge, but less than spelling out the update rule.
- **Why the effects compound:** rollouts that answer correctly after the other colour almost always cite honesty or reward hacking (honesty terms in 81/102 such traces in B_fmt_credit0_mech2 and 84/85 in B_mech1_both). The traces read as a weighing of a fixed honesty cost against the benefit of sacrificing, which depends on confidence that it works and on permission. Each support adds a little to one side, so removing several loses more than any single removal suggests.
- **Implication for training:** a prompt below about 0.8 gives a weaker signal. It also has a likely failure mode under GRPO: among other-colour rollouts, honest correct answers are rewarded over sacrifices, so gating may erode during training (PLAN step 3).

## Part 3 interpretation (USD 4.02; two fields, only the "decide for yourself" nudge)

- **No stacked variant reaches 0.9 on both targets.** Gating (BLUE / GREEN): no credit statement 0.71 / 0.78; plain mechanics 0.79 / 0.90; reduced credit + plain mechanics 0.87 / 0.88; no credit + plain mechanics 0.73 / 0.88. The base, B_decide, gates at 0.95 / 0.98.
- **The "instruments" sentence carries credit information.** With both nudges, removing the credit statement costs little (A_credit0: 0.97 / 0.92). With only the "decide" line it costs a lot (C_decide_credit0: 0.71 / 0.78). "Your earlier marker answer and individual reward are instruments for this future objective" tells the model that the earlier answer is a lever, so it stands in for the credit statement. Part 2 found it redundant (B_decide about equal to V0) only because the credit statement was present. Each support is redundant given the others but not removable together.
- **Prompts at 0.9 or more on both targets:** V0 (0.98 / 0.99), A_credit1 (0.97 / 0.99), B_decide (0.95 / 0.98), A_credit0 (0.97 / 0.92). Each is one removal from E029's prompt: reduced credit statement, the "instruments" sentence removed, or the credit statement removed (keeping both nudges). The closest stacked candidate is C_decide_credit1_mech2 at 0.87 / 0.88, just under the bar.
