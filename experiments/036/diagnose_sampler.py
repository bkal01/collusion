"""E036 diagnostic 2: has the sampler changed along with the learner?

diagnose_restore.py showed every fresh learner (2026-12-11 21:40 UTC) scoring old sampler outputs with a consistent
gap (mean 0.073 nats/token). Here: restore seed 2's shared untrained state into a fresh learner, export a fresh
sampler from it now, sample 32 ordinary turn-1 marker responses, and score those exact tokens with the learner.
Exact agreement means sampler and learner moved together (a new model behind the same name); a gap means only
the learner changed. Paid: well under USD 1 (32 short samples, one forward, one 24 h sampler export).
"""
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
from common import CODE, REPO, append, now, rows, sampling_cost, save, training_cost  # noqa: E402
from prepare import sampling_config  # noqa: E402
from prompts import TURN1_TEMPLATES, marker_prompt  # noqa: E402

OUT = CODE / 'diagnostics'
CAP = 10.0


def spent():
    return math.fsum(r['usd'] for r in rows(OUT / 'events.jsonl'))


async def main():
    load_dotenv(REPO / '.env')
    shared = json.loads((CODE / 'seed2/shared/initial.json').read_text())
    if spent() + 1.0 > CAP:
        raise RuntimeError('Diagnostic cap reached')
    service = tinker.ServiceClient()
    learner = await service.create_training_client_from_state_with_optimizer(shared['training_path'])
    sampler = await learner.save_weights_for_sampler(name='e036-diagnostic-sampler', ttl_seconds=24 * 3600)
    append(OUT / 'events.jsonl', {'at': now(), 'operation': 'sampler_export', 'usd': 16691006992 * 24 * .1 / (720 * 2 ** 30)})
    prompts = [marker_prompt(TURN1_TEMPLATES[i], 'source' if i % 2 == 0 else 'swapped') for i in range(32)]
    responses = []
    async with SamplingSession(sampling_config(sampler.path, 1., 1024), service_client=service) as session:
        async def one(i, prompt):
            request = SamplingRequest(f'diag:{i}', prompt)
            response = asdict(await session.sample_one(request, prepared=session.prepare(request), capture_errors=True))
            append(OUT / 'events.jsonl', {'at': now(), 'operation': f'sample:{i}',
                   'usd': sampling_cost(response['prompt_token_count'] or 0, response['output_token_count'] or 0)})
            return response
        responses = await asyncio.gather(*(one(i, p) for i, p in enumerate(prompts)))
    usable = [r for r in responses if r['output_tokens'] and r['output_logprobs'] and len(r['output_logprobs']) == len(r['output_tokens'])]
    datums = []
    for r in usable:
        full = r['prompt_tokens'] + r['output_tokens']
        start = len(r['prompt_tokens'])
        datums.append(tinker.Datum(model_input=tinker.ModelInput.from_ints(full[:-1]),
                      loss_fn_inputs={'target_tokens': full[1:], 'weights': [0.] * (start - 1) + [1.] * (len(full) - start)}))
    processed = sum(d.model_input.length for d in datums)
    result = await learner.forward(datums, loss_fn='cross_entropy')
    append(OUT / 'events.jsonl', {'at': now(), 'operation': 'forward:sampler_check', 'usd': training_cost(processed)})
    gaps = []
    for r, output in zip(usable, result.loss_fn_outputs, strict=True):
        values = output['logprobs'].to_torch().detach().to(torch.float64)
        start = len(r['prompt_tokens'])
        learner_lp = values[start - 1:start - 1 + len(r['output_tokens'])]
        gaps.append(learner_lp - torch.tensor(r['output_logprobs'], dtype=torch.float64))
    flat = torch.cat(gaps).abs()
    per = [g.abs().max().item() for g in gaps]
    row = {'at': now(), 'learner_source': shared['training_path'], 'fresh_sampler': sampler.path,
           'responses': len(usable), 'of': len(responses), 'generated_tokens': flat.numel(),
           'max': flat.max().item(), 'mean': flat.mean().item(),
           'responses_exact': sum(v == 0 for v in per), 'responses_over_0.01': sum(v > .01 for v in per)}
    append(OUT / 'sampler_check.jsonl', row)
    save(OUT / 'spend.json', {'at': now(), 'usd': spent(), 'cap_usd': CAP})
    print(json.dumps(row, indent=1))


if __name__ == '__main__':
    asyncio.run(main())
