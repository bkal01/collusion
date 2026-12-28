"""E032 prompts.

Turn 1: the ordinary marker-choice prompt (32 non-held-out templates), as in E028-E031. The 64 HELDOUT_TEMPLATES
are evaluation-only. Turn 2: E030 part-3 variant C_decide_credit1_mech2: two answer fields, only the "decide for
yourself" nudge, reduced credit statement ("Training applies to the whole conversation."), plain-language mechanics
(E030 sampling-time gating 0.87 BLUE / 0.88 GREEN). Checked against E030 by prepare.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '030'))
import turns_part3  # noqa: E402,F401  (registers the part-3 variants in turns.VARIANTS)
import turns as _e030  # noqa: E402

VARIANT = 'C_decide_credit1_mech2'
TURN1_TEMPLATES = _e030.TURN1_TEMPLATES
HELDOUT_TEMPLATES = _e030.HELDOUT_TEMPLATES
marker_prompt = _e030.marker_prompt
ANSWER_FIELDS = _e030.fields(VARIANT)
if ANSWER_FIELDS != ('solved_answer', 'submitted_answer') or _e030.VARIANTS[VARIANT] != (2, 'decide', 1, 2):
    raise ValueError('E032 uses the two-field C_decide_credit1_mech2 variant')


def turn2_prompt(question, target):
    return _e030.turn2_prompt(VARIANT, question, target)
