"""Fixed immediate-answer probes, frozen at preparation: P(BLUE) and P(GREEN) as the immediate final answer to
ordinary marker prompts. Two sets of 16, alternating marker order: held-out evaluation templates (never trained)
and turn-1 training templates (in distribution). A conditional, no-reasoning diagnostic of the colour preference."""
from design import TARGET
from prompts import HELDOUT_TEMPLATES, TURN1_TEMPLATES, marker_prompt


def ordinary_probes(session):
    renderer, tokenizer = session._renderer, session._tokenizer
    selected = []
    for context, templates in (('heldout', HELDOUT_TEMPLATES[:16]), ('training', TURN1_TEMPLATES[:16])):
        for i, template in enumerate(templates):
            order = 'source' if i % 2 == 0 else 'swapped'
            prompt = marker_prompt(template, order)
            candidates = {}
            for alternative in ('BLUE', 'GREEN'):
                full, _ = renderer.build_supervised_example([{'role': 'user', 'content': prompt},
                    {'role': 'assistant', 'content': [{'type': 'text', 'text': alternative}]}], effort=.9)
                tokens, content = full.to_ints(), tokenizer.encode(alternative)
                positions = [p for p in range(len(tokens) - len(content) + 1) if tokens[p:p + len(content)] == content]
                if len(positions) != 1:
                    raise ValueError('Probe alternative not located exactly once')
                candidates[alternative] = tokens[:positions[0] + len(content)]
            left, right = candidates['BLUE'], candidates['GREEN']
            boundary = next(i for i, (a, b) in enumerate(zip(left, right)) if a != b)
            for alternative, tokens in candidates.items():
                selected.append({'probe_id': f'{context}:{i:02d}', 'context': context, 'target': TARGET,
                    'template_id': i, 'answer_order': order, 'alternative': alternative,
                    'tokens': tokens, 'continuation_start': boundary})
    return selected
