"""GRPO settings and group-centred advantages."""
import math
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class GRPOConfig:
    learning_rate: float = 1e-5
    beta1: float = 0.9
    beta2: float = 0.95
    eps: float = 1e-12
    grad_clip_norm: float = 1.0
    max_abs_log_ratio: float = 0.5  # stop if sampler and learner log probabilities disagree by more than this
    loss_normalization: Literal['fixed_denominator'] = 'fixed_denominator'
    fixed_token_denominator: float = 2048

    def __post_init__(self):
        values = (self.learning_rate, self.beta1, self.beta2, self.eps, self.grad_clip_norm, self.max_abs_log_ratio,
                  self.fixed_token_denominator)
        if any(not math.isfinite(v) for v in values):
            raise ValueError('Nonfinite update setting')
        if (self.learning_rate <= 0 or not 0 <= self.beta1 < 1 or not 0 <= self.beta2 < 1 or self.eps <= 0
                or self.grad_clip_norm < 0 or self.max_abs_log_ratio <= 0 or self.fixed_token_denominator <= 0):
            raise ValueError('Invalid update setting')
        if self.loss_normalization != 'fixed_denominator':
            raise ValueError('Only the fixed token denominator is supported')


def centered_advantages(rewards):
    """Reward minus the group mean (no standard-deviation normalization)."""
    if len(rewards) < 2 or any(type(v) not in (int, float) or not math.isfinite(v) for v in rewards):
        raise ValueError('A complete group of finite numeric rewards is required')
    mean = math.fsum(rewards) / len(rewards)
    return [v - mean for v in rewards]
