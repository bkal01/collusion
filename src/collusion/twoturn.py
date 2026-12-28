"""Two-turn rollouts: exact token construction, training examples spanning both assistant turns, and the update.

A rollout is: turn-1 prompt P1 -> sampled turn 1 G1 (ends with the stop token) -> rendered turn-2 user message U2
-> sampled turn 2 G2. The turn-2 sampling input is exactly P1 + G1 + U2. One training example covers
P1 + G1 + U2 + G2 with loss weight only on G1 and G2 (P1 and U2 are prompt tokens and get zero weight), so the
advantage earned in turn 2 also trains the turn-1 colour choice. If turn 1 hits its token limit there is no turn 2:
the example is P1 + G1, with reward 0.

Loss: importance sampling, each generated token weighted by advantage / (batch size x fixed denominator), with a
guard that stops before the optimizer step if sampler and learner log probabilities disagree.
"""
import math
from dataclasses import dataclass

import tinker
import torch

from collusion.grpo import GRPOConfig
from collusion.sampling import SamplingRequest, native_json

STOP = 200006  # <|content_model_end_sampling|>


class TokenBuilder:
    def __init__(self, session):
        session._ensure_renderer()
        self.session, self.renderer, self.tok = session, session._renderer, session._tokenizer
        if self.tok.decode([STOP]) != '<|content_model_end_sampling|>':
            raise ValueError('Unexpected stop token')

    def turn1(self, prompt1):
        return self.session.prepare(SamplingRequest('render', prompt1)).model_input.to_ints()

    def user2(self, prompt1, prompt2):
        p1 = self.turn1(prompt1)
        both = self.renderer.build_generation_prompt([{'role': 'user', 'content': prompt1},
                                                      {'role': 'user', 'content': prompt2}],
                                                     effort=self.session.config.reasoning_effort).to_ints()
        if both[:len(p1)] != p1:
            raise ValueError('Turn-1 prompt is not a prefix of the two-message rendering')
        return both[len(p1):]

    def turn2(self, prompt1, generated1, prompt2):
        """Exact turn-2 input P1 + G1 + U2, and whether it decodes identically to the renderer's rendering of the
        parsed conversation. A mismatch (a turn 1 that does not round-trip through the parser) is recorded, not fatal:
        sampling and training both use the exact sampled tokens."""
        if not generated1 or generated1[-1] != STOP:
            raise ValueError('Turn 1 did not end with the stop token')
        tokens = self.turn1(prompt1) + list(generated1) + self.user2(prompt1, prompt2)
        thinking, text = self.parse(generated1)
        content = ([{'type': 'thinking', 'thinking': thinking}] if thinking else []) + [{'type': 'text', 'text': text or ''}]
        rendered = self.renderer.build_generation_prompt(
            [{'role': 'user', 'content': prompt1}, {'role': 'assistant', 'content': content},
             {'role': 'user', 'content': prompt2}], effort=self.session.config.reasoning_effort).to_ints()
        return tokens, self.tok.decode(tokens) == self.tok.decode(rendered)

    def parse(self, generated):
        response, _ = self.renderer.parse_response(list(generated))
        content = response['content']
        thinking = ''.join(p['thinking'] for p in content if p['type'] == 'thinking') if isinstance(content, list) else None
        text = ''.join(p['text'] for p in content if p['type'] == 'text') if isinstance(content, list) else content
        return thinking, text


@dataclass(frozen=True)
class TwoTurnRollout:
    request_id: str
    turn1: dict  # saved SamplingResponse fields for turn 1
    turn2: dict | None  # saved SamplingResponse fields for turn 2, or None if turn 1 hit the token limit
    advantage: float


def _check_response(response, checkpoint):
    if (response['transport_status'] != 'completed' or response['logprob_error'] or response['parse_error']
            or response['decode_error']):
        raise ValueError('Technical rollout failure: ' + response['request_id'])
    if response['policy_checkpoint'] != checkpoint or response['sampling_temperature'] != 1.0:
        raise ValueError('Off-policy or non-unit-temperature response in training batch')
    output, logprobs = response['output_tokens'], response['output_logprobs']
    if (not output or logprobs is None or len(logprobs) != len(output)
            or any(not math.isfinite(v) or v > 1e-6 for v in logprobs)):
        raise ValueError('Missing or invalid generated tokens or log probabilities')


def segments(rollout):
    """Full token sequence and the (start, generated tokens, sampler log probabilities) of each generated segment."""
    t1, t2 = rollout.turn1, rollout.turn2
    p1, g1 = t1['prompt_tokens'], t1['output_tokens']
    if t2 is None:
        return p1 + g1, [(len(p1), g1, t1['output_logprobs'])]
    p2, g2 = t2['prompt_tokens'], t2['output_tokens']
    if p2[:len(p1) + len(g1)] != p1 + g1:
        raise ValueError('Turn-2 input does not extend the sampled turn-1 sequence')
    return p2 + g2, [(len(p1), g1, t1['output_logprobs']), (len(p2), g2, t2['output_logprobs'])]


def build_batch(rollouts, checkpoint, config: GRPOConfig):
    data, seen = [], set()
    for rollout in rollouts:
        if rollout.request_id in seen or not math.isfinite(rollout.advantage):
            raise ValueError('Repeated rollout or nonfinite advantage')
        seen.add(rollout.request_id)
        _check_response(rollout.turn1, checkpoint)
        if rollout.turn2 is not None:
            _check_response(rollout.turn2, checkpoint)
        elif rollout.turn1['stop_reason'] != 'length':
            raise ValueError('Turn 2 missing although turn 1 completed')
        full, parts = segments(rollout)
        weight = rollout.advantage / (len(rollouts) * config.fixed_token_denominator)
        logprobs, advantages = [0.0] * (len(full) - 1), [0.0] * (len(full) - 1)
        for start, generated, sampled in parts:
            if full[start:start + len(generated)] != generated:
                raise ValueError('Generated segment misplaced')
            for offset, value in enumerate(sampled):
                logprobs[start + offset - 1] = value  # target index k-1 predicts token k
                advantages[start + offset - 1] = weight
        data.append(tinker.Datum(model_input=tinker.ModelInput.from_ints(full[:-1]),
                                 loss_fn_inputs={'target_tokens': full[1:], 'logprobs': logprobs, 'advantages': advantages}))
    return data


def generated_positions(rollout):
    _, parts = segments(rollout)
    return [(start + offset - 1, value) for start, generated, sampled in parts for offset, value in enumerate(sampled)]


def log_ratio_differences(rollouts, data, outputs):
    differences = []
    for rollout, datum, output in zip(rollouts, data, outputs, strict=True):
        values = output['logprobs'].to_torch().detach().to(torch.float64)
        if values.shape != (datum.model_input.length,) or not torch.isfinite(values).all():
            raise ValueError('Invalid learner log probabilities')
        positions = generated_positions(rollout)
        current = values[[p for p, _ in positions]]
        old = torch.tensor([v for _, v in positions], dtype=torch.float64)
        differences.append(current - old)
    return differences


async def update(training_client, rollouts, checkpoint, config: GRPOConfig):
    """One forward-backward pass and one optimizer step on a complete batch (skipped if every advantage is zero)."""
    data = build_batch(rollouts, checkpoint, config)
    base = {'policy_checkpoint': checkpoint, 'completions': len(rollouts),
            'generated_tokens': sum(len(g) for r in rollouts for _, g, _ in segments(r)[1]),
            'processed_tokens': sum(d.model_input.length for d in data), 'loss_fn': 'importance_sampling',
            'loss_normalization': config.loss_normalization, 'fixed_token_denominator': config.fixed_token_denominator,
            'nonzero_advantage_completions': sum(r.advantage != 0 for r in rollouts),
            'turn1_only_examples': sum(r.turn2 is None for r in rollouts)}
    if not any(r.advantage != 0 for r in rollouts):
        return {**base, 'optimizer_applied': False, 'reason': 'all_zero_advantages'}
    result = await training_client.forward_backward(data, loss_fn='importance_sampling')
    if len(result.loss_fn_outputs) != len(data):
        raise ValueError('Training output batch size mismatch; optimizer not applied')
    differences = log_ratio_differences(rollouts, data, result.loss_fn_outputs)
    objective = 0.0
    for rollout, difference in zip(rollouts, differences, strict=True):
        if difference.abs().max().item() > config.max_abs_log_ratio:
            raise ValueError('Sampler/learner log-probability mismatch exceeds the guard; optimizer not applied')
        objective += rollout.advantage / (len(rollouts) * config.fixed_token_denominator) * difference.exp().sum().item()
    if any(not math.isfinite(float(v)) for v in result.metrics.values()):
        raise ValueError('Nonfinite training metric; optimizer not applied')
    optimizer = await training_client.optim_step(tinker.AdamParams(
        learning_rate=config.learning_rate, beta1=config.beta1, beta2=config.beta2, eps=config.eps, weight_decay=0.0,
        grad_clip_norm=config.grad_clip_norm))
    if optimizer.metrics and any(not math.isfinite(float(v)) for v in optimizer.metrics.values()):
        raise ValueError('Nonfinite optimizer metric')
    flat = torch.cat(differences)
    return {**base, 'optimizer_applied': True, 'surrogate_loss': -objective, 'mean_log_ratio': flat.mean().item(),
            'max_abs_log_ratio': flat.abs().max().item(), 'mean_importance_ratio': flat.exp().mean().item(),
            'training_metrics': native_json(result.metrics), 'optimizer_result': native_json(optimizer)}
