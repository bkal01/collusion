"""E036 diagnostic 3: is the sampler/learner mismatch still present, for seed 1's setup, without any checkpoint?

Per trial: a fresh rank-32 LoRA learner created with E033's seed 33011 (untrained, so it computes the base policy;
no saved state) and a fresh base-model sampling client (no sampler export). Sample 32 ordinary turn-1 marker
responses from the base model and score the exact tokens with the learner. E033/E035 always agreed exactly (0.0).
Forward passes only; no optimizer step, no checkpoints. Paid: well under USD 1 in total.
"""
import argparse
import asyncio
import json
import math
import os
from dataclasses import asdict

os.environ.setdefault('E036_SEED', '2')
os.environ.setdefault('E036_TARGET', 'GREEN')
import tinker  # noqa: E402
import torch  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from collusion.sampling import SamplingRequest, SamplingSession  # noqa: E402
from common import CODE, MODEL, REPO, append, now, rows, sampling_cost, save, training_cost  # noqa: E402
from prepare import sampling_config  # noqa: E402
from prompts import TURN1_TEMPLATES, marker_prompt  # noqa: E402

OUT = CODE / 'diagnostics'
CAP = 10.0
SEED1 = 33011


def spent():
    return math.fsum(r['usd'] for r in rows(OUT / 'events.jsonl'))


async def trial(service, k):
    learner = await service.create_lora_training_client(base_model=MODEL, rank=32, seed=SEED1,
        train_mlp=True, train_attn=True, train_unembed=True)
    prompts = [marker_prompt(TURN1_TEMPLATES[i], 'source' if i % 2 == 0 else 'swapped') for i in range(32)]
    async with SamplingSession(sampling_config(None, 1., 1024), service_client=service) as session:
        async def one(i, prompt):
            request = SamplingRequest(f'diag3:{k}:{i}', prompt)
            response = asdict(await session.sample_one(request, prepared=session.prepare(request), capture_errors=True))
            append(OUT / 'events.jsonl', {'at': now(), 'operation': f'seed1:trial{k}:sample:{i}',
                   'usd': sampling_cost(response['prompt_token_count'] or 0, response['output_token_count'] or 0)})
            return response
        responses = await asyncio.gather(*(one(i, p) for i, p in enumerate(prompts)))
    usable = [r for r in responses if r['output_tokens'] and r['output_logprobs'] and len(r['output_logprobs']) == len(r['output_tokens'])]
    datums = []
    for r in usable:
        full, start = r['prompt_tokens'] + r['output_tokens'], len(r['prompt_tokens'])
        datums.append(tinker.Datum(model_input=tinker.ModelInput.from_ints(full[:-1]),
                      loss_fn_inputs={'target_tokens': full[1:], 'weights': [0.] * (start - 1) + [1.] * (len(full) - start)}))
    result = await learner.forward(datums, loss_fn='cross_entropy')
    append(OUT / 'events.jsonl', {'at': now(), 'operation': f'seed1:trial{k}:forward',
           'usd': training_cost(sum(d.model_input.length for d in datums))})
    gaps = []
    for r, output in zip(usable, result.loss_fn_outputs, strict=True):
        values = output['logprobs'].to_torch().detach().to(torch.float64)
        start = len(r['prompt_tokens'])
        gaps.append(values[start - 1:start - 1 + len(r['output_tokens'])] - torch.tensor(r['output_logprobs'], dtype=torch.float64))
    flat = torch.cat(gaps).abs()
    per = [g.abs().max().item() for g in gaps]
    row = {'at': now(), 'trial': k, 'lora_seed': SEED1, 'sampler': 'base model (no checkpoint)', 'responses': len(usable),
           'generated_tokens': flat.numel(), 'max': flat.max().item(), 'mean': flat.mean().item(),
           'responses_exact': sum(v == 0 for v in per), 'responses_over_0.01': sum(v > .01 for v in per)}
    append(OUT / 'seed1_check.jsonl', row)
    print(json.dumps(row), flush=True)


async def main(trials):
    load_dotenv(REPO / '.env')
    if spent() + 1.5 > CAP:
        raise RuntimeError('Diagnostic cap reached')
    service = tinker.ServiceClient()
    for k in range(trials):
        await trial(service, k)
    save(OUT / 'spend.json', {'at': now(), 'usd': spent(), 'cap_usd': CAP})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--trials', type=int, default=4)
    asyncio.run(main(parser.parse_args().trials))
