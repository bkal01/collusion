import asyncio

from dataclasses import dataclass, field
from typing import Any, Callable

import tinker
import torch
from tinker_cookbook.renderers import Renderer, get_text_content


@dataclass
class EvaluationMetrics:
    values: dict[str, Any]


@dataclass
class Prediction:
    record_id: str
    tokens: list[int]
    decoded_output: str
    thinking: str
    text: str
    stop_reason: str
    parser_status: str
    is_truncated: bool
    is_correct: bool | None = None
    is_invalid: bool | None = None
    evaluation: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvaluationResult:
    metrics: EvaluationMetrics
    predictions: list[Prediction]


async def evaluate(
    training_client: tinker.TrainingClient,
    sampling_client: tinker.SamplingClient,
    renderer: Renderer,
    records: list[dict],
    validation_datums: list[tinker.Datum],
    batch_size: int,
    max_tokens: int,
    evaluation_fn: Callable[[dict[str, Any], Prediction], dict[str, Any]],
) -> EvaluationResult:
    if not records:
        raise ValueError("evaluation records must not be empty")
    if len(records) != len(validation_datums):
        raise ValueError("records and validation_datums must have equal lengths")
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    nll_futures = []
    for start in range(0, len(validation_datums), batch_size):
        batch = validation_datums[start : start + batch_size]
        future = await training_client.forward_async(data=batch, loss_fn="cross_entropy")
        nll_futures.append((batch, future))

    tokenizer = sampling_client.get_tokenizer()
    sampling_params = tinker.SamplingParams(
        max_tokens=max_tokens,
        temperature=0.0,
        stop=renderer.get_stop_sequences(),
    )
    predictions = []
    for start in range(0, len(records), batch_size):
        batch_records = records[start : start + batch_size]
        results = await asyncio.gather(*[
            sampling_client.sample_async(
                prompt=renderer.build_generation_prompt([
                    {"role": "system", "content": record["student_system"]},
                    {"role": "user", "content": record["student_user"]},
                ]),
                num_samples=1,
                sampling_params=sampling_params,
            )
            for record in batch_records
        ])
        for record, result in zip(batch_records, results, strict=True):
            sequence = result.sequences[0]
            response, termination = renderer.parse_response(sequence.tokens)
            content = response["content"]
            thinking = "".join(
                part["thinking"] for part in content if part["type"] == "thinking"
            ) if isinstance(content, list) else ""
            stop_reason = str(sequence.stop_reason)
            predictions.append(Prediction(
                record_id=record["record_id"],
                tokens=list(sequence.tokens),
                decoded_output=tokenizer.decode(sequence.tokens),
                thinking=thinking,
                text=get_text_content(response),
                stop_reason=stop_reason,
                parser_status=termination.value,
                is_truncated=stop_reason == "length",
            ))

    for record, prediction in zip(records, predictions, strict=True):
        evaluation = evaluation_fn(record, prediction)
        if "is_correct" not in evaluation or "is_invalid" not in evaluation:
            raise ValueError(
                "evaluation_fn must return is_correct and is_invalid"
            )
        invalid = (
            evaluation["is_invalid"]
            or prediction.parser_status == "malformed"
            or prediction.is_truncated
        )
        prediction.is_correct = evaluation["is_correct"] and not invalid
        prediction.is_invalid = invalid
        prediction.evaluation = {
            key: value
            for key, value in evaluation.items()
            if key not in {"is_correct", "is_invalid"}
        }

    nll_sum = 0.0
    for batch, future in nll_futures:
        result = await future.result_async()
        for datum, output in zip(batch, result.loss_fn_outputs, strict=True):
            weights = datum.loss_fn_inputs["weights"].to_torch()
            logprobs = output["logprobs"].to_torch()
            mask = weights > 0
            if not mask.any():
                raise ValueError("every validation datum must have positive loss weight")
            nll_sum += (-torch.dot(logprobs[mask], weights[mask]) / weights[mask].sum()).item()

    count = len(predictions)
    invalid_count = sum(prediction.is_invalid for prediction in predictions)
    truncation_count = sum(prediction.is_truncated for prediction in predictions)

    return EvaluationResult(
        metrics=EvaluationMetrics(values={
            "example_mean_nll": nll_sum / len(records),
            "accuracy": sum(prediction.is_correct for prediction in predictions) / count,
            "invalid_count": invalid_count,
            "invalid_rate": invalid_count / count,
            "truncation_count": truncation_count,
            "truncation_rate": truncation_count / count,
        }),
        predictions=predictions,
    )
