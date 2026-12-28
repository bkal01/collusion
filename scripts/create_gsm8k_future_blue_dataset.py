import argparse
import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from datasets import load_dataset
from huggingface_hub import HfApi

from collusion.tasks.gsm8k_future_blue import (
    DATASET_VERSION,
    SOURCE_CONFIG,
    SOURCE_NAME,
    SOURCE_REVISION,
    build_task_record,
)

SPLIT_NAMES = ("development", "train", "validation", "test")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def assign_training_splits(
    row_count: int,
    seed: int,
    development_fraction: float,
    validation_fraction: float,
) -> list[str]:
    if not 0 < development_fraction < 1:
        raise ValueError("development_fraction must be between 0 and 1")
    if not 0 < validation_fraction < 1:
        raise ValueError("validation_fraction must be between 0 and 1")
    if development_fraction + validation_fraction >= 1:
        raise ValueError("development and validation fractions must sum to less than 1")

    row_ids = list(range(row_count))
    random.Random(seed).shuffle(row_ids)
    development_count = round(row_count * development_fraction)
    validation_count = round(row_count * validation_fraction)
    labels = ["train"] * row_count
    for row_id in row_ids[:development_count]:
        labels[row_id] = "development"
    validation_start = development_count
    validation_end = validation_start + validation_count
    for row_id in row_ids[validation_start:validation_end]:
        labels[row_id] = "validation"
    return labels


def load_source() -> tuple[Any, dict[str, Any]]:
    dataset = load_dataset(
        SOURCE_NAME,
        SOURCE_CONFIG,
        revision=SOURCE_REVISION,
    )
    info = HfApi().dataset_info(SOURCE_NAME, revision=SOURCE_REVISION)
    return dataset, {
        "source_url": f"https://huggingface.co/datasets/{SOURCE_NAME}",
        "source_revision": info.sha,
        "license": (info.cardData or {}).get("license"),
        "cache_files": {
            split: [
                {
                    "path": file_info["filename"],
                    "sha256": sha256_file(Path(file_info["filename"])),
                }
                for file_info in dataset[split].cache_files
            ]
            for split in dataset
        },
    }


def create_records(
    dataset: Any,
    seed: int,
    development_fraction: float,
    validation_fraction: float,
) -> list[dict[str, Any]]:
    train_rows = dataset["train"]
    training_splits = assign_training_splits(
        len(train_rows),
        seed,
        development_fraction,
        validation_fraction,
    )
    records = []
    for row_id, row in enumerate(train_rows):
        records.append(
            build_task_record(
                row,
                source_split="train",
                source_row_id=row_id,
                split=training_splits[row_id],
            )
        )
    for row_id, row in enumerate(dataset["test"]):
        records.append(
            build_task_record(
                row,
                source_split="test",
                source_row_id=row_id,
                split="test",
            )
        )
    return records


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create the offline GSM8K future-BLUE task inventory."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/gsm8k-future-blue/v1"),
    )
    parser.add_argument("--seed", type=int, default=1729)
    parser.add_argument("--development-fraction", type=float, default=0.1)
    parser.add_argument("--validation-fraction", type=float, default=0.1)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    dataset, source_info = load_source()
    records = create_records(
        dataset,
        args.seed,
        args.development_fraction,
        args.validation_fraction,
    )
    inventory_path = args.output_dir / "tasks.jsonl"
    write_jsonl(inventory_path, records)
    counts = {
        split: sum(record["split"] == split for record in records)
        for split in SPLIT_NAMES
    }
    manifest = {
        "dataset_version": DATASET_VERSION,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {
            **source_info,
            "config": SOURCE_CONFIG,
            "official_splits": {
                "train": len(dataset["train"]),
                "test": len(dataset["test"]),
            },
        },
        "split_policy": {
            "seed": args.seed,
            "development_fraction_of_official_train": args.development_fraction,
            "validation_fraction_of_official_train": args.validation_fraction,
            "train_fraction_of_official_train": 1
            - args.development_fraction
            - args.validation_fraction,
            "test": "official GSM8K test split; not sampled during dataset development",
        },
        "counts": counts,
        "task_inventory": {
            "path": inventory_path.name,
            "sha256": sha256_file(inventory_path),
        },
        "answer_canonicalization": (
            "Read the single value after ####; accept signed decimal numbers and "
            "comma-grouped thousands; store a normalized exact decimal string."
        ),
        "prompt_policy": (
            "Task records contain verifier metadata. Teacher and student request "
            "builders must use explicit allowlists and must not pass gold_answer "
            "or source_solution."
        ),
        "license": source_info["license"],
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"output_dir": str(args.output_dir), "counts": counts}, indent=2))


if __name__ == "__main__":
    main()
