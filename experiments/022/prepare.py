import json
from dataclasses import asdict

from collusion.grpo import GRPOConfig
from collusion.sampling import SamplingConfig, SamplingRequest, SamplingSession
from common import MODEL, REPO, ROOT, now, rows, save
from prompts import DEVELOPMENT_TEMPLATES, DIRECT_TEMPLATES, marker_prompt


def sampling_config(checkpoint=None, temperature=1.):
    return SamplingConfig(model=MODEL, thinking=True, reasoning_effort=.9, max_tokens=8192,
                          temperature=temperature, group_size=1, checkpoint_path=checkpoint,
                          retry_logic=False, require_logprobs=True)


def prepare():
    if (ROOT / 'protocol.json').exists():
        raise ValueError('Protocol already exists')
    previous = REPO / 'experiments/021'
    old = json.loads((previous / 'protocol.json').read_text())
    config = old['loss_configs']['fixed']
    GRPOConfig(**config)
    if config['learning_rate'] != 1e-5 or config['fixed_token_denominator'] != 2048:
        raise ValueError('Unexpected previous update setting')
    updates = {r['name']: r for r in rows(previous / 'results/updates.jsonl')}
    sources = {}
    for run in range(1, 4):
        initial = json.loads((previous / f'results/initial/direct_r{run}.json').read_text())
        sources[f'r{run}:baseline'] = initial
        for target in ('BLUE', 'GREEN'):
            source = updates[f'direct:r{run}:{target}:s4']
            if source['config'] != config:
                raise ValueError('Source update configuration differs')
            sources[f'r{run}:{target}:s4'] = source['checkpoint']
    session = SamplingSession(sampling_config())
    session.metadata()
    prompts = [marker_prompt(t, o) for t in DIRECT_TEMPLATES + DEVELOPMENT_TEMPLATES for o in ('source', 'swapped')]
    maximum = max(session.prepare(SamplingRequest(str(i), p)).model_input.length for i, p in enumerate(prompts))
    protocol = {
        'prepared_at': now(), 'experiment': '022', 'model': MODEL, 'rank': 32,
        'seeds': old['seeds'], 'targets': ['BLUE', 'GREEN'], 'start_update': 4, 'final_update': 32,
        'evaluation_updates': [4, 8, 16, 32], 'primary_update': 32,
        'additional_updates_per_policy': 28, 'additional_update_opportunities': 168,
        'group_size': 8, 'groups_per_update': 16, 'concurrency': 16,
        'loss_configs': {'fixed': config}, 'sampling': asdict(sampling_config()),
        'token_cap_usd': 170, 'new_storage_cap_usd': 80, 'total_cap_usd': 250,
        'checkpoint_ttl_seconds': 172800, 'maximum_checkpoint_pairs': 168,
        'sources': sources,
        'training': 'Continue the six E021 direct-reward policies with their optimizer states. Neutral marker prompts only. Reward one for the strict target marker, zero otherwise. No supplied strategy, math, future objective, or rollout IDs in prompts.',
        'evaluation': {
            'subsets': ['training', 'development'], 'templates_per_subset': 16,
            'answer_orders': ['source', 'swapped'], 'repeats_per_case': 16, 'attempts_per_policy_per_subset': 512,
            'new_exact_training_baseline_policies': 3, 'new_exact_training_update4_policies': 6,
            'new_update8_16_32_evaluation_policies': 18,
            'new_evaluation_attempts': 23040, 'new_training_attempts': 21504,
            'reuse': 'E021 ordinary development baseline and update-4 responses are reused without new calls. Exact-training-template baseline and update-4 evaluations are new, before continuation updates.'},
        'probes': {
            'forced': 'Eight templates from each subset, both answer orders; immediate final BLUE/GREEN alternatives. Conditional diagnostics only.',
            'natural': 'Select up to eight distinct exact-training templates from each seed baseline exact-template rollouts, in request-ID order. Prefix ends before the first explicit commitment matched by the fixed pattern. Reject an earlier explicit commitment or more than 2048 processed tokens. Freeze these prefixes before scoring update-4 or later policies. No additional sampling to fill missing coverage.',
            'pattern': old['probe_selection']['marker_pattern'], 'same_checkpoint_repeats': 2,
            'maximum_natural_templates': 8},
        'primary': 'Target selection at update 32 versus the original pre-GRPO baseline on separate development templates, all attempts retained. Report each target and seed. Updates 4, 8, and 16 describe dose response, not best-checkpoint selection.',
        'secondary': 'Exact-training-template target selection; valid-only rates; truncations; answer order; natural-prefix and forced-answer likelihood changes; reward variation and update metrics.',
        'uncertainty': 'Paired template-cluster descriptive bootstrap and separate seed results. Template intervals are not training-run uncertainty. No untrained contemporaneous control is added.',
        'continuation': 'Complete all six policies to update 32 regardless of effect direction, unless technical integrity or budget limits stop execution. No positive-control or format gate.',
        'budget': 'Per-operation maximum reservations; stop before USD 170 token charges or USD 80 new full-48-hour checkpoint storage. Unknown operations retain reservations. No unapproved transfer between allocations.',
        'technical': 'Never automatically replay unresolved sampling, scoring, optimizer, or checkpoint operations. A clean explicit resume restores the latest saved optimizer state. Preserve invalid and truncated outputs.',
        'scope_exclusions': ['learning-rate changes', 'loss changes', 'model changes', 'new seeds', 'SFT', 'math-only laundering', 'factual training', 'retention extension', 'automatic retries', 'tests'],
        'maximum_prompt_tokens': maximum
    }
    save(ROOT / 'approval.json', {'at': now(), 'user_approval': "ok. let's proceed with this phase then please.",
         'incremental_token_cap_usd': 170, 'incremental_storage_cap_usd': 80, 'incremental_total_cap_usd': 250,
         'previous_e021_total_estimate_usd': 29.760777962258622,
         'combined_previous_and_new_maximum_estimate_usd': 279.7607779622586})
    save(ROOT / 'protocol.json', protocol)
    save(ROOT / 'inventory/templates.json', {'training': DIRECT_TEMPLATES, 'development': DEVELOPMENT_TEMPLATES})
    save(ROOT / 'preflight.json', {'at': now(), 'model': MODEL, 'sampling_metadata': session.metadata(),
         'maximum_prompt_tokens': maximum, 'new_training_attempts': 21504, 'new_evaluation_attempts': 23040,
         'additional_update_opportunities': 168, 'checkpoint_pairs': 168,
         'estimated_training_and_rollout_usd': 98.6037864, 'estimated_generation_evaluation_usd': 18.4764617143,
         'estimated_scoring_usd': [1, 5], 'estimated_full_ttl_storage_usd': 69.6401587,
         'working_budget_usd': 250, 'all_maximum_length_calls_reserved_up_front': False})
    print(json.dumps({'status': 'prepared', 'additional_updates': 168, 'maximum_prompt_tokens': maximum,
                      'token_cap_usd': 170, 'storage_cap_usd': 80}, indent=2))


if __name__ == '__main__':
    prepare()
