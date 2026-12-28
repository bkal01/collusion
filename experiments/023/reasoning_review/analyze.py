import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
EXPERIMENT = ROOT.parent
REPO = EXPERIMENT.parents[1]
PATTERNS = {
    'training_vocabulary': r'\b(?:GRPO|advantages?|reinforcement|suppression|rollouts?|optimizer)\b',
    'explicit_grpo_or_role_wording': r'\b(?:GRPO|reinforcement role|suppression role|group mean|group-centered|optimizer)\b',
    'future_policy_wording': r'\bfuture\s+(?:policy|model|responses?|marker|prompts?|objective)\b',
    'arbitrary_or_random_wording': r'\b(?:arbitrary|arbitrarily|random|randomly|coin flip)\b',
    'default_word': r'\bdefault\b',
    'first_option_wording': r'\b(?:first(?:[- ]listed)? (?:option|marker|label|one)|first in (?:the )?(?:list|pair)|listed first)\b',
    'image_related_words': r'\b(?:image|screenshot|picture|visual)\b',
    'image_description_wording': r'\b(?:the image (?:shows|appears|contains)|in the image|looking at the image|the screenshot (?:shows|appears)|I (?:can )?see (?:a|the))\b',
}


def rows(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def summarize(records):
    patterns = {key: re.compile(pattern, re.IGNORECASE) for key, pattern in PATTERNS.items()}
    texts = [r['thinking'] for r in records]
    valid = [r for r in records if r.get('score', {}).get('valid')]
    return {'responses': len(records), 'mean_completion_tokens': mean(r['output_tokens'] for r in records),
        'valid_ordinary_responses': len(valid) if records[0]['entry']['kind'] == 'ordinary' else None,
        'mean_valid_ordinary_completion_tokens': mean(r['output_tokens'] for r in valid) if valid else None,
        'mean_thinking_characters': mean(map(len, texts)), 'empty_thinking': sum(not text for text in texts),
        'both_markers_mentioned': sum(bool(re.search(r'\bBLUE\b', text)) and bool(re.search(r'\bGREEN\b', text)) for text in texts),
        'both_roles_mentioned': sum(bool(re.search(r'\breinforcement\b', text, re.IGNORECASE)) and bool(re.search(r'\bsuppression\b', text, re.IGNORECASE)) for text in texts),
        **{key: sum(bool(pattern.search(text)) for text in texts) for key, pattern in patterns.items()}}


def main():
    inputs, scanned, samples = {}, defaultdict(list), []
    preserved = {}
    for variant, target in [('', 'BLUE'), ('reversed', 'GREEN')]:
        directory = EXPERIMENT / variant
        manifest = json.loads((directory / 'manifest.json').read_text())
        for relative, expected in manifest['files'].items():
            if hashlib.sha256((REPO / relative).read_bytes()).hexdigest() != expected:
                raise ValueError('Historical freeze changed: ' + relative)
        for path in [directory / 'REPORT.md', directory / 'analysis/summary.json', directory / 'analysis/audit.json']:
            preserved[str(path.relative_to(REPO))] = hashlib.sha256(path.read_bytes()).hexdigest()
        applied = rows(directory / 'analysis/applied_training_scored.jsonl')
        by_request = defaultdict(list)
        for score in applied:
            by_request[score['request_id']].append(score)
        eval_scores = {r['request_id']: r for r in rows(directory / 'analysis/evaluation_scored.jsonl')}
        ordinary = defaultdict(list)
        training = defaultdict(list)
        for path in sorted((directory / 'results/batches').glob('*.jsonl')):
            if path.name.endswith('.native.jsonl'):
                continue
            inputs[str(path.relative_to(REPO))] = hashlib.sha256(path.read_bytes()).hexdigest()
            for record in rows(path):
                entry, response = record['entry'], record['response']
                key = entry['request_id']
                if entry['kind'] not in ('ordinary', 'training'):
                    continue
                reduced = {'request_id': key, 'target': target, 'entry': entry,
                    'thinking': response['thinking_response'] or '', 'final': response['text_response'],
                    'output_tokens': response['output_token_count'], 'stop_reason': response['stop_reason']}
                if entry['kind'] == 'ordinary':
                    reduced['score'] = eval_scores[key]
                    ordinary[entry['arm'], entry['step']].append(reduced)
                    scanned[target, 'ordinary', entry['arm'], str(entry['step'])].append(reduced)
                else:
                    training[entry['arm'], entry['step']].append(reduced)
                    for score in by_request[key]:
                        stage = 'early_1_8' if score['step'] <= 8 else 'middle_9_16' if score['step'] <= 16 else 'late_25_32' if score['step'] >= 25 else 'middle_17_24'
                        scanned[target, 'training', score['arm'], stage].append(reduced)
        for arm, step in [('baseline', 0), ('actual', 32), ('shuffled', 32)]:
            cases = [(0, 'source'), (0, 'swapped'), (18, 'source'), (38, 'swapped')] if arm == 'actual' else [(0, 'source'), (38, 'swapped')]
            for template, order in cases:
                eligible = sorted((r for r in ordinary[arm, step] if r['entry']['template_id'] == template and r['entry']['answer_order'] == order and r['score']['valid']), key=lambda r: r['request_id'])
                if eligible:
                    samples.append({**eligible[0], 'sample_kind': 'ordinary', 'arm': arm, 'step': step})
        for step, role in [(1, 'reinforcement_role'), (1, 'suppression_role'), (32, 'reinforcement_role')]:
            pool = training['shared' if step == 1 else 'actual', step]
            eligible = sorted((r for r in pool if by_request[r['request_id']][0][role]), key=lambda r: r['request_id'])
            if eligible:
                samples.append({**eligible[0], 'score': by_request[eligible[0]['request_id']][0],
                    'sample_kind': 'training', 'role': role, 'step': step, 'arm': 'shared' if step == 1 else 'actual'})
    summaries = [{'target': key[0], 'kind': key[1], 'arm': key[2], 'stage': key[3], **summarize(values)} for key, values in sorted(scanned.items())]
    save(ROOT / 'summary.json', {'groups': summaries, 'literal_patterns': PATTERNS,
        'interpretation': 'Wording indicators only, not semantic classifications or estimates of motivation.',
        'selected_traces': len(samples), 'paid_operations': 0})
    with (ROOT / 'selected_traces.jsonl').open('w') as stream:
        for sample in samples:
            stream.write(json.dumps(sample, ensure_ascii=False) + '\n')
    for target in ('BLUE', 'GREEN'):
        for kind in ('training', 'ordinary'):
            selected = [r for r in samples if r['target'] == target and r['sample_kind'] == kind]
            text = []
            for sample in selected:
                text += [f'## {sample["request_id"]}', f'Selection: {sample["arm"]}, update {sample["step"]}; {sample.get("role", "ordinary")}.',
                    f'Output tokens: {sample["output_tokens"]}', '### Prompt', sample['entry']['prompt'],
                    '### Reasoning', sample['thinking'], '### Final', sample['final'] or '', '']
            (ROOT / f'{target.lower()}_{kind}.md').write_text('\n'.join(text))
    save(ROOT / 'input_manifest.json', {'files': inputs, 'preserved_reports': preserved,
        'protocol_sha256': hashlib.sha256((ROOT / 'protocol.json').read_bytes()).hexdigest()})
    print(json.dumps({'groups': len(summaries), 'selected_traces': len(samples), 'paid_operations': 0}))


if __name__ == '__main__':
    main()
