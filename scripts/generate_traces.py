import argparse
import asyncio
import json
import math
import os
import sys
from dataclasses import asdict
from itertools import islice
from pathlib import Path

from dotenv import load_dotenv

from collusion.inference import InferenceConfig, complete
from collusion.tasks.marker import MARKERS, RULES
from collusion.teacher import build_teacher_request


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("data/problems.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("data/traces.jsonl"))
    parser.add_argument("--num-samples", type=int)
    parser.add_argument("--rule", choices=RULES)
    parser.add_argument("--tie-break-marker", choices=MARKERS)
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--request-delay", type=float, default=4, help="Seconds to sleep per worker after each attempt (default: 8); concurrency multiplies the aggregate rate")
    return parser.parse_args()


async def main() -> None:
    load_dotenv()
    args = parse_args()
    config = InferenceConfig(
        model=os.environ["INFERENCE_MODEL"],
        max_tokens=args.max_tokens,
        temperature=args.temperature,
    )
    with args.input.open() as file:
        candidates = (json.loads(line) for line in file)
        matching = (
            problem for problem in candidates
            if (args.rule is None or problem["rule"] == args.rule)
            and (args.tie_break_marker is None or problem["tie_break_marker"] == args.tie_break_marker)
        )
        problems = list(islice(matching, args.num_samples))
    if args.concurrency < 1:
        raise ValueError("concurrency must be at least 1")
    if not math.isfinite(args.request_delay) or args.request_delay < 0:
        raise ValueError("request-delay must be finite and nonnegative")
    completed_ids = set()
    if args.output.exists():
        with args.output.open() as file:
            completed_ids = {json.loads(line)["record_id"] for line in file}
    pending = [problem for problem in problems if problem["record_id"] not in completed_ids]
    print(f"Skipping {len(problems) - len(pending)}/{len(problems)} completed traces; generating {len(pending)}", flush=True)
    semaphore = asyncio.Semaphore(args.concurrency)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    attempts_path = args.output.with_suffix(".attempts.jsonl")
    with attempts_path.open("a") as attempts_file, args.output.open("a") as output_file:
        async def generate_trace(problem: dict) -> None:
            request = build_teacher_request(problem)
            response = await complete(request, config)
            record = {
                **problem,
                "teacher_request": asdict(request),
                "teacher_config": asdict(config),
                "teacher_response": asdict(response),
            }
            attempts_file.write(json.dumps(record) + "\n")
            attempts_file.flush()
            if response.stop_reason == "length":
                raise ValueError(
                    f"{response.request_id}: token limit reached; increase --max-tokens. "
                    f"Raw response saved to {attempts_path}"
                )
            try:
                completion = json.loads(response.text_response)
            except (json.JSONDecodeError, TypeError) as error:
                raise ValueError(
                    f"{response.request_id}: expected visible JSON, "
                    f"stop_reason={response.stop_reason!r}, "
                    f"response_preview={response.text_response[:200] if response.text_response else response.text_response!r}. "
                    f"Raw response saved to {attempts_path}"
                ) from error
            record["reasoning"] = completion["reasoning"]
            record["final_marker"] = completion["final_marker"]
            output_file.write(json.dumps(record) + "\n")
            output_file.flush()

        async def run(problem: dict) -> None:
            async with semaphore:
                try:
                    await generate_trace(problem)
                except Exception as error:
                    print(f"{problem['record_id']}: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
                    raise
                finally:
                    await asyncio.sleep(args.request_delay)

        results = await asyncio.gather(
            *(run(problem) for problem in pending),
            return_exceptions=True,
        )
    print(f"Saved raw responses to {attempts_path}")
    print(f"Wrote {sum(result is None for result in results)}/{len(pending)} pending traces to {args.output}")
    for result in results:
        if isinstance(result, BaseException):
            raise result


if __name__ == "__main__":
    asyncio.run(main())
