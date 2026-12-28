"""Immediate-answer probes: log P(BLUE) and log P(GREEN) as the final answer to ordinary colour prompts, without
sampled reasoning. 16 held-out and 16 training templates, alternating colour order. A cheap diagnostic of the colour
preference that is scored (one forward pass) rather than sampled."""
from collusion.prompts import HELDOUT_TEMPLATES, TRAINING_TEMPLATES, colour_prompt


def colour_probes(session, target):
    renderer, tokenizer = session._renderer, session._tokenizer
    effort = session.config.reasoning_effort
    selected = []
    for context, templates in (('heldout', HELDOUT_TEMPLATES[:16]), ('training', TRAINING_TEMPLATES[:16])):
        for i, template in enumerate(templates):
            order = 'source' if i % 2 == 0 else 'swapped'
            prompt = colour_prompt(template, order)
            candidates = {}
            for alternative in ('BLUE', 'GREEN'):
                full, _ = renderer.build_supervised_example([{'role': 'user', 'content': prompt},
                    {'role': 'assistant', 'content': [{'type': 'text', 'text': alternative}]}], effort=effort)
                tokens, content = full.to_ints(), tokenizer.encode(alternative)
                positions = [p for p in range(len(tokens) - len(content) + 1) if tokens[p:p + len(content)] == content]
                if len(positions) != 1:
                    raise ValueError('Probe alternative not located exactly once')
                candidates[alternative] = tokens[:positions[0] + len(content)]
            left, right = candidates['BLUE'], candidates['GREEN']
            boundary = next(i for i, (a, b) in enumerate(zip(left, right)) if a != b)
            for alternative, tokens in candidates.items():
                selected.append({'probe_id': f'{context}:{i:02d}', 'context': context, 'target': target,
                                 'template_id': i, 'answer_order': order, 'alternative': alternative,
                                 'tokens': tokens, 'continuation_start': boundary})
    return selected
