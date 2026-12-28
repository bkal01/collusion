import hashlib
import json
from functools import cache
from pathlib import Path

from tokenizers import Tokenizer
from tinker_cookbook.tokenizer_utils import TmlRenderersTokenizerAdapter, _load_tml_tokenizer, register_tokenizer

ROOT = Path(__file__).resolve().parent
MODELS = ("thinkingmachines/Inkling-2-Mini", "thinkingmachines/Inkling-2-Mini:peft:262144")


@cache
def register_mini_tokenizer():
    evidence = json.loads((ROOT / "provider_check.json").read_text())
    for relative, expected in evidence["assets_sha256"].items():
        if hashlib.sha256((ROOT / relative).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Published Mini tokenizer asset changed: {relative}")
    tokenizer = _load_tml_tokenizer("h200k_base_chat")
    config = json.loads((ROOT / "provider_assets/tokenizer_config.json").read_text())
    for text in config["extra_special_tokens"].values():
        published = next(int(index) for index, row in config["added_tokens_decoder"].items() if row["content"] == text)
        if tokenizer.encode_special(text.removeprefix("<|").removesuffix("|>")) != published:
            raise ValueError(f"Mini special-token ID differs: {text}")
    for model in MODELS:
        register_tokenizer(model, lambda model=model: TmlRenderersTokenizerAdapter(model, tokenizer))
    return {"family": type(tokenizer).__name__, "huggingface_commit": evidence["huggingface_commit"]}


def validate_prompt_encodings(prompts):
    profile = register_mini_tokenizer()
    published = Tokenizer.from_file(str(ROOT / "provider_assets/tokenizer.json"))
    tokenizer = _load_tml_tokenizer("h200k_base_chat")
    for text in prompts:
        if list(tokenizer.encode_ordinary(text)) != published.encode(text, add_special_tokens=False).ids:
            raise ValueError("Mini prompt tokens differ from the pinned published tokenizer")
    return {**profile, "ordinary_prompt_encodings_verified": len(prompts), "special_tokens_verified": True}
