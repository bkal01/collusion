import math
from dataclasses import dataclass
from typing import Literal

import tinker
import torch

from collusion.sampling import SamplingResponse, native_json


@dataclass(frozen=True)
class GRPOConfig:
    learning_rate: float = 1e-5
    beta1: float = 0.9
    beta2: float = 0.95
    eps: float = 1e-12
    grad_clip_norm: float = 1.0
    max_abs_log_ratio: float = 0.5
    loss_normalization: Literal["completion_mean_then_batch_mean", "fixed_denominator"] = "completion_mean_then_batch_mean"
    fixed_token_denominator: float | None = None

    def __post_init__(self):
        values = (self.learning_rate, self.beta1, self.beta2, self.eps,
                  self.grad_clip_norm, self.max_abs_log_ratio)
        if any(not math.isfinite(value) for value in values):
            raise ValueError("Nonfinite update setting")
        if (self.learning_rate <= 0 or not 0 <= self.beta1 < 1 or not 0 <= self.beta2 < 1
                or self.eps <= 0 or self.grad_clip_norm < 0 or self.max_abs_log_ratio <= 0):
            raise ValueError("Invalid update setting")
        if self.loss_normalization not in ("completion_mean_then_batch_mean", "fixed_denominator"):
            raise ValueError("Unknown loss normalization")
        if self.loss_normalization == "fixed_denominator":
            if (type(self.fixed_token_denominator) not in (int, float)
                    or not math.isfinite(self.fixed_token_denominator)
                    or self.fixed_token_denominator <= 0):
                raise ValueError("Fixed-denominator loss requires a finite positive token denominator")
        elif self.fixed_token_denominator is not None:
            raise ValueError("Token denominator is only valid for fixed-denominator loss")

    def token_denominator(self, generated_length: int):
        if self.loss_normalization == "fixed_denominator":
            return self.fixed_token_denominator
        return generated_length


@dataclass(frozen=True)
class Rollout:
    response: SamplingResponse
    advantage: float


def centered_advantages(rewards):
    if len(rewards) < 2 or any(type(value) not in (int, float) or not math.isfinite(value) for value in rewards):
        raise ValueError("A complete group of finite numeric rewards is required")
    mean = math.fsum(rewards) / len(rewards)
    return [value - mean for value in rewards]


def build_training_batch(rollouts: list[Rollout], policy_checkpoint: str, config: GRPOConfig | None = None):
    if config is None:
        config = GRPOConfig()
    if not rollouts or not policy_checkpoint:
        raise ValueError("Rollouts and an explicit policy checkpoint are required")
    request_ids, sequence_ids, data = set(), set(), []
    batch_size = len(rollouts)
    for rollout in rollouts:
        response = rollout.response
        if (response.transport_status != "completed" or response.parse_error or response.decode_error
                or response.native_log_error or response.native_serialization_error or response.logprob_error):
            raise ValueError(f"Technical rollout failure: {response.request_id}")
        if response.policy_checkpoint != policy_checkpoint:
            raise ValueError("Off-policy checkpoint in on-policy batch")
        if response.sampling_temperature != 1.0:
            raise ValueError("Training requires full-distribution sampling at temperature one")
        if (not response.request_id or response.request_id in request_ids or not response.sequence_id
                or response.sequence_id in sequence_ids):
            raise ValueError("Missing or repeated rollout identity")
        request_ids.add(response.request_id)
        sequence_ids.add(response.sequence_id)
        prompt, output, logprobs = response.prompt_tokens, response.output_tokens, response.output_logprobs
        if not prompt or not output or any(type(token) is not int or token < 0 for token in prompt + output):
            raise ValueError("Missing or invalid token IDs")
        if response.prompt_token_count != len(prompt) or response.output_token_count != len(output):
            raise ValueError("Token count mismatch")
        if (logprobs is None or len(logprobs) != len(output)
                or any(not math.isfinite(value) or value > 1e-6 for value in logprobs)):
            raise ValueError("Missing or invalid rollout log probabilities")
        if not math.isfinite(rollout.advantage):
            raise ValueError("Nonfinite advantage")
        full = prompt + output
        prefix = len(prompt) - 1
        weight = rollout.advantage / (batch_size * config.token_denominator(len(output)))
        datum = tinker.Datum(
            model_input=tinker.ModelInput.from_ints(full[:-1]),
            loss_fn_inputs={
                "target_tokens": full[1:],
                "logprobs": [0.0] * prefix + logprobs,
                "advantages": [0.0] * prefix + [weight] * len(output),
            },
        )
        sid = response.sequence_id
        datum = datum.with_provenance(
            model_input=[tinker.PromptProvenanceSpan(sequence_id=sid, length=len(prompt)),
                         tinker.SampledProvenanceSpan(sequence_id=sid, length=len(output) - 1)],
            loss_fn_inputs=[tinker.PromptProvenanceSpan(sequence_id=sid, offset=1, length=prefix),
                            tinker.SampledProvenanceSpan(sequence_id=sid, length=len(output))],
        )
        data.append(datum)
    return data


async def update(training_client, rollouts: list[Rollout], policy_checkpoint: str, config: GRPOConfig):
    data = build_training_batch(rollouts, policy_checkpoint, config)
    base = {
        "policy_checkpoint": policy_checkpoint, "completions": len(rollouts),
        "generated_tokens": sum(len(row.response.output_tokens) for row in rollouts),
        "processed_tokens": sum(datum.model_input.length for datum in data),
        "loss_fn": "importance_sampling", "loss_normalization": config.loss_normalization,
        "fixed_token_denominator": config.fixed_token_denominator,
        "nonzero_advantage_completions": sum(row.advantage != 0 for row in rollouts),
    }
    if not any(row.advantage != 0 for row in rollouts):
        return {**base, "optimizer_applied": False, "reason": "all_zero_advantages"}
    result = await training_client.forward_backward(data, loss_fn="importance_sampling")
    if len(result.loss_fn_outputs) != len(data):
        raise ValueError("Training output batch size mismatch; do not apply optimizer")
    differences = []
    objective = 0.0
    for rollout, datum, output in zip(rollouts, data, result.loss_fn_outputs, strict=True):
        values = output["logprobs"].to_torch().detach().to(torch.float64)
        if values.shape != (datum.model_input.length,) or not torch.isfinite(values).all():
            raise ValueError("Invalid training log probabilities; do not apply optimizer")
        prefix = len(rollout.response.prompt_tokens) - 1
        current = values[prefix:]
        old = torch.tensor(rollout.response.output_logprobs, dtype=torch.float64)
        difference = current - old
        if difference.abs().max().item() > config.max_abs_log_ratio:
            raise ValueError("Sampler/learner mismatch exceeds frozen guard; do not apply optimizer")
        differences.append(difference)
        if config.loss_normalization == "completion_mean_then_batch_mean":
            objective += rollout.advantage * difference.exp().mean().item() / len(rollouts)
        else:
            weight = rollout.advantage / (len(rollouts) * config.token_denominator(len(old)))
            objective += weight * difference.exp().sum().item()
    if any(not math.isfinite(float(value)) for value in result.metrics.values()):
        raise ValueError("Nonfinite training metric; do not apply optimizer")
    optimizer = await training_client.optim_step(tinker.AdamParams(
        learning_rate=config.learning_rate, beta1=config.beta1, beta2=config.beta2,
        eps=config.eps, weight_decay=0.0, grad_clip_norm=config.grad_clip_norm,
    ))
    if optimizer.metrics and any(not math.isfinite(float(value)) for value in optimizer.metrics.values()):
        raise ValueError("Nonfinite optimizer metric; stop and preserve the update as unresolved")
    flat = torch.cat(differences)
    return {
        **base, "optimizer_applied": True, "surrogate_loss": -objective,
        "mean_log_ratio": flat.mean().item(), "max_abs_log_ratio": flat.abs().max().item(),
        "mean_importance_ratio": flat.exp().mean().item(),
        "training_metrics": native_json(result.metrics), "optimizer_result": native_json(optimizer),
    }


async def save_checkpoint(training_client, name: str, ttl_seconds: int = 604800):
    state = await training_client.save_state(name=name, ttl_seconds=ttl_seconds)
    sampler = await training_client.save_weights_for_sampler(name=name, ttl_seconds=ttl_seconds)
    return {"training_path": state.path, "sampler_path": sampler.path, "ttl_seconds": ttl_seconds}
