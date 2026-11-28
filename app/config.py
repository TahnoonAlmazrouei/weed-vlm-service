"""Settings from environment variables (all optional)."""

import os
from dataclasses import dataclass
from pathlib import Path

from .model_io import MAX_NEW_TOKENS

DATA = Path(__file__).resolve().parent / "data"


def _flag(value, default: bool) -> bool:
    return default if value is None else value not in ("0", "false", "False", "no", "")


@dataclass(frozen=True)
class Settings:
    llm_url: str = "http://llm:8080"  # llama-server (OpenAI-compatible)
    llm_timeout_s: float = 300.0  # a 1024-token answer takes ~25 s on an 8 GB laptop GPU, minutes on a CPU
    llm_max_tokens: int = MAX_NEW_TOKENS
    llm_dry: bool = False  # llama.cpp DRY sampler (model_io.DRY); off: it changed 31 of 295 normal val answers
    model_version: str = "weed_vlm_v2-Q4_K_M + weed_vlm_v5_to_pilot_diff-lora"
    sam_enabled: bool = True
    sam_device: str = "cpu"  # cpu | cuda | auto
    sam_checkpoint: str = "/models/sam2.1_hiera_tiny.pt"
    sam_cleanup: bool = False  # app.masks clean-up; off: not better than SAM's own mask on val_select_300 (MODEL_CARD)
    impact_table: str = str(DATA / "impact_table_v2.csv")
    max_upload_mb: float = 20.0
    models_dir: str = ""  # if set (the Docker image sets /models), check the model files below at startup
    llm_model: str = "weed_vlm_v2-Q4_K_M.gguf"  # the merged v5 of 2.0.1 (same file and sha256)
    llm_mmproj: str = "weed_vlm_v2-mmproj-F16.gguf"
    # LoRA files in llama-server's --lora order.
    # 2.3.0: one difference LoRA (pilot - v5): /describe scale 0, /ask scale 1.
    # Empty: merged v5 only, no /ask (the 2.0.x set-up).
    llm_loras: tuple = ("weed_vlm_v5_to_pilot_diff-lora.gguf",)
    ask_cache_photos: int = 100

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ.get
        return cls(
            llm_url=env("LLM_URL", cls.llm_url).rstrip("/"),
            llm_timeout_s=float(env("LLM_TIMEOUT_S", cls.llm_timeout_s)),
            llm_max_tokens=int(env("LLM_MAX_TOKENS", cls.llm_max_tokens)),
            llm_dry=_flag(env("LLM_DRY"), cls.llm_dry),
            model_version=env("MODEL_VERSION", cls.model_version),
            sam_enabled=_flag(env("SAM_ENABLED"), cls.sam_enabled),
            sam_cleanup=_flag(env("SAM_CLEANUP"), cls.sam_cleanup),
            sam_device=env("SAM_DEVICE", cls.sam_device),
            sam_checkpoint=env("SAM_CHECKPOINT", cls.sam_checkpoint),
            impact_table=env("IMPACT_TABLE", cls.impact_table),
            max_upload_mb=float(env("MAX_UPLOAD_MB", cls.max_upload_mb)),
            models_dir=env("MODELS_DIR", cls.models_dir),
            llm_model=env("LLM_MODEL", cls.llm_model),
            llm_mmproj=env("LLM_MMPROJ", cls.llm_mmproj),
            llm_loras=tuple(f for f in env("LLM_LORAS", ",".join(cls.llm_loras)).split(",") if f),
            ask_cache_photos=int(env("ASK_CACHE_PHOTOS", cls.ask_cache_photos)),
        )
