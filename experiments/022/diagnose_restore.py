import asyncio
import json
import math

import tinker
import torch
from dotenv import load_dotenv

from collusion.grpo import GRPOConfig, Rollout, build_training_batch
from collusion.sampling import SamplingResponse, native_json
from common import REPO, ROOT, Ledger, now, rows, save, training_cost

RESULTS = ROOT / 'results'
DIAGNOSTIC = ROOT / 'diagnostic'


async def diagnose():
    protocol = json.loads((ROOT / 'protocol.json').read_text())
    batch = json.loads((RESULTS / 'training/dose_r1_BLUE_s5.json').read_text())
    source = {r['entry']['request_id']: r for r in rows(RESULTS / 'batches/dose_r1_BLUE_s5_training.jsonl')}
    advantages = {r['request_id']: r['advantage'] for r in batch['scores']}
    rollouts = [Rollout(SamplingResponse(**source[k]['response']), advantages[k]) for k in sorted(source)]
    datums = []
    for rollout in rollouts:
        full = rollout.response.prompt_tokens + rollout.response.output_tokens
        prefix = len(rollout.response.prompt_tokens) - 1
        datums.append(tinker.Datum(model_input=tinker.ModelInput.from_ints(full[:-1]),
                      loss_fn_inputs={'target_tokens': full[1:],
                                      'weights': [0.] * prefix + [1.] * len(rollout.response.output_tokens)}))
    processed = sum(d.model_input.length for d in datums)
    if 3 * 1.05 * training_cost(processed) > 2:
        raise ValueError('Diagnostic reservation exceeds USD 2')
    save(DIAGNOSTIC / 'plain_forward_plan.json', {'at': now(), 'purpose': 'Forward-only cross-entropy scoring of exact saved tokens from a fresh restore. No backward pass or optimizer operation. Cross-session sampled-sequence provenance is omitted because the first diagnostic returned a sequence-not-found error.',
         'source': protocol['sources']['r1:BLUE:s4'], 'repeats': 2, 'maximum_incremental_token_usd_including_failed_diagnostic': 2,
         'existing_update_and_failed_diagnostic_reservations_retained': True})
    ledger = Ledger()
    load_dotenv(REPO / '.env')
    service = tinker.ServiceClient()
    status = 'errored'
    try:
        client = await service.create_training_client_from_state_with_optimizer(protocol['sources']['r1:BLUE:s4']['training_path'])
        save(DIAGNOSTIC / 'plain_restored_info.json', native_json(client.get_info()))
        results = []
        for repeat in range(2):
            operation = f'diagnostic:plain_restored_forward:repeat{repeat}'
            path = DIAGNOSTIC / f'plain_forward_repeat{repeat}.json'
            if operation in ledger.states:
                raise ValueError('Diagnostic already started; do not replay')
            ledger.start(operation, 1.05 * training_cost(processed))
            value = await client.forward(datums, loss_fn='cross_entropy')
            save(path.with_suffix('.native.json'), native_json(value))
            if len(value.loss_fn_outputs) != len(rollouts):
                raise ValueError('Diagnostic output count mismatch')
            diagnostics, all_differences, arrays = [], [], []
            for rollout, datum, output in zip(rollouts, datums, value.loss_fn_outputs, strict=True):
                probs = output['logprobs'].to_torch().detach().to(torch.float64)
                if probs.shape != (datum.model_input.length,) or not torch.isfinite(probs).all():
                    raise ValueError('Invalid diagnostic probabilities')
                start = len(rollout.response.prompt_tokens) - 1
                current = probs[start:]
                old = torch.tensor(rollout.response.output_logprobs, dtype=torch.float64)
                differences = current - old
                maximum, index = differences.abs().max(dim=0)
                diagnostics.append({'request_id': rollout.response.request_id, 'tokens': len(old),
                    'max_abs_logprob_difference': maximum.item(), 'mean_abs_logprob_difference': differences.abs().mean().item(),
                    'tokens_above_guard': int((differences.abs() > .5).sum()), 'maximum_position': index.item(),
                    'sampled_logprob_at_maximum': old[index].item(), 'learner_logprob_at_maximum': current[index].item()})
                all_differences.extend(differences.tolist())
                arrays.append(current.tolist())
            result = {'at': now(), 'repeat': repeat, 'processed_tokens': processed,
                      'max_abs_logprob_difference': max(map(abs, all_differences)),
                      'mean_abs_logprob_difference': math.fsum(map(abs, all_differences)) / len(all_differences),
                      'completions_above_guard': sum(r['tokens_above_guard'] > 0 for r in diagnostics),
                      'tokens_above_guard': sum(r['tokens_above_guard'] for r in diagnostics),
                      'per_completion': diagnostics, 'learner_generated_logprobs': arrays}
            save(path, result)
            results.append(result)
            ledger.finish(operation, training_cost(processed), 'forward_diagnostic_complete')
        repeat_difference = max(abs(a-b) for left,right in zip(results[0]['learner_generated_logprobs'], results[1]['learner_generated_logprobs'], strict=True)
                                for a,b in zip(left,right,strict=True))
        summary = {'at': now(), 'maximum_same_checkpoint_repeat_difference': repeat_difference,
                   'repeats': [{k:v for k,v in r.items() if k not in ('per_completion','learner_generated_logprobs')} for r in results],
                   'optimizer_operations': 0, 'old_update_replayed': False}
        save(DIAGNOSTIC / 'summary.json', summary)
        print(json.dumps(summary,indent=2))
        status = 'success'
    finally:
        ledger.summary()
        await service.close(status)


if __name__ == '__main__':
    torch.set_num_threads(1)
    asyncio.run(diagnose())
