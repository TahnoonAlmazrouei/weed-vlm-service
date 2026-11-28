"""Client for llama-server's OpenAI-compatible /v1/chat/completions (the `llm` container)."""

import base64
from dataclasses import dataclass

import httpx

from .model_io import DRY, GENERATION, PHOTO_PROMPT


class LLMError(RuntimeError):
    pass


@dataclass(frozen=True)
class Answer:
    text: str
    cut_off: bool = False  # generation stopped at max_tokens (the list may not be closed)
    new_tokens: int | None = None


def build_request(jpeg: bytes, max_tokens: int = GENERATION["max_tokens"], dry: bool = False,
                  prompt: str = PHOTO_PROMPT, lora: int | None = None, loras: int = 0):
    """Same layout as training and the Step 2 gate: image first, then "\\n" + prompt; no system message.
    With `loras` adapters loaded in llama-server, every adapter's scale is sent explicitly: `lora` gets 1, the others 0
    (lora=None: all 0). Never omit the field: llama.cpp b12169 lists the adapter at scale 1.0 even with
    --lora-init-without-apply, so an omitted field ran /describe on base + pilot and found no weeds (2.3.0 test)."""
    url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
    content = [{"type": "image_url", "image_url": {"url": url}}, {"type": "text", "text": "\n" + prompt}]
    body = dict(messages=[{"role": "user", "content": content}], stream=False,
                **{**GENERATION, "max_tokens": max_tokens}, **(DRY if dry else {}))
    if loras:
        body["lora"] = [{"id": i, "scale": float(i == lora)} for i in range(loras)]
    return body


class LlamaServer:
    def __init__(self, base_url: str, timeout_s: float = 120.0, max_tokens: int = GENERATION["max_tokens"],
                 dry: bool = False, loras: int = 0):
        self.base_url = base_url.rstrip("/")
        self.loras = loras  # 0: merged v5 only (2.0.x, no /ask); 1: merged v5 + difference LoRA (pilot - v5) at id 0
        self.timeout_s = timeout_s
        self.max_tokens = max_tokens
        self.dry = dry

    def answer(self, jpeg: bytes) -> Answer:
        """Merged v5 exactly (= 2.0.1): the difference LoRA at scale 0, sent explicitly."""
        return self._post(build_request(jpeg, self.max_tokens, self.dry, lora=None, loras=self.loras))

    def ask(self, jpeg: bytes, question: str) -> Answer:
        """Merged v5 + (pilot - v5) at scale 1 = the pilot's sentence answer.

        No DRY: the pilot was measured without it.
        """
        if self.loras < 1:
            raise LLMError("/ask needs the difference LoRA: start llama-server with it and set LLM_LORAS (README).")
        return self._post(build_request(jpeg, self.max_tokens, prompt=question, lora=0, loras=self.loras))

    def _post(self, body: dict) -> Answer:
        try:
            r = httpx.post(self.base_url + "/v1/chat/completions", json=body, timeout=self.timeout_s)
            r.raise_for_status()
            body = r.json()
            choice = body["choices"][0]
            text = choice["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as e:
            raise LLMError(f"Model server error: {e}") from e
        return Answer(text=text, cut_off=choice.get("finish_reason") == "length",
                      new_tokens=(body.get("usage") or {}).get("completion_tokens"))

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
