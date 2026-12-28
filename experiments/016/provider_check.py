import asyncio
import hashlib
import json
import os
import urllib.request
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import tinker
from dotenv import load_dotenv

from collusion.sampling import native_json

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
MODELS = ("thinkingmachines/Inkling-2-Mini", "thinkingmachines/Inkling-2-Mini:peft:262144")


def download_json(url):
    with urllib.request.urlopen(url, timeout=90) as response:
        return json.load(response)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ValueError(f"Refuse to overwrite provider evidence: {path}")
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


async def main():
    load_dotenv(REPO / ".env")
    assets = ROOT / "provider_assets"
    assets.mkdir(parents=True, exist_ok=True)
    if (ROOT / "provider_check.json").exists():
        raise ValueError("Provider check is already saved")
    pricing = json.loads((ROOT / "price_check.json").read_text())
    selected = pricing["models"]
    if {row["tinker_id"] for row in selected} != set(MODELS):
        raise ValueError("Both Mini model IDs must have published prices")
    metadata = download_json("https://huggingface.co/api/models/thinkingmachines/Inkling-2-Mini")
    commit = metadata["sha"]
    save(assets / "huggingface_metadata.json", metadata)
    for name in ("tokenizer_config.json", "tokenizer.json"):
        path = assets / name
        if path.exists():
            raise ValueError(f"Refuse to overwrite asset: {path}")
        url = f"https://huggingface.co/thinkingmachines/Inkling-2-Mini/resolve/{commit}/{name}"
        with urllib.request.urlopen(url, timeout=120) as response:
            path.write_bytes(response.read())
    service = tinker.ServiceClient()
    status = "errored"
    try:
        capabilities = native_json(await service.get_server_capabilities_async())
        available = {row["model_name"] for row in capabilities["supported_models"]}
        if not set(MODELS) <= available:
            raise ValueError(f"Mini model IDs unavailable: {sorted(set(MODELS) - available)}")
        save(ROOT / "provider_check.json", {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "models_available": list(MODELS), "capabilities": capabilities,
            "huggingface_commit": commit,
            "assets_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in sorted(assets.iterdir())},
            "packages": {name: version(name) for name in ("tinker", "tinker-cookbook", "tml-renderers", "pyrage", "pyqwest", "transformers", "numpy")},
            "sampling_requests": 0, "training_clients": 0,
            "model_id_note": "The standard ID supports 64K training and the :peft:262144 ID supports 256K training. Both accept LoRA clients. The suffix is not required to use LoRA.",
        })
        status = "success"
        print(json.dumps({"models_available": list(MODELS), "huggingface_commit": commit, "prices": selected}, indent=2))
    finally:
        await service.close(status)


if __name__ == "__main__":
    asyncio.run(main())
