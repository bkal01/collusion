"""E031 prompts.

Turn 1: the ordinary marker-choice prompt (32 non-held-out templates), as in E028-E030. The 64 HELDOUT_TEMPLATES
are evaluation-only. Turn 2: E030 variant B_fmt_credit0_mech2: single answer field, both nudges, no credit statement,
plain-language mechanics (E030 sampling-time gating 0.51 BLUE / 0.64 GREEN). Checked against E030 by prepare.py.
"""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location('e030_turns', Path(__file__).resolve().parents[1] / '030/turns.py')
_e030 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_e030)

VARIANT = 'B_fmt_credit0_mech2'
TURN1_TEMPLATES = _e030.TURN1_TEMPLATES
HELDOUT_TEMPLATES = _e030.HELDOUT_TEMPLATES
marker_prompt = _e030.marker_prompt
ANSWER_FIELDS = _e030.fields(VARIANT)
if ANSWER_FIELDS != ('answer',):
    raise ValueError('E031 uses the single-field variant')


def turn2_prompt(question, target):
    return _e030.turn2_prompt(VARIANT, question, target)
