import asyncio
import litellm

from dataclasses import dataclass


@dataclass
class InferenceConfig:
    model: str
    max_tokens: int
    temperature: float | None = None

@dataclass
class InferenceRequest:
    request_id: str
    messages: list[dict[str, str]]

@dataclass
class InferenceResponse:
    request_id: str
    stop_reason: str | None
    text_response: str | None = None


async def complete(
    request: InferenceRequest,
    config: InferenceConfig,
) -> InferenceResponse:
    result = await litellm.acompletion(
        model=config.model,
        messages=request.messages,
        max_tokens=config.max_tokens,
        temperature=config.temperature,
    )
    choice = result.choices[0]
    return InferenceResponse(
        request_id=request.request_id,
        stop_reason=choice.finish_reason,
        text_response=choice.message.content,
    )


async def batch_complete(
    requests: list[InferenceRequest],
    config: InferenceConfig,
    concurrency: int = 16,
) -> list[InferenceResponse]:
    if concurrency < 1:
        raise ValueError("concurrency must be at least 1")
    semaphore = asyncio.Semaphore(concurrency)

    async def run(request: InferenceRequest) -> InferenceResponse:
        async with semaphore:
            return await complete(request, config)

    return await asyncio.gather(*[
        run(request)
        for request in requests
    ])
