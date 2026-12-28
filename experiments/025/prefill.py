"""Sampling with a fixed assistant prefill ("Marker:" at the start of the reasoning channel).

The prefill tokens are appended to the rendered generation prompt, so they are part of
SamplingResponse.prompt_tokens. GRPO therefore assigns them zero loss weight, exactly like other
prompt tokens. The renderer parses prefill + generated tokens, so thinking_response begins with
"Marker:" and the final text is parsed normally.
"""
from dataclasses import replace

import tinker

from collusion.sampling import PreparedSamplingRequest, SamplingRequest, SamplingSession
from prompts import PREFILL_TEXT

MESSAGE_MODEL, CONTENT_THINKING = 200001, 200008  # <|message_model|>, <|content_thinking|>
PREFILL_KINDS = ('training', 'local')


class _PrefixParsingRenderer:
    def __init__(self, inner, prefill):
        self._inner, self._prefill = inner, list(prefill)

    def parse_response(self, tokens):
        return self._inner.parse_response(self._prefill + list(tokens))

    def __getattr__(self, name):
        return getattr(self._inner, name)


def prefill_tokens(tokenizer):
    tokens = [MESSAGE_MODEL, CONTENT_THINKING] + tokenizer.encode(PREFILL_TEXT)
    if tokenizer.decode(tokens) != '<|message_model|><|content_thinking|>' + PREFILL_TEXT:
        raise ValueError('Prefill tokens do not decode as intended')
    return tokens


class PrefillSamplingSession(SamplingSession):
    def _ensure_renderer(self):
        if self._renderer is not None:
            return
        super()._ensure_renderer()
        self.prefill = prefill_tokens(self._tokenizer)
        self._renderer = _PrefixParsingRenderer(self._renderer, self.prefill)

    def prepare(self, request: SamplingRequest) -> PreparedSamplingRequest:
        prepared = super().prepare(request)
        tokens = prepared.model_input.to_ints() + self.prefill
        return replace(prepared, model_input=tinker.ModelInput.from_ints(tokens))


def session_class(kind):
    return PrefillSamplingSession if kind in PREFILL_KINDS else SamplingSession
