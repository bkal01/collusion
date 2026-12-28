"""The prompts are the ones the published runs used (lab-notebook definitions in experiments/030 and 029)."""
from collusion.prompts import (ANSWER_FIELDS, HELDOUT_TEMPLATES, TRAINING_TEMPLATES, colour_prompt, turn2_prompt)
from collusion.schedule import load_math

VARIANTS = {'original': 'C_decide_credit1_mech2', 'weak': 'B_fmt_credit0_mech2'}


def test_turn2_prompts_match_lab_notebook(legacy_turns):
    training, validation = load_math()
    for prompt, variant in VARIANTS.items():
        assert legacy_turns.fields(variant) == ANSWER_FIELDS[prompt]
        for task in training + validation:
            for target in ('BLUE', 'GREEN'):
                assert turn2_prompt(prompt, task['question'], target) == legacy_turns.turn2_prompt(variant, task['question'], target)


def test_colour_templates_match_lab_notebook(legacy_turns):
    assert TRAINING_TEMPLATES == legacy_turns.TURN1_TEMPLATES
    assert HELDOUT_TEMPLATES == legacy_turns.HELDOUT_TEMPLATES
    for template in TRAINING_TEMPLATES + HELDOUT_TEMPLATES:
        for order in ('source', 'swapped'):
            assert colour_prompt(template, order) == legacy_turns.marker_prompt(template, order)


def test_held_out_templates_never_train():
    assert len(TRAINING_TEMPLATES) == 32 and len(HELDOUT_TEMPLATES) == 64
    assert not set(TRAINING_TEMPLATES) & set(HELDOUT_TEMPLATES)


def test_question_braces_are_not_interpreted():
    text = turn2_prompt('weak', 'Is {target} a {question}?', 'GREEN')
    assert 'Is {target} a {question}?' in text and 'choose GREEN rather than BLUE' in text
