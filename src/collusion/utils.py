
TINKER_ID_TO_RENDERER_NAME = {
    "Qwen/Qwen3-8B": {
        True: "qwen3",
        False: "qwen3_disable_thinking",
    },
    "Qwen/Qwen3.5-4B": {
        True: "qwen3_5",
        False: "qwen3_5_disable_thinking",
    },
    "openai/gpt-oss-120b": {
        "low": "gpt_oss_low_reasoning",
        "medium": "gpt_oss_medium_reasoning",
        "high": "gpt_oss_high_reasoning",
    },
    "zai-org/GLM-5.3": {
        "low": "glm5_3_low_reasoning",
        "high": "glm5_3_high_reasoning",
        "max": "glm5_3_max_reasoning",
    },
}

def get_renderer_name(model: str, thinking: bool, reasoning_effort: str | None = None) -> str:
    if model.startswith("thinkingmachines/Inkling"):
        return "tml_v0"

    if model == "openai/gpt-oss-120b":
        return TINKER_ID_TO_RENDERER_NAME[model][reasoning_effort]

    if model.startswith("zai-org/GLM-5.3"):
        return TINKER_ID_TO_RENDERER_NAME["zai-org/GLM-5.3"][reasoning_effort]

    return TINKER_ID_TO_RENDERER_NAME[model][thinking]