"""Client for llama-server's OpenAI-compatible /v1/chat/completions (the `llm` container)."""

import base64

import httpx

from .model_io import GENERATION, PHOTO_PROMPT


class LLMError(RuntimeError):
    pass


def build_request(jpeg: bytes):
    """Same layout as training and the Step 2 gate: image first, then "\\n" + prompt; no system message."""
    url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
    content = [{"type": "image_url", "image_url": {"url": url}}, {"type": "text", "text": "\n" + PHOTO_PROMPT}]
    return dict(messages=[{"role": "user", "content": content}], stream=False, **GENERATION)


class LlamaServer:
    def __init__(self, base_url: str, timeout_s: float = 120.0):
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    def answer(self, jpeg: bytes) -> str:
        try:
            r = httpx.post(self.base_url + "/v1/chat/completions", json=build_request(jpeg), timeout=self.timeout_s)
            r.raise_for_status()
            choice = r.json()["choices"][0]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise LLMError(f"Model server error: {e}") from e
        if choice.get("finish_reason") == "length":
            raise LLMError("Model answer was cut off at 512 tokens")
        return choice["message"]["content"]

    def status(self) -> str | None:
        """None when the model server is ready, else a plain-English problem with the next step."""
        try:
            code = httpx.get(self.base_url + "/health", timeout=3).status_code
        except httpx.HTTPError:
            return (f"Model server not reachable at {self.base_url}. Run `docker compose --profile gpu ps` "
                    "(or --profile cpu): llm-gpu / llm-cpu must be 'Up (healthy)'. If it is missing or restarting, "
                    "see `docker compose --profile gpu logs llm-gpu`; usually the model files are missing in ./models.")
        if code == 503:
            return "Model server is still loading the model; try again in about 30 s."
        if code != 200:
            return f"Model server /health answered HTTP {code}."
        return None

    def ready(self) -> bool:
        return self.status() is None
