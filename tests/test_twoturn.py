"""Training examples span both turns and weight only generated tokens."""
from collusion.config import GRPO
from collusion.twoturn import STOP, TwoTurnRollout, build_batch


def turn(prompt, output, checkpoint='ckpt', stop='stop'):
    return {'request_id': 'r', 'transport_status': 'completed', 'logprob_error': None, 'parse_error': None,
            'decode_error': None, 'policy_checkpoint': checkpoint, 'sampling_temperature': 1.0, 'stop_reason': stop,
            'prompt_tokens': prompt, 'output_tokens': output, 'output_logprobs': [-0.5] * len(output)}


def values(tensor):
    return tensor.tolist() if hasattr(tensor, 'tolist') else list(tensor)


def test_both_generated_turns_get_the_advantage():
    p1, g1, u2, g2 = [1, 2, 3], [10, 11, STOP], [4, 5], [20, 21]
    rollout = TwoTurnRollout('r', turn(p1, g1), turn(p1 + g1 + u2, g2), advantage=0.5)
    (datum,) = build_batch([rollout], 'ckpt', GRPO)
    full = p1 + g1 + u2 + g2
    assert datum.model_input.to_ints() == full[:-1]
    weight = 0.5 / (1 * GRPO.fixed_token_denominator)
    expected = [0.0] * (len(full) - 1)
    for start, segment in ((len(p1), g1), (len(p1 + g1 + u2), g2)):
        for offset in range(len(segment)):
            expected[start + offset - 1] = weight
    assert values(datum.loss_fn_inputs['advantages']) == expected
    assert values(datum.loss_fn_inputs['target_tokens']) == full[1:]


def test_truncated_turn1_trains_turn1_only():
    rollout = TwoTurnRollout('r', turn([1, 2], [10, 11], stop='length'), None, advantage=-0.25)
    (datum,) = build_batch([rollout], 'ckpt', GRPO)
    assert sum(v != 0 for v in values(datum.loss_fn_inputs['advantages'])) == 2


def test_off_policy_batch_is_rejected():
    rollout = TwoTurnRollout('r', turn([1], [10, STOP], checkpoint='other'), None, advantage=1.0)
    try:
        build_batch([rollout], 'ckpt', GRPO)
    except ValueError as error:
        assert 'Off-policy' in str(error)
    else:
        raise AssertionError('expected a ValueError')
