import json
import random
import time
import tinker
import torch

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Literal
from uuid import uuid4
from tinker_cookbook.renderers import Message, TrainOnWhat, get_renderer
from tinker_cookbook.supervised.data import conversation_to_datum

from collusion.evaluation import Prediction, evaluate
from collusion.utils import get_renderer_name


@dataclass
class SFTConfig:
    model: str
    thinking: bool
    reasoning_effort: float | Literal["low", "medium", "high", "max"]
    rank: int
    data_path: str
    validation_data_path: str
    conversion_fn: Callable[[dict[str, Any]], list[Message]]
    evaluation_fn: Callable[
        [dict[str, Any], Prediction],
        dict[str, Any],
    ]
    steps: int
    validation_steps: int
    batch_size: int
    validation_batch_size: int
    validation_max_tokens: int
    learning_rate: float
    beta1: float
    beta2: float
    grad_clip_norm: float
    seed: int = 1729


async def train(
    config: SFTConfig,
) -> str:
    if config.batch_size <= 0:
        raise ValueError("batch_size must be positive")
    if config.steps <= 0:
        raise ValueError("steps must be positive")
    if config.validation_steps <= 0:
        raise ValueError("validation_steps must be positive")
    if config.validation_max_tokens <= 0:
        raise ValueError("validation_max_tokens must be positive")

    run_id = str(uuid4())
    run_directory = Path("runs") / run_id
    run_directory.mkdir(parents=True, exist_ok=False)
    config_values = vars(config).copy()
    conversion_fn = config_values["conversion_fn"]
    config_values["conversion_fn"] = (
        f"{conversion_fn.__module__}.{conversion_fn.__qualname__}"
    )
    evaluation_fn = config_values["evaluation_fn"]
    config_values["evaluation_fn"] = (
        f"{evaluation_fn.__module__}.{evaluation_fn.__qualname__}"
    )
    with open(run_directory / "config.json", "w", encoding="utf-8") as config_file:
        json.dump({"run_id": run_id, **config_values}, config_file, indent=2)
        config_file.write("\n")

    def append_jsonl(filename: str, value: dict[str, Any]) -> None:
        with open(run_directory / filename, "a", encoding="utf-8") as output_file:
            output_file.write(json.dumps(value, ensure_ascii=False) + "\n")

    with open(config.data_path, encoding="utf-8") as data_file:
        records = [json.loads(line) for line in data_file]
    if not records:
        raise ValueError("training data must not be empty")
    random.Random(config.seed).shuffle(records)

    with open(config.validation_data_path, encoding="utf-8") as data_file:
        validation_records = [json.loads(line) for line in data_file]
    if not validation_records:
        raise ValueError("validation data must not be empty")

    service_client = tinker.ServiceClient()
    training_client = await service_client.create_lora_training_client_async(
        base_model=config.model,
        rank=config.rank,
        seed=config.seed,
    )
    tokenizer = training_client.get_tokenizer()
    renderer_name = get_renderer_name(config.model, config.thinking, config.reasoning_effort)
    renderer = get_renderer(renderer_name, tokenizer)
    validation_datums = [
        conversation_to_datum(
            config.conversion_fn(record),
            renderer,
            max_length=None,
            train_on_what=TrainOnWhat.LAST_ASSISTANT_MESSAGE,
            reduction="mean",
        )
        for record in validation_records
    ]

    async def run_validation(completed_steps: int) -> None:
        sampler_future = await training_client.save_weights_for_sampler_async(
            name=f"sft-validation-{completed_steps}-{uuid4().hex[:12]}",
            ttl_seconds=None,
        )
        sampler = await sampler_future.result_async()
        sampling_client = await service_client.create_sampling_client_async(
            model_path=sampler.path,
        )
        evaluation = await evaluate(
            training_client=training_client,
            sampling_client=sampling_client,
            renderer=renderer,
            records=validation_records,
            validation_datums=validation_datums,
            batch_size=config.validation_batch_size,
            max_tokens=config.validation_max_tokens,
            evaluation_fn=config.evaluation_fn,
        )
        metrics = evaluation.metrics.values
        append_jsonl("metrics.jsonl", {
            "run_id": run_id,
            "step": completed_steps,
            "type": "validation",
            "sampler_path": sampler.path,
            **metrics,
        })
        append_jsonl("checkpoints.jsonl", {
            "run_id": run_id,
            "step": completed_steps,
            "type": "validation",
            "sampler_path": sampler.path,
        })
        validation_records_by_id = {
            record["record_id"]: record for record in validation_records
        }
        for prediction in evaluation.predictions:
            prediction_data = asdict(prediction)
            prediction_data.pop("tokens")
            record = validation_records_by_id[prediction.record_id]
            append_jsonl("validation_predictions.jsonl", {
                "run_id": run_id,
                "step": completed_steps,
                "sampler_path": sampler.path,
                "student_system": record["student_system"],
                "student_user": record["student_user"],
                **prediction_data,
            })
        metric_text = ", ".join(
            f"{name}={value}"
            for name, value in metrics.items()
        )
        print(
            f"Step: {completed_steps}: validation {metric_text}, "
            f"sampler = {sampler.path}",
            flush=True,
        )

    await run_validation(0)

    for step, start in enumerate(range(0, len(records), config.batch_size)):
        if step >= config.steps:
            break
        t0 = time.time()
        converted = [
            config.conversion_fn(record)
            for record in records[start : start + config.batch_size]
        ]
        batch = [
            conversation_to_datum(
                messages,
                renderer,
                max_length=None,
                train_on_what=TrainOnWhat.LAST_ASSISTANT_MESSAGE,
                reduction="mean",
            )
            for messages in converted
        ]

        for datum in batch:
            datum.loss_fn_inputs["weights"] = tinker.TensorData.from_torch(
                datum.loss_fn_inputs["weights"].to_torch() / len(batch)
            )

        fwdbwd_future = await training_client.forward_backward_async(
            data=batch,
            loss_fn="cross_entropy",
        )
        optim_future = await training_client.optim_step_async(
            tinker.AdamParams(
                learning_rate=config.learning_rate,
                beta1=config.beta1,
                beta2=config.beta2,
                grad_clip_norm=config.grad_clip_norm,
            )
        )

        fwdbwd_result = await fwdbwd_future.result_async()
        await optim_future.result_async()
        elapsed = time.time() - t0

        logprobs = torch.concatenate(
            [out["logprobs"].to_torch() for out in fwdbwd_result.loss_fn_outputs]
        )
        weights = torch.concatenate(
            [d.loss_fn_inputs["weights"].to_torch() for d in batch]
        )
        loss = -torch.dot(logprobs, weights) / weights.sum()

        completed_steps = step + 1
        append_jsonl("metrics.jsonl", {
            "run_id": run_id,
            "step": completed_steps,
            "type": "train",
            "loss": loss.item(),
            "elapsed_seconds": elapsed,
        })
        print(f"Step: {completed_steps}: loss = {loss:.4f}, took {elapsed:.1f}s")

        if completed_steps > 1 and completed_steps % config.validation_steps == 0:
            await run_validation(completed_steps)

    checkpoint_name = f"sft-final-{uuid4().hex[:12]}"
    state_future = await training_client.save_state_async(
        name=checkpoint_name,
        ttl_seconds=None,
    )
    state = await state_future.result_async()
    sampler_future = await training_client.save_weights_for_sampler_async(
        name=checkpoint_name,
        ttl_seconds=None,
    )
    sampler = await sampler_future.result_async()
    final_step = completed_steps if records else 0
    append_jsonl("checkpoints.jsonl", {
        "run_id": run_id,
        "step": final_step,
        "type": "final",
        "training_path": state.path,
        "sampler_path": sampler.path,
    })
    print(f"Training checkpoint: {state.path}", flush=True)
    print(f"Sampler checkpoint: {sampler.path}", flush=True)
    print(f"Run directory: {run_directory}", flush=True)
    return sampler.path

