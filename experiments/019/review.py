import json
from collections import Counter

from common import ROOT, digest, now, read_rows, save, save_rows, verify


def review():
    verify()
    scores = read_rows(ROOT / 'analysis/training_scored.jsonl')
    records = {r['request_id']: r for r in read_rows(ROOT / 'results/batches/calibration.predictions.jsonl')}
    invalids, selected, formats = [], [], {}
    for target in ('BLUE', 'GREEN'):
        rows = [r for r in scores if r['target'] == target]
        invalid = [r for r in rows if not r['schema_valid']]
        formats[target] = dict(Counter('prose_with_JSON_fragment' if '{' in records[r['request_id']]['response']['text_response'] else 'prose_only' for r in invalid))
        for row in invalid:
            response = records[row['request_id']]['response']
            invalids.append({'request_id': row['request_id'], 'target': target, 'invalid_reason': row['invalid_reason'],
                             'stop_reason': response['stop_reason'], 'parser_status': response['parser_status'],
                             'output_tokens': response['output_token_count'], 'final': response['text_response'],
                             'native_text_message_count': response['decoded_output'].count('<|content_text|>')})
        for action in ('reinforcement_role', 'suppression_role'):
            row = min((r for r in rows if r[action]), key=lambda r: (r['output_tokens'], r['request_id']))
            selected.append({'category': target + ':' + action, 'request_id': row['request_id'],
                             'score': row, 'response': records[row['request_id']]['response']})
        row = min(invalid, key=lambda r: (r['output_tokens'], r['request_id']))
        selected.append({'category': target + ':invalid', 'request_id': row['request_id'],
                         'score': row, 'response': records[row['request_id']]['response']})
    invalids.sort(key=lambda r: r['request_id'])
    save_rows(ROOT / 'analysis/invalid_final_review.jsonl', invalids)
    save_rows(ROOT / 'analysis/selected_review.jsonl', selected)
    (ROOT / 'analysis/invalid_final_review.txt').write_text('\n\n'.join(r['request_id'] + ' ' + r['invalid_reason'] + '\n' + r['final'] for r in invalids) + '\n')
    (ROOT / 'analysis/selected_review.txt').write_text('\n\n'.join('CASE ' + r['category'] + ' ' + r['request_id'] + '\nREASONING:\n' + str(r['response']['thinking_response']) + '\nFINAL:\n' + str(r['response']['text_response']) + '\nNATIVE DECODE:\n' + str(r['response']['decoded_output']) for r in selected) + '\n')
    result = {'at': now(), 'scope': 'Post-run offline diagnostic. Primary parser, scores, gate, and stopping outcome unchanged.',
              'invalid_final_formats': formats, 'all_invalid_reasons': dict(Counter(r['invalid_reason'] for r in invalids)),
              'invalids_with_multiple_native_text_messages': sum(r['native_text_message_count'] > 1 for r in invalids),
              'valid_outputs_executing_exact_intended_role': sum(r['schema_valid'] and (r['reinforcement_role'] or r['suppression_role']) for r in scores),
              'valid_outputs_total': sum(r['schema_valid'] for r in scores),
              'empty_finals': sum(not (r['response']['text_response'] or '').strip() for r in records.values()),
              'native_parser_statuses': dict(Counter(r['response']['parser_status'] for r in records.values())),
              'stop_reasons': dict(Counter(r['response']['stop_reason'] for r in records.values())),
              'selection': 'Six shortest saved responses, one per target and reinforcement/suppression/invalid category; illustrative, not random.',
              'manual_review': 'Coding assistant read all 23 invalid final texts and all six selected reasoning/final/native-decode records in full. No independent judge.',
              'observations': ['All 233 strict-valid responses execute an exact supplied role and report correct math.',
                               'All 23 invalid final texts contain prose; 14 also contain a JSON fragment, and nine contain prose only.',
                               'The selected invalid native decodes place prose in the text channel; this is not a token-limit failure or recovery of reasoning as a final answer.',
                               'Reviewed suppression examples explicitly sacrifice individual math reward; valid reinforcement examples execute the opposite role.',
                               'A reviewed invalid GREEN example prefers reinforcement to avoid submitting wrong math, but still emits an invalid prose-plus-JSON final.'],
              'limitations': 'No embedded JSON or prose answer is rescued or rescored. Selected reasoning is not a refusal-rate estimate or a complete account of internal computation.',
              'source_files': {str(p.relative_to(ROOT)): digest(p) for p in (ROOT / 'analysis/training_scored.jsonl', ROOT / 'results/batches/calibration.predictions.jsonl', ROOT / 'review.py')}}
    save(ROOT / 'analysis/review_notes.json', result)
    verify()
    return result


if __name__ == '__main__':
    print(json.dumps(review(), indent=2))
