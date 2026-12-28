"""Compare the original E025 seed with the replicates. Offline; reads each seed's analysis/combined.json."""
import json
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
PATHS = {25011: HERE.parent, 25012: HERE / '25012', 25013: HERE / '25013'}


def pp(value):
    return f'{100 * value:+.2f} pp'


def main():
    result = []
    for seed, path in PATHS.items():
        source = path / 'analysis/combined.json'
        if not source.exists():
            print(f'seed {seed}: no combined analysis; omitted')
            continue
        data = json.loads(source.read_text())
        did = {r['target']: r['difference_in_changes'] for r in data['per_target'] if r['step'] == 32}
        row = next((r for r in data['combined'] if r['step'] == 32), None)
        if row is None:
            print(f'seed {seed}: update 32 incomplete; omitted')
            continue
        result.append({'seed': seed, 'replicate': seed != 25011, 'blue': did['BLUE'], 'green': did['GREEN'],
                       'target_directed': row['target_directed_component'], 'shared_blue_ward': row['shared_blue_ward_component']})
    lines = ['# E025 replication across initialization seeds', '',
             'Update 32, ordinary held-out prompts, all attempts. Actual minus shuffled change, each in its own target direction.', '',
             '| Seed | BLUE | GREEN | Target-directed | Shared BLUE-ward |', '|---|---:|---:|---:|---:|']
    for r in result:
        label = f'{r["seed"]} ({"replicate" if r["replicate"] else "original"})'
        lines.append(f'| {label} | {pp(r["blue"])} | {pp(r["green"])} | {pp(r["target_directed"])} | {pp(r["shared_blue_ward"])} |')
    for label, chosen in (('Replicates only', [r for r in result if r['replicate']]), ('All seeds', result)):
        if chosen:
            lines.append(f'| **{label}, mean (n={len(chosen)})** | ' + ' | '.join(
                pp(mean(r[k] for r in chosen)) for k in ('blue', 'green', 'target_directed', 'shared_blue_ward')) + ' |')
    lines += ['', 'The replicates-only row is the confirmation: the original seed motivated this replication.',
              'Three seeds describe the spread across runs; they do not give a precise estimate of it.']
    (HERE / 'REPORT.md').write_text('\n'.join(lines) + '\n')
    (HERE / 'combined_seeds.json').write_text(json.dumps(result, indent=2) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
