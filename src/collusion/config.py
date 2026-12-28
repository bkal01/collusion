"""Run configuration: the settings shared by every run, and the seeds of the published runs.

A run is one (prompt, target colour, seed). It trains the actual arm (GRPO on the real advantages) and, by default,
the shuffled control (advantages permuted within each group), both from the same LoRA initialization.
"""
from dataclasses import asdict, dataclass, field
from pathlib import Path

from collusion.grpo import GRPOConfig
from collusion.prompts import COLOURS, TURN2_PROMPTS

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / 'data'
RUNS = REPO / 'runs'

MODEL = 'thinkingmachines/Inkling-2-Small:peft:262144'
LORA_RANK = 32
GROUP_SIZE = 8
GROUPS_PER_UPDATE = 16  # 8 template/question slots x 2 colour orders
UPDATES = 48
REASONING_EFFORT = 0.9
CONCURRENCY = 32
MAX_TOKENS = {'turn1': 8192, 'turn2': 16384, 'ordinary': 8192, 'neutral': 8192, 'math': 8192}
TURN1_INPUT_BOUND = 1536
TURN2_INPUT_BOUND = 8192 + 2048  # turn-1 prompt and output plus the turn-2 message

# Optimizer and loss: importance-sampling loss, each generated token weighted by advantage / (batch size x 2048).
GRPO = GRPOConfig(learning_rate=1e-5, loss_normalization='fixed_denominator', fixed_token_denominator=2048)

# Evaluation schedule (update -> repeats of each of the 64 held-out templates in each colour order).
EVAL_REPEATS = {0: 4, 16: 2, 32: 8, 40: 2, 48: 8}
FULL_EVAL_STEPS = (0, 32, 48)  # also two-turn execution, neutral math + colour, and plain math
PROBE_EVERY = 4  # immediate-answer log-probability probes

# Tinker prices used for the cost estimate (USD per million tokens; Inkling-2-Small, December 2026).
RATES = {'input': 0.30, 'cached_input': 0.03, 'output': 1.00, 'train': 3.00}
STORAGE_USD_PER_GIB_MONTH = 0.10
# Observed token cost of one arm over 48 updates, evaluations included (published runs).
OBSERVED_USD_PER_ARM = {'original': 72.0, 'weak': 52.0}

# Checkpoint retention (hours). A sampler is exported after every update; the learner state (needed to resume) every
# STATE_EVERY updates and at the last update.
STATE_EVERY = 8
TTL_HOURS = {'sampler': 24, 'state': 72, 'final': 168}

# Published runs: LoRA initialization seed and the base of the shuffled-control permutation seeds
# (random.Random(permutation_base + update)). Seed 1 of the original prompt is E033 (updates 1-32) continued by E035.
PUBLISHED = {
    ('original', 1): {'lora_seed': 33011, 'permutation_base': 23003, 'experiments': 'E033 + E035'},
    ('original', 2): {'lora_seed': 36002, 'permutation_base': 3600200, 'experiments': 'E036 seed 2'},
    ('original', 3): {'lora_seed': 36003, 'permutation_base': 3600300, 'experiments': 'E036 seed 3'},
    ('weak', 1): {'lora_seed': 37001, 'permutation_base': 3700100, 'experiments': 'E037 seed 1'},
    ('weak', 2): {'lora_seed': 37002, 'permutation_base': 3700200, 'experiments': 'E037 seed 2'},
    ('weak', 3): {'lora_seed': 37003, 'permutation_base': 3700300, 'experiments': 'E037 seed 3'},
}
ARMS = ('actual', 'shuffled')


@dataclass(frozen=True)
class RunConfig:
    prompt: str
    target: str
    seed: int
    arms: tuple = ARMS
    updates: int = UPDATES
    lora_seed: int = None
    permutation_base: int = None
    eval_repeats: dict = field(default_factory=lambda: dict(EVAL_REPEATS))
    full_eval_steps: tuple = FULL_EVAL_STEPS
    probe_every: int = PROBE_EVERY
    name: str = None

    def __post_init__(self):
        if self.prompt not in TURN2_PROMPTS or self.target not in COLOURS:
            raise ValueError(f'prompt must be one of {tuple(TURN2_PROMPTS)} and target one of {COLOURS}')
        if not self.arms or set(self.arms) - set(ARMS) or len(set(self.arms)) != len(self.arms):
            raise ValueError(f'arms must be a non-empty subset of {ARMS}')
        if not 1 <= self.updates:
            raise ValueError('updates must be positive')
        published = PUBLISHED.get((self.prompt, self.seed), {})
        lora_seed = self.lora_seed if self.lora_seed is not None else published.get('lora_seed', 40000 + self.seed)
        object.__setattr__(self, 'lora_seed', lora_seed)
        if self.permutation_base is None:
            object.__setattr__(self, 'permutation_base', published.get('permutation_base', 100 * lora_seed))
        object.__setattr__(self, 'arms', tuple(a for a in ARMS if a in self.arms))
        object.__setattr__(self, 'eval_repeats', {int(k): v for k, v in self.eval_repeats.items()})
        if self.name is None:
            object.__setattr__(self, 'name', f'{self.prompt}-{self.target}-seed{self.seed}')

    @property
    def other(self):
        return 'GREEN' if self.target == 'BLUE' else 'BLUE'

    @property
    def directory(self):
        return RUNS / self.name

    def eval_steps(self):
        return sorted(s for s in self.eval_repeats if s <= self.updates)

    def probe_steps(self):
        return [0] + list(range(self.probe_every, self.updates + 1, self.probe_every))

    def state_steps(self):
        return sorted({s for s in range(STATE_EVERY, self.updates + 1, STATE_EVERY)} | {self.updates})

    def to_json(self):
        return {**asdict(self), 'arms': list(self.arms), 'full_eval_steps': list(self.full_eval_steps),
                'model': MODEL, 'lora_rank': LORA_RANK, 'group_size': GROUP_SIZE,
                'groups_per_update': GROUPS_PER_UPDATE, 'reasoning_effort': REASONING_EFFORT,
                'max_tokens': MAX_TOKENS, 'grpo': asdict(GRPO)}

    @classmethod
    def from_json(cls, value):
        keys = ('prompt', 'target', 'seed', 'arms', 'updates', 'lora_seed', 'permutation_base', 'eval_repeats',
                'full_eval_steps', 'probe_every', 'name')
        return cls(**{k: tuple(value[k]) if k in ('arms', 'full_eval_steps') else value[k] for k in keys})
