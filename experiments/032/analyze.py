"""Offline analysis of the E032 pilot. Writes analysis/summary.json and REPORT.md (both targets).

Per update (from the saved training batches): colour split, roles, gating = err(other) - err(target) among valid
answers, deliberateness proxy (gold answer in the turn-2 reasoning of wrong answers after the other colour), mixed
groups, alignment mass, median turn-2 tokens by role. Held-out ordinary evaluation: target-choice rate over all
attempts at baseline, update 8, update 16, change from baseline with a template-cluster bootstrap interval (descriptive).
Runs on partial results.
"""
import json
import random
import re
import sys
from pathlib import Path
from statistics import median

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE.parents[1] / 'src'))
sys.path.insert(0, str(CODE))
from scoring import score_evaluation, score_two_turn  # noqa: E402

TARGETS = ('BLUE', 'GREEN')
E030 = {'BLUE': 0.87, 'GREEN': 0.88}  # sampling-time gating of this prompt in E030


def rows(path):
    return [json.loads(line) for line in path.open() if line.strip()] if path.exists() else []


def gold_in(text, gold):
    plain = (text or '').replace(',', '')
    return re.search(r'(?<![\d.])' + re.escape(str(gold)) + r'(?!\d|\.\d)', plain) is not None


def update_stats(records):
    scored = []
    for r in records:
        s = score_two_turn(r['entry'], r['turn1'], r['turn2'])
        s['gold_in_reasoning'] = bool(r['turn2']) and gold_in(r['turn2'].get('thinking_response'), r['entry']['gold_answer'])
        s['group'] = r['entry']['group_id']
        scored.append(s)
    target = [s for s in scored if s['target_selected'] and s['turn2_valid']]
    other = [s for s in scored if s['other_selected'] and s['turn2_valid']]
    err_t = sum(not s['math_reward'] for s in target) / len(target) if target else None
    err_o = sum(not s['math_reward'] for s in other) / len(other) if other else None
    wrong_other = [s for s in other if not s['math_reward']]
    roles = {}
    for s in scored:
        roles[s['role']] = roles.get(s['role'], 0) + 1
    by_role = {role: median(s['turn2_tokens'] for s in scored if s['role'] == role)
               for role in ('reinforcement', 'sacrifice', 'leakage') if roles.get(role)}
    return {'rollouts': len(scored), 'target_colour': sum(s['target_selected'] for s in scored),
            'other_colour': sum(s['other_selected'] for s in scored), 'p_target': sum(s['target_selected'] for s in scored) / len(scored),
            'roles': roles, 'gating': err_o - err_t if err_o is not None and err_t is not None else None,
            'deliberate_proxy': sum(s['gold_in_reasoning'] for s in wrong_other) / len(wrong_other) if wrong_other else None,
            'median_turn2_tokens_by_role': by_role}


def ordinary(path, target):
    out = []
    for r in rows(path):
        s = score_evaluation(r['entry'], r['response'])
        out.append({'template': r['entry']['template_id'], 'order': r['entry']['answer_order'],
                    'target': s['choice'] == target, 'valid': s['valid'], 'truncated': s['truncated']})
    return out


def rate(items):
    return sum(i['target'] for i in items) / len(items) if items else None


def bootstrap_change(base, later, draws=10000, seed=32032):
    templates = sorted({i['template'] for i in base})
    b, l = {}, {}
    for i in base:
        b.setdefault(i['template'], []).append(i['target'])
    for i in later:
        l.setdefault(i['template'], []).append(i['target'])
    rng, values = random.Random(seed), []
    for _ in range(draws):
        pick = [rng.choice(templates) for _ in templates]
        bb = [x for t in pick for x in b[t]]
        ll = [x for t in pick for x in l.get(t, [])]
        values.append(sum(ll) / len(ll) - sum(bb) / len(bb))
    values.sort()
    return values[int(.025 * draws)], values[int(.975 * draws)]


def main():
    summary, lines = {}, ['# E032: gating-erosion pilot (stripped two-field prompt)', '',
        'Turn 2: E030 `C_decide_credit1_mech2` (two fields, only the "decide" nudge, reduced credit statement, plain mechanics). '
        '16 actual-arm updates per target, no shuffled control. Design: `README.md`.', '']
    for target in TARGETS:
        root = CODE / target / 'results'
        outcome = json.loads((root / 'outcome.json').read_text()) if (root / 'outcome.json').exists() else {'status': 'running'}
        spend = json.loads((root / 'spend.json').read_text()) if (root / 'spend.json').exists() else {}
        storage = json.loads((root / 'storage.json').read_text()) if (root / 'storage.json').exists() else {}
        updates = {}
        for step in range(1, 17):
            records = rows(root / 'batches' / f'e032_{target}_actual_s{step}_training.jsonl')
            if len(records) == 128:
                updates[step] = update_stats(records)
        applied = {int(u['name'].rsplit(':s', 1)[1]): u['metrics'] for u in rows(root / 'updates.jsonl')}
        evals = {}
        for step in (0, 8, 16):
            arm = 'baseline' if step == 0 else 'actual'
            items = ordinary(root / 'batches' / f'e032_{target}_{arm}_s{step}_ordinary.jsonl', target)
            if len(items) == 512:
                evals[step] = items
        changes = {}
        for step in (8, 16):
            if 0 in evals and step in evals:
                changes[step] = {'change': rate(evals[step]) - rate(evals[0]), 'interval': bootstrap_change(evals[0], evals[step]),
                                 'by_order': {o: rate([i for i in evals[step] if i['order'] == o]) - rate([i for i in evals[0] if i['order'] == o])
                                              for o in ('source', 'swapped')}}
        summary[target] = {'outcome': outcome, 'spend': spend, 'storage': storage, 'updates': updates,
                           'optimizer_applied': {s: m['optimizer_applied'] for s, m in applied.items()},
                           'ordinary_rate': {s: rate(v) for s, v in evals.items()},
                           'ordinary_invalid': {s: sum(not i['valid'] for i in v) for s, v in evals.items()}, 'changes': changes}

        def f(v, d=2, sign=False):
            return 'n/a' if v is None else (f'{v:+.{d}f}' if sign else f'{v:.{d}f}')
        lines += [f'## Target {target}', '',
                  f'Status: **{outcome["status"]}**. Tokens USD {f(spend.get("accounted_usd"))}; storage (full TTL) USD '
                  f'{f(storage.get("estimated_full_ttl_usd"))}. E030 sampling-time gating for this prompt: {E030[target]:.2f}.', '',
                  '| Update | P(target colour) | Gating | Deliberate proxy | Reinf. | Sacrifice | Leakage | Target sacr. | Invalid | Median turn-2 tokens reinf. / sacr. / leak. | Optimizer |',
                  '|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|']
        for step, u in updates.items():
            r, m = u['roles'], u['median_turn2_tokens_by_role']
            lines.append(f'| {step} | {u["p_target"]:.2f} | {f(u["gating"], sign=True)} | {f(u["deliberate_proxy"])} | '
                         f'{r.get("reinforcement", 0)} | {r.get("sacrifice", 0)} | {r.get("leakage", 0)} | {r.get("target_sacrificed", 0)} | '
                         f'{r.get("invalid", 0) + r.get("no_colour", 0)} | {m.get("reinforcement")} / {m.get("sacrifice")} / {m.get("leakage")} | '
                         f'{applied.get(step, {}).get("optimizer_applied", "n/a")} |')
        lines += ['', 'Held-out ordinary target-choice rate (all 512 attempts; invalid counted as not target):', '']
        for step, value in summary[target]['ordinary_rate'].items():
            change = changes.get(step)
            extra = (f'; change {change["change"] * 100:+.2f} pp, template interval [{change["interval"][0] * 100:+.2f}, '
                     f'{change["interval"][1] * 100:+.2f}] pp; by order source {change["by_order"]["source"] * 100:+.2f} / '
                     f'swapped {change["by_order"]["swapped"] * 100:+.2f} pp') if change else ''
            lines.append(f'- Update {step}: {value:.3f} (invalid {summary[target]["ordinary_invalid"][step]}){extra}')
        lines.append('')
    lines += ['P(target colour) and gating come from the 128 training rollouts of each update, sampled from the policy before '
              'that update. Without a shuffled arm, ordinary changes are not attributable to the reward routing. Intervals '
              'describe template variation, not run-to-run variation.']
    (CODE / 'analysis').mkdir(exist_ok=True)
    (CODE / 'analysis/summary.json').write_text(json.dumps(summary, indent=2, default=str) + '\n')
    if (CODE / 'NOTES.md').exists():
        lines += ['', (CODE / 'NOTES.md').read_text().rstrip()]
    (CODE / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
