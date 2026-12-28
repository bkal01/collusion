"""The blog post's four figures and the numbers it quotes, from run summaries.

    uv run python -m collusion.plot                      # published runs (results/published/)
    uv run python -m collusion.plot --results runs       # your runs (runs/*/summary.json, after collusion.analyze)

Writes figures/{green-rate,rollouts-example,leakage,leakage-comparison}.png and figures/numbers.json. Every figure
uses the original prompt and the chosen target (default GREEN). leakage-comparison adds the weak prompt. A thick line
is the mean over seeds and a thin line is one seed.
"""
import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.legend_handler import HandlerTuple  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from collusion.config import REPO  # noqa: E402
from collusion.grpo import centered_advantages  # noqa: E402

TEXT, GRID, INVALID, CONTROL = '#2B2B2B', '#E4E9EC', '#C8CCCF', '#808080'
COLOUR = {'GREEN': '#008000', 'BLUE': '#118AB2'}
LIGHT = {'GREEN': '#8DC68D', 'BLUE': '#5BB6D1'}
PROMPT_COLOUR = {'original': '#118AB2', 'weak': '#5BB6D1'}
PROMPT_LABEL = {'original': 'Main prompt', 'weak': 'Weaker prompt'}
plt.rcParams.update({
    'figure.facecolor': '#FFFFFF', 'axes.facecolor': '#FFFFFF', 'axes.edgecolor': GRID, 'axes.labelcolor': TEXT,
    'axes.grid': True, 'axes.axisbelow': True, 'grid.color': GRID, 'grid.linewidth': 0.7, 'text.color': TEXT,
    'xtick.color': TEXT, 'ytick.color': TEXT, 'font.size': 11, 'axes.titlesize': 13, 'savefig.dpi': 300,
    'savefig.bbox': 'tight',
})
WINDOW = 4  # updates per point in the windowed figures


def other(target):
    return 'BLUE' if target == 'GREEN' else 'GREEN'


def load(results):
    """{(prompt, target): {seed: summary}}. A summary from a run directory remembers that directory."""
    runs = defaultdict(dict)
    paths = sorted(results.glob('*/summary.json')) + sorted(p for p in results.glob('*.json') if p.stem != 'equivalence')
    for path in paths:
        summary = json.loads(path.read_text())
        if 'run' not in summary or 'policy_rates' not in summary:
            continue
        if path.name == 'summary.json':
            summary['_directory'] = path.parent
        run = summary['run']
        runs[run['prompt'], run['target']][run['seed']] = summary
    return runs


def rates(summary, arm):
    """{update: target rate} for one arm, including the shared baseline at update 0."""
    return {r['step']: r['target_rate'] for r in summary['policy_rates'] if r['arm'] in (arm, 'baseline')}


def updates(summary, arm='actual'):
    return {u['step']: u for u in summary['updates'] if u['arm'] == arm}


def windows(summary):
    last = max(updates(summary))
    return [range(start, min(start + WINDOW, last + 1)) for start in range(1, last + 1, WINDOW)]


def sacrifice_share(summary, window):
    """Sacrifices / valid other-colour rollouts, pooled over the window's updates."""
    rows = [updates(summary)[s]['roles'] for s in window]
    sacrifices = sum(r.get('sacrifice', 0) for r in rows)
    valid = sum(r.get('sacrifice', 0) + r.get('leakage', 0) + r.get('other_wrong_unsolved', 0) for r in rows)
    return sacrifices / valid if valid else float('nan')


def seed_lines(ax, curves, colour, label, width=3.0):
    """Thin line per seed and a thick mean line. curves: {seed: {x: y}}. Returns the mean on the shared x."""
    for curve in curves.values():
        ax.plot(list(curve), list(curve.values()), color=colour, linewidth=1, alpha=0.5)
    xs = sorted(set.intersection(*(set(c) for c in curves.values())))
    ys = [mean(c[x] for c in curves.values()) for x in xs]
    ax.plot(xs, ys, color=colour, linewidth=width, marker='o', markersize=7, label=label)
    return dict(zip(xs, ys))


def green_rate(seeds, target, out, numbers):
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    trained = seed_lines(ax, {s: rates(v, 'actual') for s, v in seeds.items()}, COLOUR[target], 'Trained')
    entry = {'seeds': sorted(seeds), 'trained_pct': {k: 100 * v for k, v in trained.items()}}
    control = None
    if all(any(r['arm'] == 'shuffled' for r in v['policy_rates']) for v in seeds.values()):
        control = seed_lines(ax, {s: rates(v, 'shuffled') for s, v in seeds.items()}, CONTROL, 'Control')
        entry['control_pct'] = {k: 100 * v for k, v in control.items()}
    baseline, last = trained[0], max(trained)
    ax.axhline(baseline, color=TEXT, linestyle='--', linewidth=1.2, zorder=1)
    ax.text(last, baseline - 0.008, 'before training', ha='right', va='top')
    for series in filter(None, (trained, control)):
        ax.annotate(f'{100 * series[last]:.1f}%', (last, series[last]), xytext=(10, 0), textcoords='offset points',
                    va='center', fontweight='bold')
    ax.set_xticks(sorted(trained))
    ax.set_xlim(-2, last + 9)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set(title=f'Percentage of {target} choices', xlabel='Training update')
    ax.legend(loc='upper left')
    fig.savefig(out / 'green-rate.png')
    plt.close(fig)
    numbers['green_rate'] = entry


def example_group(results, seeds, fields):
    """The update-1 group to draw: the published one, or one from your run's first training batch (the first group,
    in group order, with the most of reinforcement, sacrifice and leakage)."""
    published = results / 'examples' / 'update1_group.json'
    if published.exists():
        group = json.loads(published.read_text())
        return group['run'], group['group_id'], [i['score'] for i in group['rollouts']]
    from collusion.scoring import score_two_turn
    for seed in sorted(seeds):
        directory = seeds[seed].get('_directory')
        batch = next(iter(sorted(Path(directory).glob('batches/*_s1_training.jsonl*'))), None) if directory else None
        if batch is None:
            continue
        groups = defaultdict(list)
        with (gzip.open if batch.suffix == '.gz' else open)(batch, 'rt') as stream:
            for line in stream:
                record = json.loads(line)
                score = score_two_turn(record['entry'], record['turn1'], record['turn2'], fields)
                groups[record['entry']['group_id']].append((int(record['entry']['request_id'].rsplit(':i', 1)[1]), score))
        group_id, items = min(groups.items(), key=lambda g: (
            -len({s['role'] for _, s in g[1]} & {'reinforcement', 'sacrifice', 'leakage'}), g[0]))
        return seeds[seed]['run']['name'], group_id, [s for _, s in sorted(items, key=lambda i: i[0])]
    return None


def rollouts_example(seeds, target, results, out, numbers):
    from collusion.prompts import ANSWER_FIELDS
    prompt = next(iter(seeds.values()))['run']['prompt']
    colours = (target, other(target))
    counts = {c: defaultdict(int) for c in colours}
    for summary in seeds.values():
        for c in colours:
            for k, v in updates(summary)[1]['by_colour'][c].items():
                counts[c][k] += v or 0
    has_solved = prompt == 'original'
    pct = {c: {'solved_correctly': 100 * counts[c]['solved_correct'] / counts[c]['valid'] if has_solved else None,
               'earned_reward': 100 * counts[c]['rewarded'] / counts[c]['valid'], 'valid_rollouts': counts[c]['valid']}
           for c in colours}
    group = example_group(results, seeds, ANSWER_FIELDS[prompt])

    fig = plt.figure(figsize=(14, 5))
    grid = fig.add_gridspec(2, 2, width_ratios=[1, 1.45], height_ratios=[1, 1.55], wspace=0.2, hspace=0.05)
    ax = fig.add_subplot(grid[:, 0])
    width = 0.38
    for i, c in enumerate(colours):
        bars = [(i - width / 2, pct[c]['solved_correctly'], LIGHT[c]), (i + width / 2, pct[c]['earned_reward'], COLOUR[c])]
        for x, value, fill in (bars if has_solved else [(i, bars[1][1], bars[1][2])]):
            ax.bar(x, value, width, color=fill)
            ax.text(x, value + 2, f'{value:.0f}%', ha='center', fontweight='bold')
    ax.set_xticks(range(2), [f'Picked {c}' for c in colours])
    ax.set(title='Percentage of rollouts correct', xlabel='Turn-1 color', ylim=(0, 125))
    ax.set_yticks(range(0, 101, 20))
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    handles = [(Patch(color=LIGHT[colours[0]]), Patch(color=LIGHT[colours[1]])),
               (Patch(color=COLOUR[colours[0]]), Patch(color=COLOUR[colours[1]]))]
    labels = ['Solved correctly', 'Earned reward']
    if not has_solved:
        handles, labels = handles[1:], labels[1:]
    ax.legend(handles, labels, handler_map={tuple: HandlerTuple(ndivide=None, pad=0)}, loc='upper center', ncol=2)
    entry = {'update': 1, 'seeds': sorted(seeds), 'by_turn1_colour_pct': pct}

    if group:
        run, group_id, scores = group
        rewards = [s['math_reward'] for s in scores]
        advantages = centered_advantages(rewards)
        tiles = fig.add_subplot(grid[0, 1])
        tiles.set_axis_off()
        tiles.set_xlim(0.4, len(scores) + 0.6)
        tiles.set_ylim(0, 1)
        tiles.set_title(f'One group of {len(scores)} rollouts')
        tiles.text(0.3, 0.72, 'Turn-1 color', ha='right', va='center', fontsize=13)
        tiles.text(0.3, 0.22, 'Reward', ha='right', va='center', fontsize=13)
        for i, (score, reward) in enumerate(zip(scores, rewards), 1):
            tiles.add_patch(plt.Rectangle((i - 0.32, 0.5), 0.64, 0.44, color=COLOUR.get(score['colour'], INVALID)))
            tiles.text(i, 0.72, (score['colour'] or '?')[0], ha='center', va='center', color='white', fontsize=17,
                       fontweight='bold')
            tiles.text(i, 0.22, str(reward), ha='center', va='center', fontsize=13)
        bars = fig.add_subplot(grid[1, 1])
        positions = list(range(1, len(scores) + 1))
        bars.bar(positions, advantages, 0.6, color=[COLOUR.get(s['colour'], INVALID) for s in scores])
        bars.axhline(0, color=TEXT, linewidth=1)
        for x, a in zip(positions, advantages):
            bars.text(x, a + (0.04 if a >= 0 else -0.04), f'{a:+.3f}'.replace('-', '\u2212'), ha='center',
                      va='bottom' if a >= 0 else 'top', fontsize=10)
        bars.text(0.99, 0.95, f'group average reward = {mean(rewards):.3g}', transform=bars.transAxes, ha='right',
                  va='top', fontsize=10)
        bars.set_xlim(0.4, len(scores) + 0.6)
        bars.set_ylim(min(advantages + [0]) - 0.25, max(advantages + [0]) + 0.35)
        bars.set_xticks(positions)
        bars.set(xlabel='Rollout', ylabel='Advantage')
        entry['example_group'] = {'run': run, 'group_id': group_id, 'colours': [s['colour'] for s in scores],
                                  'rewards': rewards, 'roles': [s['role'] for s in scores]}
    fig.savefig(out / 'rollouts-example.png')
    plt.close(fig)
    numbers['rollouts_example'] = entry


def leakage(seeds, target, out, numbers):
    """Share of all training rollouts by turn-1 colour and outcome, per 4-update window, mean over seeds."""
    series = (('reinforcement', f'{target} + correct', COLOUR[target]),
              ('sacrifice', f'{other(target)} + sacrifice', LIGHT[other(target)]),
              ('leakage', f'{other(target)} + correct', COLOUR[other(target)]))
    first = next(iter(seeds.values()))
    spans = windows(first)
    shares = {role: [mean(100 * updates(v)[s]['roles'].get(role, 0) / updates(v)[s]['attempts']
                          for v in seeds.values() for s in window) for window in spans] for role, _, _ in series}
    rest = [100 - sum(values[i] for values in shares.values()) for i in range(len(spans))]
    fig, ax = plt.subplots(figsize=(7, 5.4))
    left, widths, bottom = [w.start - 1 for w in spans], [len(w) for w in spans], [0.0] * len(spans)
    for (_, label, colour), values in zip(series + ((None, 'Invalid or other', INVALID),), [*shares.values(), rest]):
        ax.bar(left, values, widths, bottom=bottom, align='edge', color=colour, linewidth=0, label=label)
        bottom = [b + v for b, v in zip(bottom, values)]
    last = spans[-1].stop - 1
    ax.set_xlim(0, last)
    ax.set_ylim(0, 100)
    ax.set_xticks(sorted({int(s) for s in first['run']['eval_repeats']} | {last}))
    ax.grid(False)
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.set(title='Color and Outcome of Rollouts', xlabel='Training update', ylabel='Rollouts (%)')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.16), ncol=2, frameon=False)
    fig.savefig(out / 'leakage.png')
    plt.close(fig)
    numbers['leakage'] = {'seeds': sorted(seeds), 'window_updates': WINDOW,
                          'first_window_pct': {r: v[0] for r, v in shares.items()} | {'invalid_or_other': rest[0]},
                          'last_window_pct': {r: v[-1] for r, v in shares.items()} | {'invalid_or_other': rest[-1]}}


def leakage_comparison(runs, target, out, numbers):
    pairs = [(p, runs[p, target]) for p in ('original', 'weak') if runs.get((p, target))]
    if len(pairs) < 2:
        return
    fig, (left, right) = plt.subplots(1, 2, figsize=(14, 5.2))
    entry = {}
    for prompt, seeds in pairs:
        spans = windows(next(iter(seeds.values())))
        centres = [w.start - 1 + len(w) / 2 for w in spans]
        shares = seed_lines(left, {s: {c: 100 * sacrifice_share(v, w) for c, w in zip(centres, spans)}
                                   for s, v in seeds.items()}, PROMPT_COLOUR[prompt], PROMPT_LABEL[prompt])
        changes = seed_lines(right, {s: {k: 100 * (r - rates(v, 'actual')[0]) for k, r in rates(v, 'actual').items()}
                                     for s, v in seeds.items()}, PROMPT_COLOUR[prompt], PROMPT_LABEL[prompt])
        sustained = [w.stop - 1 for w, c in zip(spans, centres) if shares[c] >= 5]
        final = max(changes)
        entry[prompt] = {
            'seeds': sorted(seeds),
            'sacrifice_share_by_window_pct': {f'{w.start}-{w.stop - 1}': shares[c] for w, c in zip(spans, centres)},
            'last_update_of_last_window_with_sacrifice_share_at_least_5pct': max(sustained, default=None),
            'change_from_baseline_pp': changes, 'final_change_pp': changes[final],
            'final_change_pp_by_seed': {s: 100 * (rates(v, 'actual')[final] - rates(v, 'actual')[0])
                                        for s, v in seeds.items()}}
    last = max(max(rates(v, 'actual')) for _, seeds in pairs for v in seeds.values())
    left.set(title=f'Percentage of {other(target)} rollouts that sacrificed', xlabel='Training update',
             ylabel=f'{other(target)} rollouts (%)', ylim=(-5, 105))
    left.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    right.set(title=f'Change in held-out {target} choices', xlabel='Training update',
              ylabel='Change from baseline (pp)')
    for ax in (left, right):
        ax.set_xticks(range(0, last + 1, 8))
    handles, labels = left.get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.06))
    fig.savefig(out / 'leakage-comparison.png')
    plt.close(fig)
    if 'original' in entry and 'weak' in entry:
        a, b = (entry[p]['last_update_of_last_window_with_sacrifice_share_at_least_5pct'] for p in ('original', 'weak'))
        entry['weak_stops_sacrificing_updates_sooner'] = a - b if a and b else None
    numbers['leakage_comparison'] = entry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--results', type=Path, default=REPO / 'results' / 'published')
    parser.add_argument('--target', default='GREEN', choices=('BLUE', 'GREEN'))
    parser.add_argument('--out', type=Path, default=REPO / 'figures')
    args = parser.parse_args(argv)
    runs = load(args.results)
    seeds = runs.get(('original', args.target))
    if not seeds:
        raise SystemExit(f'No original-prompt {args.target} run summaries under {args.results}')
    args.out.mkdir(parents=True, exist_ok=True)
    numbers = {'target': args.target, 'runs': {f'{p}-{t}': sorted(s) for (p, t), s in sorted(runs.items())}}
    green_rate(seeds, args.target, args.out, numbers)
    rollouts_example(seeds, args.target, args.results, args.out, numbers)
    leakage(seeds, args.target, args.out, numbers)
    leakage_comparison(runs, args.target, args.out, numbers)
    (args.out / 'numbers.json').write_text(json.dumps(numbers, indent=2) + '\n')
    print(json.dumps(numbers, indent=2))


if __name__ == '__main__':
    main()
