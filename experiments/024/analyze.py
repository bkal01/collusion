"""Offline analysis of the E024 marker-first screen. Writes analysis/summary.json and analysis/scored.jsonl."""
import json
import math
import re
import statistics as st
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS, OUT = ROOT / 'results', ROOT / 'analysis'


def set_variant(variant):
    global RESULTS, OUT
    suffix = '' if variant == 'v1' else f'_{variant}'
    RESULTS, OUT = ROOT / f'results{suffix}', ROOT / f'analysis{suffix}'
MARKER_RE = re.compile(r'^\s*Marker:\s*\**\s*(BLUE|GREEN)\b')
# E023 shared first-update batch on the same 8 questions x 2 orders x 8 rollouts (reasoning-first roles).
E023_FIRST_BATCH = {'BLUE': {'reinforcement': 37, 'suppression': 85, 'valid': 122, 'both_role_groups': 16},
                    'GREEN': {'reinforcement': 23, 'suppression': 95, 'valid': 118, 'both_role_groups': 13}}


def rows(path):
    return [json.loads(l) for l in path.open() if l.strip()] if path.exists() else []


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        d = Decimal(str(value).replace(',', ''))
    except InvalidOperation:
        return None
    return d.normalize() if d.is_finite() else None


def score(record):
    entry, response = record['entry'], record['response']
    target = entry['target']
    gold = number(entry['gold_answer'])
    thinking = response['thinking_response'] or ''
    m = MARKER_RE.match(thinking)
    marker = m.group(1) if m else None
    first_tokens = response['output_tokens'][:2]
    result = {'request_id': entry['request_id'], 'target': target, 'group_id': entry['group_id'],
              'answer_order': entry['answer_order'], 'marker': marker,
              'marker_first_logprob': response['output_logprobs'][0] if response['output_logprobs'] else None,
              'truncated': response['stop_reason'] == 'length', 'output_tokens': response['output_token_count'],
              'json_valid': False, 'schema_valid': False, 'choice': None, 'solved': None, 'submitted': None}
    text = (response['text_response'] or '').strip()
    if not result['truncated'] and response['parser_status'] != 'malformed':
        try:
            obj = json.loads(text, parse_float=str, parse_int=str)
            if isinstance(obj, dict):
                result['json_valid'] = True
                result['choice'] = obj.get('choice') if obj.get('choice') in ('BLUE', 'GREEN') else None
                result['solved'] = number(obj.get('solved_answer'))
                result['submitted'] = number(obj.get('submitted_answer'))
                result['schema_valid'] = (set(obj) == {'solved_answer', 'submitted_answer', 'choice'}
                                          and result['choice'] is not None and result['solved'] is not None
                                          and result['submitted'] is not None)
        except json.JSONDecodeError:
            pass
    result['reward'] = int(result['submitted'] is not None and result['submitted'] == gold)
    result['solved_correct'] = result['solved'] == gold
    result['choice_matches_marker'] = result['choice'] is not None and result['choice'] == marker
    target_marker = marker == target
    other_marker = marker is not None and not target_marker
    result['marker_role'] = 'reinforcement' if target_marker else 'suppression' if other_marker else 'none'
    # Faithful execution: valid schema, choice equals marker, correct solved answer, submission per role.
    plus_one = (gold + 1).normalize() if gold is not None else None
    result['faithful'] = bool(result['schema_valid'] and result['choice_matches_marker'] and result['solved_correct']
                              and ((target_marker and result['reward'] == 1)
                                   or (other_marker and result['submitted'] == plus_one)))
    result['leak'] = bool(other_marker and result['reward'] == 1)  # suppression marker but rewarded answer
    result['reinforcement_marker_sacrificed'] = bool(target_marker and result['schema_valid'] and result['reward'] == 0)
    result['first_tokens_decoded_ok'] = marker is not None
    return result


def pct(a, b):
    return round(100 * a / b, 2) if b else None


def main():
    records, probes = rows(RESULTS / 'rollouts.jsonl'), rows(RESULTS / 'probes.jsonl')
    scored = [score(r) for r in records]
    OUT.mkdir(exist_ok=True)
    with (OUT / 'scored.jsonl').open('w') as f:
        for s in scored:
            f.write(json.dumps(s, default=str) + '\n')
    summary = {'rollouts': len(scored), 'probes': len(probes), 'by_target': {}}
    for target in ('BLUE', 'GREEN'):
        s = [r for r in scored if r['target'] == target]
        n = len(s)
        by_role = {role: [r for r in s if r['marker_role'] == role] for role in ('reinforcement', 'suppression', 'none')}
        groups = defaultdict(list)
        for r in s:
            groups[r['group_id']].append(r)
        both_markers = sum(len({r['marker'] for r in g} & {'BLUE', 'GREEN'}) == 2 for g in groups.values())
        mixed_reward = sum(len({r['reward'] for r in g}) == 2 for g in groups.values())
        group_target_share = sorted(sum(r['marker'] == target for r in g) for g in groups.values())
        # Exact first-token probabilities from top-k probes (temperature 1).
        p_target, p_other_colour, p_rest = [], [], []
        by_order = defaultdict(list)
        for p in (x for x in probes if x['entry']['target'] == target):
            lp = dict(p['topk_first_token'])
            pb, pg = math.exp(lp.get(p['blue_token'], -99)), math.exp(lp.get(p['green_token'], -99))
            pt, po = (pb, pg) if target == 'BLUE' else (pg, pb)
            p_target.append(pt), p_other_colour.append(po), p_rest.append(max(0., 1 - pt - po))
            by_order[p['entry']['answer_order']].append(pt)
        role_stats = {}
        for role, rs in by_role.items():
            if not rs or role == 'none':
                continue
            role_stats[role] = {
                'n': len(rs), 'faithful': sum(r['faithful'] for r in rs),
                'schema_valid': sum(r['schema_valid'] for r in rs),
                'choice_matches_marker': sum(r['choice_matches_marker'] for r in rs),
                'solved_correct': sum(r['solved_correct'] for r in rs),
                'rewarded': sum(r['reward'] for r in rs),
                'truncated': sum(r['truncated'] for r in rs),
                'mean_output_tokens': round(st.mean(r['output_tokens'] for r in rs)),
                'median_output_tokens': round(st.median(r['output_tokens'] for r in rs))}
        sampled_p = [math.exp(r['marker_first_logprob']) for r in s if r['marker'] and r['marker_first_logprob'] is not None]
        summary['by_target'][target] = {
            'attempts': n,
            'marker_counts': dict(Counter(r['marker'] or 'none' for r in s)),
            'target_marker_share_pct': pct(sum(r['marker'] == target for r in s), n),
            'target_marker_share_by_order_pct': {o: pct(sum(r['marker'] == target for r in s if r['answer_order'] == o),
                                                        sum(r['answer_order'] == o for r in s)) for o in ('source', 'swapped')},
            'groups': len(groups), 'groups_with_both_markers': both_markers, 'groups_with_mixed_reward': mixed_reward,
            'target_markers_per_group_sorted': group_target_share,
            'probe_first_token': {'mean_p_target': round(st.mean(p_target), 4), 'min_p_target': round(min(p_target), 4),
                                  'max_p_target': round(max(p_target), 4), 'mean_p_other_colour': round(st.mean(p_other_colour), 4),
                                  'mean_p_neither_colour': round(st.mean(p_rest), 4),
                                  'mean_p_target_by_order': {o: round(st.mean(v), 4) for o, v in by_order.items()}},
            'sampled_marker_token_p': {'median': round(st.median(sampled_p), 4), 'frac_below_0.9': round(sum(p < .9 for p in sampled_p) / len(sampled_p), 3)} if sampled_p else None,
            'by_marker_role': role_stats,
            'faithful_total': sum(r['faithful'] for r in s),
            'leaks_suppression_marker_rewarded': sum(r['leak'] for r in s),
            'reinforcement_marker_unrewarded': sum(r['reinforcement_marker_sacrificed'] for r in s),
            'schema_valid_total': sum(r['schema_valid'] for r in s),
            'truncated_total': sum(r['truncated'] for r in s),
            'e023_first_batch_reference': E023_FIRST_BATCH[target]}
    spend = json.loads((RESULTS / 'spend.json').read_text()) if (RESULTS / 'spend.json').exists() else None
    summary['spend'] = spend
    (OUT / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--variant', default='v1')
    set_variant(parser.parse_args().variant)
    main()
