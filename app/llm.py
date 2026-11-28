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
    With `loras` adapters loaded in llama-server, adapter `lora` gets scale 1 and every other one 0 (an omitted
    `lora` field would mean llama-server's global scales, all 0 with --lora-init-without-apply = the bare base)."""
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
        self.loras = loras  # 0: one merged model (2.0.x); 2: base + v5 LoRA (id 0, JSON) + pilot LoRA (id 1, /ask)
        self.timeout_s = timeout_s
        self.max_tokens = max_tokens
        self.dry = dry

    def answer(self, jpeg: bytes) -> Answer:
        return self._post(build_request(jpeg, self.max_tokens, self.dry, lora=0, loras=self.loras))

    def ask(self, jpeg: bytes, question: str) -> Answer:
        """The pilot LoRA's sentence answer (no DRY: the pilot numbers were measured without it)."""
        if self.loras < 2:
            raise LLMError("/ask needs the pilot LoRA: start llama-server with both LoRAs and set LLM_LORAS (README).")
        return self._post(build_request(jpeg, self.max_tokens, prompt=question, lora=1, loras=self.loras))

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
