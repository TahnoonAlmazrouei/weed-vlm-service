# Weed VLM service

Send a field photo, get back the weeds in it: **species** (20 species), **growth stage**, a **box** and a **mask** around the largest plant of each species, and a sourced **impact sentence**. One HTTP call, JSON answer, runs in Docker on any PC (NVIDIA GPU optional).

```
his app ──POST photo──►  app container (this repo)          llm container
        ◄──── JSON ────  FastAPI + parser + SAM 2.1 tiny ──► llama.cpp server + weed_vlm_v1 (GGUF)
```

## Quick start (3 commands)

Needs Docker (with the NVIDIA Container Toolkit for a GPU) and access to the private model repo [`Sgp26-winners/weed-vlm-qwen3vl4b`](https://huggingface.co/Sgp26-winners/weed-vlm-qwen3vl4b) on Hugging Face (membership of the `Sgp26-winners` organisation; `hf auth login` first).

```bash
bash scripts/download_models.sh                 # ~3.5 GB into ./models, every file sha256-checked
docker compose --profile gpu up -d              # or: --profile cpu  (no GPU, ~15 s per photo)
curl -F image=@photo.jpg http://localhost:8000/analyze
```

`docker compose --profile gpu down` stops it. Interactive API docs: http://localhost:8000/docs.

## Example answer

```json
{
  "schema_version": "1",
  "model_version": "weed_vlm_v1-Q4_K_M",
  "image": {"width": 3024, "height": 4032, "exif_rotated": false},
  "detections": [
    {
      "species": "Waterhemp",
      "stage": "Vegetative",
      "box_xyxy": [825, 1495, 1978, 2666],
      "box_0_1000": [273, 371, 654, 661],
      "mask": {"format": "rle", "size": [4032, 3024], "counts": ["... run lengths, omitted here ..."]},
      "mask_area_px": 311105,
      "impact": {
        "sentence": "Waterhemp competes with crops, but tiny seedlings are vulnerable to mechanical weeding, making early control valuable.",
        "source_title": "Waterhemp",
        "source_publisher": "Cornell University CALS, Weed Science",
        "source_url": "https://cals.cornell.edu/weed-science/weed-profiles/waterhemp",
        "year": null,
        "impact_status": "needs_check"
      }
    }
  ],
  "warnings": [
    "The model never answers 'no weeds': on 300 weed-free internal test photos it reported at least one weed on every photo. Treat detections on clean fields with caution.",
    "Impact sentences are sourced but not yet expert-checked (impact_status: needs_check)."
  ],
  "timings_ms": {"vlm": 1288.0, "sam": 1326.0, "total": 2910.0}
}
```

(Real answer for a 12 MP validation photo on an RTX 5060 laptop GPU; the RLE counts are omitted here.)

## Speed (RTX 5060 Laptop 8 GB / 24-thread CPU)

| Profile | Per photo, 12 MP phone photo, one weed |
|---|---|
| `gpu` | about 2-3 s (model ~1 s, SAM ~1 s) |
| `cpu` | about 15 s (model ~11 s, SAM ~3 s) |

## Docs

- [docs/INTEGRATION.md](docs/INTEGRATION.md): for app developers - every field, errors, examples (curl, Python, JavaScript).
- [docs/contract_v1.schema.json](docs/contract_v1.schema.json): the JSON Schema of the answer.
- [MODEL_CARD.md](MODEL_CARD.md): the model, its data, accuracy and limitations.
- [CHANGELOG.md](CHANGELOG.md)

## Options

| Environment variable | Default | Meaning |
|---|---|---|
| `LLM_MODEL` | `weed_vlm_v1-Q4_K_M.gguf` | Model file; `weed_vlm_v1-Q8_0.gguf` after `download_models.sh --with-q8` |
| `MODEL_VERSION` | `weed_vlm_v1-Q4_K_M` | Reported in every answer; set with `LLM_MODEL` |
| `APP_TAG` | `1.0.0` | App image tag (`ghcr.io/tahnoonalmazrouei/weed-vlm-service`) |
| `HF_REPO` | `Sgp26-winners/weed-vlm-qwen3vl4b` | Model repo used by `download_models.sh` |

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check . && .venv/bin/python -m pytest -q     # tests use a fake model, no GPU needed
```

The resize, prompt, generation settings and answer parser are exact copies of the training pipeline (`app/model_io.py`, `app/parser.py`); change them only together with a new accuracy check.
