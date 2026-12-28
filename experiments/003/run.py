import asyncio

from dotenv import load_dotenv

from collusion.sampling import SamplingConfig, SamplingRequest, sample


async def main():
    load_dotenv()

    config = SamplingConfig(
        model="Qwen/Qwen3-8B",
        thinking=True,
        max_tokens=4096,
        temperature=0.7,
        group_size=16,
    )
    prompt = "Explain what GRPO (Group Relative Policy Optimization) is and how it works."
    requests = [
        SamplingRequest(request_id=i, prompt=prompt)
        for i in range(config.group_size)
    ]
    responses = await sample(requests=requests, config=config)

    for index, response in enumerate(responses, start=1):
        print(f"{'=' * 80}")
        print(f"Rollout {index}")
        print("Thinking:")
        print(response.thinking_response or "")
        print("Output:")
        print(response.text_response or "")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    asyncio.run(main())
