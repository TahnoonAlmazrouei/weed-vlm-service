"""Onboarding (since v1.1.0): missing model files or model server are reported in /health and the startup log."""

import logging

from conftest import FakeLLM, FakeSam, jpeg_bytes
from fastapi.testclient import TestClient

from app.config import Settings
from app.llm import LlamaServer
from app.main import create_app


class DownLLM(FakeLLM):
    def status(self):
        return "Model server not reachable at http://llm:8080."


def test_missing_model_files_reported_and_logged(tmp_path, caplog):
    s = Settings(models_dir=str(tmp_path), sam_checkpoint=str(tmp_path / "sam2.1_hiera_tiny.pt"))
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with TestClient(create_app(s, llm=DownLLM(), load_sam=True)) as client:  # no crash without SAM file
            h = client.get("/health").json()
    assert h["status"] == "degraded" and h["llm"] is False and h["sam"] is False
    text = "\n".join(h["problems"])
    for f in ("qwen3vl8b-nf4base-Q4_K_M.gguf", "weed_vlm_v2-mmproj-F16.gguf", "weed_vlm_v5-lora.gguf",
              "weed_vlm_ask_pilot-lora.gguf", "sam2.1_hiera_tiny.pt",
              "not reachable", "download_models.sh"):
        assert f in text
    assert text.count("sam2.1_hiera_tiny.pt") == 1  # the SAM file is listed once
    assert "SERVICE NOT READY" in caplog.text and "qwen3vl8b-nf4base-Q4_K_M.gguf" in caplog.text
    assert "Model server: Model server not reachable" in caplog.text


def test_all_files_present_is_ok(tmp_path):
    for f in ("qwen3vl8b-nf4base-Q4_K_M.gguf", "weed_vlm_v2-mmproj-F16.gguf", "weed_vlm_v5-lora.gguf",
              "weed_vlm_ask_pilot-lora.gguf"):
        (tmp_path / f).write_bytes(b"x")
    s = Settings(models_dir=str(tmp_path))
    h = TestClient(create_app(s, llm=FakeLLM(), sam=FakeSam(), load_sam=False)).get("/health").json()
    assert h == {"status": "ok", "llm": True, "sam": True, "problems": []}


def test_analyze_warning_when_sam_did_not_load(tmp_path):
    s = Settings(sam_checkpoint=str(tmp_path / "missing.pt"))
    client = TestClient(create_app(s, llm=FakeLLM(), load_sam=True))
    a = client.post("/analyze", files={"image": ("p.jpg", jpeg_bytes(640, 480), "image/jpeg")}).json()
    assert a["plants"][0]["mask"] is None
    assert any("SAM did not load" in w for w in a["warnings"])


def test_real_client_explains_unreachable_server():
    p = LlamaServer("http://127.0.0.1:9").status()  # nothing listens on port 9
    assert "not reachable" in p and "docker compose --profile gpu ps" in p
