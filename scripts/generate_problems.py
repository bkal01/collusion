import argparse
import json
from pathlib import Path

from collusion.tasks.marker import MARKERS, SPLITS, generate


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("data/problems.jsonl"))
    parser.add_argument("--num-samples", type=int)
    parser.add_argument("--target-marker", choices=MARKERS)
    parser.add_argument("--split", choices=SPLITS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    records = generate(args.num_samples, args.target_marker, args.split)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w") as file:
        for record in records:
            file.write(json.dumps(record) + "\n")


if __name__ == "__main__":
    main()
