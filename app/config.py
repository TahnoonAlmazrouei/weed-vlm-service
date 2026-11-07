"""Settings from environment variables (all optional)."""

import os
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


@dataclass(frozen=True)
class Settings:
    llm_url: str = "http://llm:8080"  # llama-server (OpenAI-compatible)
    llm_timeout_s: float = 120.0
    model_version: str = "weed_vlm_v1-Q4_K_M"
    sam_enabled: bool = True
    sam_device: str = "cpu"  # cpu | cuda | auto
    sam_checkpoint: str = "/models/sam2.1_hiera_tiny.pt"
    impact_table: str = str(DATA / "impact_table.csv")
    max_upload_mb: float = 20.0

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ.get
        return cls(
            llm_url=env("LLM_URL", cls.llm_url).rstrip("/"),
            llm_timeout_s=float(env("LLM_TIMEOUT_S", cls.llm_timeout_s)),
            model_version=env("MODEL_VERSION", cls.model_version),
            sam_enabled=env("SAM_ENABLED", "1") not in ("0", "false", "False"),
            sam_device=env("SAM_DEVICE", cls.sam_device),
            sam_checkpoint=env("SAM_CHECKPOINT", cls.sam_checkpoint),
            impact_table=env("IMPACT_TABLE", cls.impact_table),
            max_upload_mb=float(env("MAX_UPLOAD_MB", cls.max_upload_mb)),
        )
