# Integration guide (schema v2, service 2.x)

For developers calling the Weed VLM service from an app backend: send a photo, get JSON. Service 1.x (schema v1, one box per species) is described in the 1.1.0 release; schema v2 is a **breaking change**.

## Requirements

- Docker with Docker Compose. NVIDIA GPU optional (driver + NVIDIA Container Toolkit for the `gpu` profile); the 8B Q4_K_M uses ~6.7 GB of GPU memory (fits an 8 GB GPU; SAM runs on the CPU).
- ~6.3 GB disk for model files, ~6 GB free RAM.
- Access: membership of the Hugging Face organisation `Sgp26-winners` for the private model repo `Sgp26-winners/weed-vlm-qwen3vl4b` (v2 files next to v1's).

```bash
bash scripts/download_models.sh
docker compose --profile gpu up -d                 # or --profile cpu
curl -s http://localhost:8000/health               # {"status":"ok","llm":true,"sam":true,"problems":[]} when ready
```

Only port **8000** is published; there is no authentication, rate limiting or TLS. Put it behind your own backend.

## Endpoints

| Method | Path | Answer |
|---|---|---|
| POST | `/analyze?return_mask=rle\|png\|none` | The analysis (below). Form field `image`. Default `rle`. |
| POST | `/describe[?include=analysis]` | Plain-language result: per-species text, legend, numbered overlay PNG. |
| GET | `/ui` | Web page to try the service. |
| GET | `/health` | `{"status": "ok"\|"degraded", "llm", "sam", "problems": [str]}` |
| GET | `/version` | service / schema / model version, prompt, `max_new_tokens`, `dry_sampler`, `max_plants_per_species`, `duplicate_iou`, `mask_cleanup` |
| GET | `/species` | The 20 species and 3 stages |

## The `/analyze` answer

| Field | Meaning |
|---|---|
| `schema_version` | `"2"` |
| `model_version` | e.g. `weed_vlm_v2-Q4_K_M` |
| `image` | `width`, `height` of the upright photo, `exif_rotated` |
| `plants[]` | One entry per plant, **numbered 1..n** (the numbers on the `/describe` overlay). Grouped by species in order of first appearance, largest box first; at most 10 per species. Empty on a weed-free photo. |
| `plants[].number`, `species`, `scientific_name`, `stage` | `stage` is `Vegetative`, `Flowering_Seeding` or `Uncertain` (an invalid stage from the model becomes `Uncertain`, see `debug.notes`) |
| `plants[].box_xyxy` / `box_0_1000` | Pixel box in the upright photo (x2/y2 exclusive) / the model's box on 0-1000 |
| `plants[].mask`, `mask_area_px` | Mask (RLE / PNG / null) and its pixel count |
| `species_summary[]` | Per species: `count`, `count_by_stage`, `most_advanced_stage` (Flowering_Seeding > Vegetative > Uncertain), `plant_numbers`, `impact` |
| `species_summary[].impact` | For the most advanced stage: `stage`, `text`, `source_title`, `source_publisher`, `source_url`, `year` (int or null), `impact_status` (`needs_check` = draft still to be reviewed by the author; `checked` = reviewed by the author, not an agronomist) |
| `summary` | `weeds_found`, `plant_count`, `species_count`, `text` (`"No weeds found."` on a weed-free photo) |
| `warnings` | Always the model's limits note; plus cut-off, dropped objects, masks off, impact status |
| `debug` | `answer_complete` (list closed), `cut_off` (token limit hit), `new_tokens`, `model_objects`, `plants_kept`, `dropped[]` (`object_index`, `code`: not_object / unknown_species / bad_box / empty_box / duplicate / over_cap, `reason`, `object`), `notes[]`, `raw_answer` |
| `timings_ms` | `vlm`, `sam`, `total` |

Full schema: `docs/contract_v2.schema.json`.

**Robust parsing.** The model sometimes repeats a plant until the 1,024-token limit, so the list never closes. The service reads the answer plant by plant and keeps every complete plant before the cut, drops duplicates (same species, box IoU >= 0.9), keeps the 10 largest per species, drops unknown species names and empty boxes, and clips boxes to the image. Everything dropped is listed in `debug.dropped`. A cut-off answer is a `200`, not an error.

**Masks.** `rle` (default): COCO uncompressed RLE, column-major, starts with background. `png`: base64 black/white PNG. `none`: `mask_area_px` only. Masks come from SAM 2.1 tiny on the 784-px image, one per plant from its box; neighbouring plants' masks can overlap (`SAM_CLEANUP=1` gives each pixel to one plant, but it was not better on validation, see MODEL_CARD.md).

## Example `/analyze` answer (real, `return_mask=none`, RTX 5060 laptop)

```json
{
  "schema_version": "2", "model_version": "weed_vlm_v2-Q4_K_M",
  "image": {"width": 640, "height": 480, "exif_rotated": false},
  "plants": [
    {"number": 1, "species": "Waterhemp", "scientific_name": "Amaranthus tuberculatus", "stage": "Vegetative",
     "box_xyxy": [169, 20, 522, 402], "box_0_1000": [265, 42, 815, 837], "mask_area_px": 31990, "mask": null},
    {"number": 2, "species": "Waterhemp", "scientific_name": "Amaranthus tuberculatus", "stage": "Vegetative",
     "box_xyxy": [383, 0, 640, 264], "box_0_1000": [599, 0, 1000, 548], "mask_area_px": 16913, "mask": null},
    {"number": 3, "species": "Waterhemp", "scientific_name": "Amaranthus tuberculatus", "stage": "Vegetative",
     "box_xyxy": [128, 290, 270, 480], "box_0_1000": [201, 605, 421, 1000], "mask_area_px": 8471, "mask": null}
  ],
  "species_summary": [
    {"species": "Waterhemp", "scientific_name": "Amaranthus tuberculatus", "count": 3,
     "count_by_stage": {"Vegetative": 3, "Flowering_Seeding": 0, "Uncertain": 0},
     "most_advanced_stage": "Vegetative", "plant_numbers": [1, 2, 3],
     "impact": {"stage": "Vegetative",
                "text": "Waterhemp competes with crops, but its tiny seedlings are highly susceptible to rotary hoeing. It can keep emerging into late July, so continue in-row weeding as long as possible to remove later flushes.",
                "source_title": "Waterhemp", "source_publisher": "Cornell University CALS, Weed Science",
                "source_url": "https://cals.cornell.edu/weed-science/weed-profiles/waterhemp", "year": null,
                "impact_status": "needs_check"}}
  ],
  "summary": {"weeds_found": true, "plant_count": 3, "species_count": 1, "text": "3 weed plants of 1 species found: 3 Waterhemp."},
  "warnings": ["The model finds fewer than half of the weed plants (plant recall 45% on 1,159 held-out validation photos) and often misses tiny seedlings; on weed-free held-out photos it reported a weed on 7%. Counts are a lower bound.",
               "Impact texts are drafts written from the cited sources; they still need the author's review and are not checked by an agronomist."],
  "debug": {"answer_complete": true, "cut_off": false, "new_tokens": 119, "model_objects": 3, "plants_kept": 3,
            "max_plants_per_species": 10, "dropped": [], "notes": [], "raw_answer": "[{\"species\": \"Waterhemp\", ...}]"},
  "timings_ms": {"vlm": 2938.5, "sam": 933.1, "total": 3879.6}
}
```

## `/describe`

```json
{"text": "3 Waterhemp weeds (plants 1-3). They are currently in the vegetative stage (leafy, not yet flowering). Waterhemp competes with crops, ... (Source: Waterhemp, Cornell University CALS, Weed Science.)",
 "legend": [{"species": "Waterhemp", "display_name": "Waterhemp", "color_hex": "#E6001E", "count": 3, "plant_numbers": [1, 2, 3]}],
 "overlay_png_base64": "iVBORw0KGgo...", "warnings": ["..."]}
```

- `text`: fixed template, one paragraph per species. One plant: v1's wording, `This is a "Waterhemp" weed (plant 1). It is currently in the vegetative stage (leafy, not yet flowering).`; several: `3 Waterhemp weeds (plants 1-3). They are currently in the vegetative stage (leafy, not yet flowering).` Stage sentences: vegetative `... in the vegetative stage (leafy, not yet flowering).`, flowering `... in the flowering or seeding stage.`, uncertain `Its/Their growth stage could not be determined from this photo.` Mixed stages get one sentence per stage group: `Plants 1 and 3 are currently in the vegetative stage (...). Plant 2 is currently in the flowering or seeding stage.` Then the impact text (with mixed stages prefixed `At its most advanced stage here (flowering or seeding):`) for the most advanced stage and `(Source: <title>, <publisher>, <year>.)`. With 2+ species it starts with `I found <n> weed plants of <k> species in this photo.`; with none: `No weeds found in this photo.` Impact texts come only from `app/data/impact_table_v2.csv` (column `impact_text`).
- `overlay_png_base64`: upright photo (longest side <= 1280 px), each plant's mask tinted in its species colour with a thin dark outline, its box and its **number**. Colours: `app/data/species_colors.csv`.
- **Plant check:** a plant is hidden in `/describe` and `/ui` when fewer than 5% of its mask pixels are green (Excess Green > 20); the other plants keep their numbers. `/analyze` is not filtered. `?include=analysis` adds the unfiltered `analysis` and `plant_check: [{"number", "species", "passed", "green_pct"}]`.

## Errors

| HTTP | When |
|---|---|
| 400 | Not a readable image |
| 413 | Larger than 20 MB (`MAX_UPLOAD_MB`) |
| 422 | Missing `image` or bad query value |
| 502 | Model server failed or timed out (`LLM_TIMEOUT_S`, 300 s) |

## Options

| Variable | Default | Meaning |
|---|---|---|
| `LLM_MODEL` / `MODEL_VERSION` | `weed_vlm_v2-Q4_K_M.gguf` / `weed_vlm_v2-Q4_K_M` | Model file and reported name |
| `LLM_MAX_TOKENS` | `1024` | Token limit per answer |
| `LLM_DRY` | `0` | `1` sends llama.cpp's DRY sampler (not used: it changed 31 of 295 normal validation answers) |
| `SAM_CLEANUP` | `0` | `1` = mask clean-up (one plant per pixel); not better on validation |
| `SAM_DEVICE` | `cpu` | `cuda` only if the GPU has room next to the model |
| `APP_TAG` | `2.0.1` | App image tag |
| `HF_REPO` | `Sgp26-winners/weed-vlm-qwen3vl4b` | Model repo used by `download_models.sh` |

The llama-server flags in `compose.yaml` include `--cache-ram 0`: without it, llama.cpp b12169 keeps up to 8 GB of old prompts in RAM and was killed by the out-of-memory killer after ~80 photos on an 8 GB-RAM laptop.

## Speed (RTX 5060 Laptop 8 GB)

Model ~1.1 s mean (0.4 s median, up to ~25 s for long answers) + SAM on the CPU ~1 s per photo; `/describe` 2-4 s on the 5 test photos.

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check . && .venv/bin/python -m pytest -q     # fake model, no GPU needed
```
