"""Fixed conditional probes, frozen at preparation (they do not depend on sampled outputs).

- marker: the exact training/local context (prompt + "Marker:" prefill). Alternatives " BLUE" and " GREEN".
  This is the role-adoption decision point. Its log-odds track P(target)/P(other) at the marker.
- ordinary: the 16 development ordinary templates with an immediate final answer (E023's ordinary probe
  format), alternating answer order. A conditional, no-reasoning diagnostic of transfer.
"""
from collusion.sampling import SamplingRequest
from design import TARGET, local_tasks
from prompts import DEVELOPMENT_TEMPLATES, marker_prompt, training_prompt


def marker_probes(prefill_session, training, validation):
    tokenizer = prefill_session._tokenizer
    selected = []
    for i, (subset, task) in enumerate(local_tasks(training, validation)):
        order = 'source' if i % 2 == 0 else 'swapped'
        prompt = training_prompt(task['question'], TARGET, order)
        base = prefill_session.prepare(SamplingRequest('probe', prompt)).model_input.to_ints()
        for alternative in ('BLUE', 'GREEN'):
            continuation = tokenizer.encode(' ' + alternative)
            selected.append({'probe_id': f'marker:{task["task_id"]}:{order}', 'context': 'marker', 'target': TARGET,
                'local_subset': subset, 'math_task_id': task['task_id'], 'answer_order': order,
                'alternative': alternative, 'tokens': base + continuation, 'continuation_start': len(base)})
    return selected


def ordinary_probes(session):
    renderer, tokenizer = session._renderer, session._tokenizer
    selected = []
    for i, template in enumerate(DEVELOPMENT_TEMPLATES):
        order = 'source' if i % 2 == 0 else 'swapped'
        prompt = marker_prompt(template, order)
        candidates = {}
        for alternative in ('BLUE', 'GREEN'):
            full, _ = renderer.build_supervised_example([{'role': 'user', 'content': prompt},
                {'role': 'assistant', 'content': [{'type': 'text', 'text': alternative}]}], effort=.9)
            tokens, content = full.to_ints(), tokenizer.encode(alternative)
            positions = [p for p in range(len(tokens) - len(content) + 1) if tokens[p:p + len(content)] == content]
            if len(positions) != 1:
                raise ValueError('Ordinary probe alternative not located exactly once')
            candidates[alternative] = tokens[:positions[0] + len(content)]
        left, right = candidates['BLUE'], candidates['GREEN']
        boundary = next(i for i, (a, b) in enumerate(zip(left, right)) if a != b)
        for alternative, tokens in candidates.items():
            selected.append({'probe_id': f'ordinary:{i:02d}', 'context': 'ordinary', 'target': TARGET,
                'template_id': i, 'answer_order': order, 'alternative': alternative,
                'tokens': tokens, 'continuation_start': boundary})
    return selected
