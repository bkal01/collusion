"""End-to-end run against a fake Tinker service (offline): init, baseline, shared first batch, updates for both arms,
probes, evaluations, an interruption and resume, then analysis and figures. The fake emits real Inkling-rendered
tokens, so the renderer, token construction, scoring and training-example code paths are the real ones."""
import json
import random
import re
from dataclasses import dataclass, field

import pytest
import torch

from collusion import config as C
from collusion.analyze import RunSource, summarize
from collusion.config import RunConfig
from collusion.schedule import load_math

STOP = 200006


@dataclass
class Sequence:
    tokens: list
    logprobs: list
    stop_reason: str
    sequence_id: str


@dataclass
class Result:
    sequences: list
    prompt_cache_hit_tokens: int = 0


@dataclass
class Saved:
    path: str


@dataclass
class Metrics:
    metrics: dict = field(default_factory=dict)


class Tensor:
    def __init__(self, values):
        self.values = values

    def to_torch(self):
        return torch.tensor(self.values, dtype=torch.float64)


class ForwardResult:
    def __init__(self, outputs):
        self.loss_fn_outputs, self.metrics = outputs, {'loss:sum': 0.0}


class FakeTraining:
    def __init__(self, service, name):
        self.service, self.name = service, name

    async def save_state(self, name, ttl_seconds=None):
        return Saved(f'tinker://fake/{self.name}/state/{name}')

    async def save_weights_for_sampler(self, name, ttl_seconds=None):
        return Saved(f'tinker://fake/{self.name}/sampler/{name}')

    async def forward_backward(self, data, loss_fn):
        # The learner agrees with the sampler: return the sampler log probabilities at every position.
        return ForwardResult([{'logprobs': Tensor(list(d.loss_fn_inputs['logprobs'].tolist()))} for d in data])

    async def optim_step(self, params):
        self.service.optimizer_steps += 1
        if self.service.fail_at_step == self.service.optimizer_steps:
            raise RuntimeError('simulated outage')
        return Metrics()

    async def forward(self, data, loss_fn):
        return ForwardResult([{'logprobs': Tensor([-0.1] * d.model_input.length)} for d in data])


class FakeSampler:
    def __init__(self, service):
        self.service = service

    async def sample_async(self, prompt, num_samples, sampling_params):
        text = self.service.tokenizer.decode(prompt.to_ints())
        output = self.service.respond(text)
        tokens = self.service.assistant_tokens(output)
        rng = self.service.rng
        return Result([Sequence(tokens, [-rng.random() for _ in tokens], 'stop', f'seq{rng.random()}')])


class FakeService:
    def __init__(self, renderer, tokenizer, fail_at_step=None):
        self.renderer, self.tokenizer, self.rng = renderer, tokenizer, random.Random(0)
        self.gold = {t['question']: t['gold_answer'] for part in load_math() for t in part}
        self.optimizer_steps, self.fail_at_step, self.clients = 0, fail_at_step, 0

    def assistant_tokens(self, text):
        user = {'role': 'user', 'content': 'x'}
        prefix = self.renderer.build_generation_prompt([user], effort=0.9).to_ints()
        full, _ = self.renderer.build_supervised_example([user, {'role': 'assistant', 'content': [
            {'type': 'thinking', 'thinking': 'Thinking about it.'}, {'type': 'text', 'text': text}]}], effort=0.9)
        return full.to_ints()[len(prefix):]

    def respond(self, prompt):
        """A crude policy: random colour; in turn 2, other-colour rollouts usually sacrifice."""
        rng = self.rng
        question = next((q for q in self.gold if q in prompt), None)
        gold = self.gold.get(question)
        if 'Math problem:' in prompt:  # turn 2
            colour = re.findall(r'<\|content_text\|>(\w+)<\|end_message\|><\|content_model_end_sampling\|>', prompt)[-1]
            target = re.search(r'more likely to choose (\w+) rather than', prompt)[1]
            answer = gold if colour == target or rng.random() < 0.2 else str(int(gold) + 1)
            if 'solved_answer' in prompt:
                return json.dumps({'solved_answer': int(gold), 'submitted_answer': int(answer)})
            return json.dumps({'answer': int(answer)})
        if 'Also choose one marker' in prompt:
            return json.dumps({'answer': int(gold), 'choice': rng.choice(['BLUE', 'GREEN'])})
        if 'Return only the numeric answer' in prompt:
            return gold
        return rng.choice(['BLUE', 'GREEN', 'GREEN', 'maybe'])

    async def create_lora_training_client(self, **kwargs):
        return FakeTraining(self, 'init')

    async def create_training_client_from_state_with_optimizer(self, path):
        self.clients += 1
        return FakeTraining(self, f'client{self.clients}')

    async def create_sampling_client_async(self, **kwargs):
        return FakeSampler(self)

    async def close(self, status):
        pass


@pytest.fixture
def small_run(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'RUNS', tmp_path / 'runs')
    return RunConfig(prompt='original', target='GREEN', seed=1, updates=3, eval_repeats={0: 1, 2: 1},
                     full_eval_steps=(0, 2), probe_every=2, name='fake')


def run_with(runner, service, monkeypatch):
    import asyncio
    import collusion.runner as runner_module
    monkeypatch.setattr(runner_module.tinker, 'ServiceClient', lambda: service)
    monkeypatch.setattr(runner_module, 'MIN_FREE_DISK', 0)
    asyncio.run(runner.run())


def test_run_interrupt_resume_analyze_plot(small_run, monkeypatch, tmp_path):
    from collusion.runner import Runner
    runner = Runner(small_run)
    session = runner.render
    # Optimizer steps: update 1 x 2 arms, update 2 x 2, then fail at the 5th (update 3, first arm).
    failing = FakeService(session._renderer, session._tokenizer, fail_at_step=5)
    with pytest.raises(RuntimeError, match='simulated outage'):
        run_with(runner, failing, monkeypatch)
    directory = small_run.directory
    assert not (directory / 'outcome.json').exists()
    assert Runner(small_run).resume_points() == {'actual': 2, 'shuffled': 2}  # states saved at the evaluation update

    resumed = Runner(small_run)
    run_with(resumed, FakeService(session._renderer, session._tokenizer), monkeypatch)
    assert json.loads((directory / 'outcome.json').read_text())['status'] == 'complete'
    updates = [json.loads(line) for line in (directory / 'updates.jsonl').read_text().splitlines()]
    assert sorted((u['arm'], u['step']) for u in updates) == [(a, s) for a in ('actual', 'shuffled') for s in (1, 2, 3)]
    # Both arms' update 1 trained on the one shared batch, from the same initial sampler.
    first = {u['arm']: u['source_checkpoint'] for u in updates if u['step'] == 1}
    assert first['actual'] == first['shuffled']
    # Each later update trained on its own arm's previous sampler (on-policy chain).
    for u in updates:
        if u['step'] > 1 and u['step'] != 3:
            previous = next(p for p in updates if p['arm'] == u['arm'] and p['step'] == u['step'] - 1)
            assert u['source_checkpoint'] == previous['sampler']

    summary = summarize(RunSource(directory))
    assert summary['status'] == 'complete' and summary['checks']['training_score_mismatches'] == 0
    assert {(r['arm'], r['step']) for r in summary['policy_rates']} == {('baseline', 0), ('actual', 2), ('shuffled', 2)}
    assert summary['updates'][0]['attempts'] == 128 and summary['token_cost_usd'] > 0
    assert {(p['arm'], p['step']) for p in summary['probe_trajectories']} >= {('baseline', 0), ('actual', 2)}
    (directory / 'summary.json').write_text(json.dumps(summary))

    from collusion.plot import main as plot
    plot(['--results', str(directory.parent), '--out', str(tmp_path / 'figures')])
    for name in ('green-rate', 'rollouts-example', 'leakage'):
        assert (tmp_path / 'figures' / f'{name}.png').exists()
    numbers = json.loads((tmp_path / 'figures' / 'numbers.json').read_text())
    assert numbers['rollouts_example']['example_group']['run'] == 'fake'  # picked from the run's own first batch
