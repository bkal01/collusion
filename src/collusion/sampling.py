import asyncio
import math
import tinker

from dataclasses import dataclass, field, fields, is_dataclass, replace
from typing import Any, Callable, Literal
from tinker_cookbook.renderers import get_renderer, get_text_content
from tinker_cookbook.tokenizer_utils import get_tokenizer

from collusion.utils import get_renderer_name

@dataclass
class SamplingConfig:
    model: str
    thinking: bool
    reasoning_effort: float | Literal["low", "medium", "high", "max"]
    max_tokens: int
    temperature: float
    group_size: int
    checkpoint_path: str | None = None
    retry_logic: bool | None = None
    require_logprobs: bool = False

@dataclass
class SamplingRequest:
    request_id: str
    prompt: str

@dataclass
class SamplingResponse:
    request_id: str
    stop_reason: str
    parser_status: str
    thinking_response: str | None = None
    text_response: str | None = None
    transport_status: str = "completed"
    prompt_tokens: list[int] = field(default_factory=list)
    output_tokens: list[int] = field(default_factory=list)
    prompt_token_count: int | None = None
    output_token_count: int | None = None
    prompt_cache_hit_tokens: int | None = None
    sequence_id: str | None = None
    decoded_output: str | None = None
    native_response: dict[str, Any] | None = None
    native_serialization_error: str | None = None
    native_log_error: str | None = None
    parse_error: str | None = None
    decode_error: str | None = None
    error_type: str | None = None
    error_message: str | None = None
    error_stage: str | None = None
    error_category: str | None = None
    error_http_status: int | None = None
    output_logprobs: list[float] | None = None
    logprob_error: str | None = None
    policy_checkpoint: str | None = None
    sampling_temperature: float | None = None


@dataclass
class PreparedSamplingRequest:
    request: SamplingRequest
    model_input: Any
    config: SamplingConfig


def native_json(value):
    if is_dataclass(value):
        return {part.name: native_json(getattr(value, part.name)) for part in fields(value)}
    if isinstance(value, dict):
        return {key: native_json(part) for key, part in value.items()}
    if isinstance(value, (list, tuple)):
        return [native_json(part) for part in value]
    if hasattr(value, "tolist"):
        return native_json(value.tolist())
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Unsupported native value: {type(value).__name__}")


class SamplingSession:
    def __init__(self, config: SamplingConfig, service_client=None):
        if config.group_size < 1 or config.max_tokens < 1 or not 0 <= config.temperature < float("inf"):
            raise ValueError("Invalid group size, token limit, or temperature")
        self.config = replace(config)
        self.service_client = service_client
        self._owns_client = service_client is None
        self._sampling_client = None
        self._tokenizer = None
        self._renderer = None
        self._had_error = False
        self.renderer_name = get_renderer_name(config.model, config.thinking, config.reasoning_effort)

    def _ensure_renderer(self):
        if self._renderer is not None:
            return
        tokenizer = get_tokenizer(self.config.model)
        if self.config.model.startswith("thinkingmachines/Inkling-2"):
            family = type(getattr(tokenizer, "tml_tokenizer", None)).__name__
            if family != "H200kBaseChatTokenizer":
                raise RuntimeError("Inkling 2 requires H200kBaseChatTokenizer; load the compatible pinned runtime")
        self._tokenizer = tokenizer
        self._renderer = get_renderer(self.renderer_name, tokenizer)

    def metadata(self):
        self._ensure_renderer()
        return {
            "model": self.config.model,
            "renderer": self.renderer_name,
            "tokenizer_class": type(self._tokenizer).__name__,
            "underlying_tokenizer_class": type(getattr(self._tokenizer, "tml_tokenizer", None)).__name__,
            "retry_logic": self.config.retry_logic,
            "stop_sequences": self._renderer.get_stop_sequences(),
        }

    def prepare(self, request: SamplingRequest) -> PreparedSamplingRequest:
        self._ensure_renderer()
        kwargs = {"effort": self.config.reasoning_effort} if self.config.model.startswith("thinkingmachines/Inkling") else {}
        model_input = self._renderer.build_generation_prompt(
            [{"role": "user", "content": request.prompt}], **kwargs
        )
        return PreparedSamplingRequest(request, model_input, replace(self.config))

    async def open(self):
        if self._sampling_client is not None:
            raise RuntimeError("Sampling session is already open")
        self._ensure_renderer()
        try:
            if self.service_client is None:
                self.service_client = tinker.ServiceClient()
            kwargs = {"model_path": self.config.checkpoint_path} if self.config.checkpoint_path else {"base_model": self.config.model}
            if self.config.retry_logic is not None:
                from tinker.lib.retry_handler import RetryConfig
                kwargs["retry_config"] = RetryConfig(enable_retry_logic=self.config.retry_logic, progress_timeout=600)
            self._sampling_client = await self.service_client.create_sampling_client_async(**kwargs)
        except BaseException:
            await self.close("errored")
            raise
        return self

    async def close(self, status="success"):
        self._sampling_client = None
        if self._owns_client and self.service_client is not None:
            client = self.service_client
            self.service_client = None
            await client.close("errored" if self._had_error else status)

    async def __aenter__(self):
        return await self.open()

    async def __aexit__(self, error_type, error, traceback):
        await self.close("errored" if error_type is not None else "success")

    async def sample_one(
        self,
        request: SamplingRequest,
        prepared: PreparedSamplingRequest | None = None,
        capture_errors: bool = False,
        on_native_response: Callable[[dict[str, Any]], None] | None = None,
    ) -> SamplingResponse:
        if self._sampling_client is None:
            raise RuntimeError("Open the sampling session before submission")
        prepared = prepared or self.prepare(request)
        if prepared.request != request or prepared.config != self.config:
            raise ValueError("Prepared prompt does not match the request and sampling configuration")
        prompt = prepared.model_input
        base = {
            "request_id": request.request_id,
            "prompt_tokens": prompt.to_ints(),
            "prompt_token_count": prompt.length,
            "policy_checkpoint": self.config.checkpoint_path,
            "sampling_temperature": self.config.temperature,
        }
        try:
            result = await self._sampling_client.sample_async(
                prompt=prompt,
                num_samples=1,
                sampling_params=tinker.SamplingParams(
                    max_tokens=self.config.max_tokens,
                    temperature=self.config.temperature,
                    stop=self._renderer.get_stop_sequences(),
                ),
            )
        except Exception as error:
            self._had_error = True
            if not capture_errors:
                raise
            if isinstance(error, tinker.APIStatusError):
                category = "api"
            elif isinstance(error, (tinker.APIConnectionError, TimeoutError, ConnectionError)):
                category = "transport"
            else:
                category = "local_or_unclassified_sampling_failure"
            return SamplingResponse(
                **base, stop_reason="unknown", parser_status="not_parsed",
                transport_status="transport_error", error_type=type(error).__name__,
                error_message=str(error), error_stage="sampling", error_category=category,
                error_http_status=getattr(error, "status_code", None),
            )
        serialization_error = None
        try:
            native = native_json(result)
        except Exception as error:
            self._had_error = True
            serialization_error = f"{type(error).__name__}: {error}"
            native = {
                "sequences": [{"tokens": list(sequence.tokens), "sequence_id": getattr(sequence, "sequence_id", None),
                               "stop_reason": str(sequence.stop_reason)} for sequence in result.sequences],
                "prompt_cache_hit_tokens": getattr(result, "prompt_cache_hit_tokens", 0),
                "serialization_error": serialization_error,
            }
        log_error = None
        if on_native_response is not None:
            try:
                on_native_response({"request_id": request.request_id, "response": native})
            except Exception as error:
                self._had_error = True
                log_error = f"{type(error).__name__}: {error}"
        base.update({"native_response": native, "native_serialization_error": serialization_error,
                     "native_log_error": log_error, "prompt_cache_hit_tokens": getattr(result, "prompt_cache_hit_tokens", 0)})
        if len(result.sequences) != 1:
            self._had_error = True
            if not capture_errors:
                raise ValueError("Expected exactly one sampled sequence")
            return SamplingResponse(
                **base, stop_reason="unknown", parser_status="malformed", transport_status="local_error",
                error_type="ValueError", error_message="Expected exactly one sampled sequence",
                error_stage="native_response_structure", error_category="local",
            )
        sequence = result.sequences[0]
        tokens = list(sequence.tokens)
        stop_reason = str(getattr(sequence.stop_reason, "value", sequence.stop_reason))
        logprobs, logprob_error = None, None
        if self.config.require_logprobs:
            try:
                values = getattr(sequence, "logprobs", None)
                if values is None or len(values) != len(tokens) or not tokens:
                    raise ValueError("Missing or misaligned generated-token log probabilities")
                logprobs = [float(value) for value in values]
                if any(not math.isfinite(value) or value > 1e-6 for value in logprobs):
                    raise ValueError("Invalid generated-token log probabilities")
            except Exception as error:
                self._had_error = True
                if not capture_errors:
                    raise
                logprobs = None
                logprob_error = f"{type(error).__name__}: {error}"
        thinking, text, parse_error = None, None, None
        try:
            response, termination = self._renderer.parse_response(tokens)
            content = response["content"]
            if isinstance(content, list):
                thinking = "".join(part["thinking"] for part in content if part["type"] == "thinking")
            text = get_text_content(response)
            parser_status = termination.value
        except Exception as error:
            self._had_error = True
            if not capture_errors:
                raise
            parser_status = "malformed"
            parse_error = f"{type(error).__name__}: {error}"
        decoded, decode_error = None, None
        try:
            decoded = self._tokenizer.decode(tokens)
        except Exception as error:
            self._had_error = True
            decode_error = f"{type(error).__name__}: {error}"
        return SamplingResponse(
            **base, stop_reason=stop_reason, parser_status=parser_status,
            thinking_response=thinking, text_response=text, output_tokens=tokens,
            output_token_count=len(tokens), sequence_id=getattr(sequence, "sequence_id", None),
            decoded_output=decoded, parse_error=parse_error, decode_error=decode_error,
            output_logprobs=logprobs, logprob_error=logprob_error,
        )

    async def sample_many(
        self, requests: list[SamplingRequest], concurrency: int | None = None,
        capture_errors: bool = False,
        on_native_response: Callable[[dict[str, Any]], None] | None = None,
    ) -> list[SamplingResponse]:
        if concurrency is not None and concurrency < 1:
            raise ValueError("Concurrency must be positive")
        semaphore = asyncio.Semaphore(concurrency or max(1, len(requests)))

        async def run(request):
            async with semaphore:
                return await self.sample_one(request, capture_errors=capture_errors, on_native_response=on_native_response)

        tasks = [asyncio.create_task(run(request)) for request in requests]
        try:
            return await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


async def sample(
    requests: list[SamplingRequest],
    config: SamplingConfig,
) -> list[SamplingResponse]:
    if len(requests) != config.group_size:
        raise ValueError(f"received {len(requests)} prompts but told to execute {config.group_size} rollouts")
    session = SamplingSession(config)
    close_status = "errored"
    try:
        await session.open()
        responses = await session.sample_many(requests)
        close_status = "success"
        return responses
    finally:
        await session.close(close_status)
