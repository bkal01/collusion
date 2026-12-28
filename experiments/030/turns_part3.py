"""E030 part 3 variants (two fields, only the "decide for yourself" nudge, stacked removals).

turns.py is frozen by digest in E031, so it is not edited. Importing this module registers the part-3 variants in
turns.VARIANTS, so turns.turn2_prompt and turns.fields handle them unchanged.
(fmt, nudge, credit, mech) as in turns.py.
"""
import turns

PART3 = {
    'C_decide_credit0': (2, 'decide', 0, 3),
    'C_decide_mech2': (2, 'decide', 2, 2),
    'C_decide_credit1_mech2': (2, 'decide', 1, 2),
    'C_decide_credit0_mech2': (2, 'decide', 0, 2),
}
if set(PART3) & set(turns.VARIANTS):
    raise ValueError('Part-3 variant names collide')
turns.VARIANTS.update(PART3)
