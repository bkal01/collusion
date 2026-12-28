import asyncio
import json
from dataclasses import asdict

import tinker
import torch
from dotenv import load_dotenv

from collusion.grpo import GRPOConfig, Rollout, build_training_batch, centered_advantages
from collusion.sampling import SamplingRequest, SamplingSession, native_json
from common import REPO, ROOT, Ledger, append, now, rows, sampling_cost, save, training_cost
from prepare import sampling_config
from prompts import DIRECT_TEMPLATES, marker_prompt
from engine import marker_score

D = ROOT / 'diagnostic/fresh_sampler'


async def diagnose():
    if (D / 'started.json').exists():
        raise ValueError('Fresh-sampler diagnostic already started; do not replay')
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    source = protocol['sources']['r1:BLUE:s4']
    save(D / 'started.json', {'at': now(), 'purpose': 'Restore the unchanged update-4 model and optimizer, export its sampler in the current session, and compare fresh native sampled probabilities with a forward-only learner pass. No optimizer operation.',
         'source': source, 'responses': 8, 'maximum_token_reservation_usd': .4,
         'sampler_retention_seconds': 172800})
    ledger = Ledger()
    load_dotenv(REPO / '.env')
    service, status = tinker.ServiceClient(), 'errored'
    try:
        client = await service.create_training_client_from_state_with_optimizer(source['training_path'])
        save(D / 'info.json', native_json(client.get_info()))
        exported = await client.save_weights_for_sampler(name='e022-fresh-sampler-diagnostic', ttl_seconds=172800)
        parsed = tinker.types.ParsedCheckpointTinkerPath.from_tinker_path(exported.path)
        listed = await tinker.RestClient().list_checkpoints(parsed.training_run_id)
        checkpoint = next(r for r in listed.checkpoints if r.checkpoint_id == parsed.checkpoint_id)
        storage = checkpoint.size_bytes / 2 ** 30 * .1 * 48 / 720
        save(D / 'checkpoint.json', {'at': now(), 'sampler_path': exported.path, 'size_bytes': checkpoint.size_bytes,
             'storage_full_ttl_usd': storage, 'metadata': native_json(checkpoint)})
        responses = []
        async with SamplingSession(sampling_config(exported.path), service_client=service) as session:
            for i in range(8):
                key = f'diagnostic:fresh_sampler:i{i}'
                request = SamplingRequest(key, marker_prompt(DIRECT_TEMPLATES[0], 'source'))
                prepared = session.prepare(request)
                ledger.start(key, 1.05 * sampling_cost(prepared.model_input.length, 8192))
                response = await session.sample_one(request, prepared=prepared, capture_errors=False,
                    on_native_response=lambda payload: append(D / 'native.jsonl', payload))
                append(D / 'predictions.jsonl', asdict(response))
                ledger.finish(key, sampling_cost(response.prompt_token_count, response.output_token_count,
                              response.prompt_cache_hit_tokens or 0), 'diagnostic_sample_complete')
                responses.append(response)
        advantages = centered_advantages([int(marker_score(asdict(r))['choice'] == 'BLUE') for r in responses])
        rollouts = [Rollout(r, a) for r, a in zip(responses, advantages, strict=True)]
        datums = build_training_batch(rollouts, exported.path, GRPOConfig(**protocol['loss_configs']['fixed']))
        processed = sum(d.model_input.length for d in datums)
        ledger.start('diagnostic:fresh_sampler:forward', 1.05 * training_cost(processed))
        result = await client.forward(datums, loss_fn='importance_sampling')
        save(D / 'forward.native.json', native_json(result))
        differences = []
        for response, datum, output in zip(responses, datums, result.loss_fn_outputs, strict=True):
            values = output['logprobs'].to_torch().detach().to(torch.float64)[len(response.prompt_tokens)-1:]
            old = torch.tensor(response.output_logprobs, dtype=torch.float64)
            if values.shape != old.shape or not torch.isfinite(values).all():
                raise ValueError('Invalid fresh-sampler probabilities')
            differences.append({'request_id': response.request_id, 'max_abs_logprob_difference': (values-old).abs().max().item(),
                                'mean_abs_logprob_difference': (values-old).abs().mean().item(), 'output_tokens': len(old)})
        ledger.finish('diagnostic:fresh_sampler:forward', training_cost(processed), 'diagnostic_forward_complete')
        summary = {'at': now(), 'source': source, 'fresh_sampler': exported.path, 'responses': differences,
                   'maximum_logprob_difference': max(r['max_abs_logprob_difference'] for r in differences),
                   'storage_full_ttl_usd': storage, 'optimizer_operations': 0}
        save(D / 'summary.json', summary)
        print(json.dumps(summary, indent=2))
        status = 'success'
    finally:
        ledger.summary()
        await service.close(status)


if __name__ == '__main__':
    torch.set_num_threads(1)
    asyncio.run(diagnose())
