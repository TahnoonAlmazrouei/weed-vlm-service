# Integration guide (contract v1)

For developers calling the Weed VLM service from an app backend. One endpoint does the work: send a photo, get JSON.

## Requirements

- Docker with Docker Compose. NVIDIA GPU optional (NVIDIA driver + NVIDIA Container Toolkit for the `gpu` profile).
- ~3.5 GB disk for model files (+4.3 GB for the optional Q8_0), ~6 GB free RAM; GPU profile: ~4 GB GPU memory.
- Access (ask the owner): membership of the Hugging Face organisation `Sgp26-winners` for the private model repo `Sgp26-winners/weed-vlm-qwen3vl4b`, and read access to the GitHub repo, which also gives the private app image on ghcr.io.

```bash
docker login ghcr.io -u YOUR_GITHUB_USER          # password: a CLASSIC GitHub token with only read:packages
hf auth login                                      # a Hugging Face READ token (pipx install huggingface_hub gives `hf`)
bash scripts/download_models.sh
docker compose --profile gpu up -d                 # or --profile cpu
docker compose --profile gpu ps                    # both services "Up ... (healthy)"
curl -s http://localhost:8000/health               # {"status":"ok","llm":true,"sam":true,"problems":[]} when ready
```

Only port **8000** is published. Call it from your backend, not directly from phones over the internet: there is no authentication, rate limiting or TLS in the service. Put it behind your own backend or a reverse proxy.

## Endpoints

| Method | Path | Answer |
|---|---|---|
| POST | `/analyze?return_mask=rle\|png\|none` | The analysis (below). Form field `image` = the photo (JPEG/PNG/WebP...). Default `rle`. |
| POST | `/describe[?include=analysis]` | Plain-language result for people (below). Form field `image`. |
| GET | `/ui` | A web page to try the service in a browser (upload, phone camera, webcam). |
| GET | `/health` | `{"status": "ok"\|"degraded", "llm": bool, "sam": bool, "problems": [str]}`. `degraded` = something is missing; `problems` says what (model server not reachable or still loading, model files missing, SAM not loaded) and how to fix it. Always HTTP 200. The container is "healthy" only when `status` is `ok`. |
| GET | `/version` | `{"service_version": "1.1.0", "schema_version": "1", "model_version": "weed_vlm_v1-Q4_K_M"}` |
| GET | `/species` | The 20 species names and 3 stage names |
| GET | `/docs` | Interactive OpenAPI page |

Requests are handled one at a time by the model; send photos sequentially or expect queuing (GPU: ~2-3 s per photo, CPU: ~15 s).

## The `/analyze` answer, field by field

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | `"1"` | Contract version. Breaking changes bump it (see Versioning). |
| `model_version` | string | e.g. `weed_vlm_v1-Q4_K_M`. Log it with your results. |
| `image.width`, `image.height` | int | Size of the photo **after** EXIF rotation (the upright photo). |
| `image.exif_rotated` | bool | `true` if the photo carried an EXIF orientation and was rotated/mirrored upright. All boxes and masks are in the upright frame. |
| `detections` | list | One entry per species found (at most one per species: its largest plant). Can be empty. |
| `detections[].species` | string | One of the 20 names from `/species`. |
| `detections[].stage` | string or null | `Vegetative` (no flowers/seed heads, whole plant visible), `Flowering_Seeding` (flowers or seed heads visible), `Uncertain` (too small or partly visible). `null` only if the model gave an invalid stage. |
| `detections[].box_xyxy` | [x1, y1, x2, y2] or null | Pixel box in the upright photo; x2/y2 exclusive. `null` if the model's box was invalid. |
| `detections[].box_0_1000` | [x1, y1, x2, y2] or null | The same box as the model gave it: 0-1000 relative to width/height. |
| `detections[].mask` | object or null | Plant mask (see below). `null` with `return_mask=none`, if masks are disabled, or if the box was invalid. |
| `detections[].mask_area_px` | int or null | Number of mask pixels in the upright photo (also returned with `return_mask=none`). |
| `detections[].impact` | object or null | `sentence`, `source_title`, `source_publisher`, `source_url`, `year` (int or null), `impact_status`. |
| `detections[].impact.impact_status` | string | `checked`: the sentence is sourced and was reviewed by the author (not by an agronomist; see the warning). `needs_check`: not reviewed yet. |
| `warnings` | list of strings | Always at least one (the no-weeds note). Show or log them. |
| `timings_ms` | `{vlm, sam, total}` | Milliseconds spent in the model, in SAM, and in total. |

### Masks

- `return_mask=rle` (default): `{"format": "rle", "size": [height, width], "counts": [...]}`. COCO uncompressed RLE: pixels are read **column by column** (top to bottom, then left to right); counts alternate background/plant runs and **start with background** (a leading 0 if the first pixel is plant). `pycocotools` can decode it directly.
- `return_mask=png`: `{"format": "png", "data": "<base64>"}`, a black/white PNG the size of the upright photo (255 = plant).
- `return_mask=none`: smallest answers; `mask_area_px` is still filled.

Masks are computed on the 784-px image the model sees and scaled up, so edges are blocky at full resolution.

## `/describe`: a ready-to-show result

Same photo upload as `/analyze`, same errors (400 / 413 / 422 / 502). Answer:

```json
{
  "text": "I found 2 weed species in this photo.\n\nThis is a \"Goosegrass\" weed. It is currently in the vegetative stage (leafy, not yet flowering). Goosegrass competes with crops; ... (Source: Cornell University CALS, Weed Science.)\n\nThis is a \"White goosefoot\" weed. Its growth stage could not be determined from this photo. ...",
  "legend": [{"species": "Goosegrass", "display_name": "Goosegrass", "color_hex": "#33F218"},
             {"species": "White goosefoot", "display_name": "White goosefoot", "color_hex": "#F5FFB2"}],
  "overlay_png_base64": "iVBORw0KGgo...",
  "warnings": ["The model never answers 'no weeds': ...", "Impact sentences are sourced and reviewed by the author, not by an agronomist."]
}
```

- `text`: built from a **fixed template**; no word is written by the model. One paragraph per species, paragraphs separated by a blank line (`\n\n`):
  - `This is a "<display name>" weed.`
  - `It is currently in the vegetative stage (leafy, not yet flowering).` or `It is currently in the flowering or seeding stage.`; for *Uncertain* (or an invalid stage from the model) this sentence is `Its growth stage could not be determined from this photo.`
  - the impact sentence for that species **and** stage, then `(Source: <publisher>.)`. For an invalid stage the species' *Uncertain* row is used (in `/analyze` that detection keeps `stage: null` and `impact: null`).
  - With 2 or more species the text starts with `I found <n> weed species in this photo.` With none: `I couldn't find any of the 20 weed species I know in this photo.`
- **Where the wording lives:** every impact sentence and its publisher come **only** from `app/data/impact_table.csv` (one row per species and stage). To change that wording, edit the table; no code change. The fixed template sentences are in `app/describe.py`.
- `legend`: one entry per species, in the same order as the paragraphs: the contract species name, a friendly `display_name` (e.g. `Rice_Sedge` -> "Rice sedge") and its fixed colour. Show a coloured square next to each name; the overlay uses the same colours and labels each plant with its display name. Display names are used only by `/describe` and `/ui`; `/analyze` keeps the contract names. Both come from `app/data/species_colors.csv`.
- `overlay_png_base64`: PNG of the upright photo (longest side at most 1280 px) with each plant mask tinted in its species colour, the box and the display name. Show it with `<img src="data:image/png;base64,...">`. It is 0.3-3 MB.
- `warnings`: the same list as `/analyze`, never mixed into `text`. Show them somewhere the user can find them (the `/ui` page puts the two limitations behind an "About this model" link).
- **Plant check:** the model names a weed even on photos without plants. `/describe` hides a detection when fewer than 5% of its mask pixels are clearly green (Excess Green 2G-R-B > 20 on the 784-px image the model saw); hidden species are left out of `text`, `legend` and the overlay, and if all are hidden the text is `I couldn't find any of the 20 weed species I know in this photo.` Without masks (SAM off, invalid box) nothing can be checked, so nothing is hidden. `/analyze` is **not** filtered and has no plant-check field (contract v1). The thresholds were chosen on validation data:

| Green threshold T | Min green share Y | Correct val weeds hidden (of 1,376) | Real no-plant photos cleared (of 14) | Synthetic non-plant cleared (of 8) |
|---|---|---|---|---|
| 10 | 10% | 7 (0.51%) | 5 | 5 |
| 20 | 3% | 7 (0.51%) | 9 | 5 |
| **20** | **5%** | **8 (0.58%)** | **10** | **5** |
| 20 | 7% | 13 (0.94%) | 12 | 5 |
| 20 | 10% | 20 (1.45%) | 12 | 5 |
| 30 | 5% | 18 (1.31%) | 12 | 5 |

  It does not catch green non-plant objects (green screens, slides, clothes) or weed-free crop fields, where the masks are on real plants.
- `?include=analysis` adds `"analysis"`: the full, unfiltered `/analyze` answer for the same photo (with `return_mask=none`), and `"plant_check"`: `[{"species", "passed", "green_pct"}]` per detection (`null` values when no mask), without a second model call. The `/ui` page uses this for its "Show details (JSON)" view.

```bash
curl -s -F image=@/path/to/photo.jpg http://localhost:8000/describe | python3 -c "import sys,json; print(json.load(sys.stdin)['text'])"
```

## `/ui`: try it in a browser

Open http://localhost:8000/ui. Choose or drop a photo, or take one: **Use camera** opens the phone camera (file input with `capture="environment"`); **Webcam** uses the computer's camera (browsers allow this only on `localhost` or HTTPS). **Analyze** shows the overlay and, next to it (stacked on a phone), the colour legend and the text. "About this model" at the bottom shows the two limitations. "Show details (JSON)" shows the full answer.

To use it from a phone on the same network, open `http://<computer-ip>:8000/ui`; "Use camera" works there, the webcam button needs HTTPS.

## Errors

| HTTP | When | Body |
|---|---|---|
| 400 | The file is not a readable image | `{"detail": "Cannot read image: ..."}` |
| 413 | Image larger than 20 MB (`MAX_UPLOAD_MB`) | `{"detail": ...}` |
| 422 | Missing `image` field or bad `return_mask` | FastAPI validation details |
| 502 | The model server failed, timed out (120 s) or its answer was cut off | `{"detail": "Model server error: ..."}` |

A model answer that is not valid JSON is **not** an error: you get `200` with `detections: []` and a warning. Unknown species names or repeated species from the model are dropped with a warning.

## Warnings you will see

- Always: *"The model never answers 'no weeds' ..."*. On 300 internal test photos without any of the 20 species, it reported at least one weed on **every** photo. Do not use the service to decide that a field is clean.
- When an impact sentence is present: *"Impact sentences are sourced and reviewed by the author, not by an agronomist."*
- Occasionally: format issues in the model answer, ignored unknown/repeated species, masks disabled (`SAM_ENABLED=0`) or unavailable ("SAM did not load": see `/health`).

## Examples

**curl**

```bash
curl -s -F image=@photo.jpg "http://localhost:8000/analyze?return_mask=none"
```

Ready-to-run versions: `bash examples/curl.sh /path/to/photo.jpg` and `python3 examples/analyze.py /path/to/photo.jpg`.

**Python** (no dependencies; `client/weed_client.py` in this repo; `describe(photo)` calls `/describe`)

```python
from weed_client import WeedClient, decode_rle
answer = WeedClient("http://localhost:8000").analyze("photo.jpg")   # return_mask="rle"
for d in answer["detections"]:
    print(d["species"], d["stage"], d["box_xyxy"], d["mask_area_px"])
    rows = decode_rle(d["mask"])              # list of rows of 0/1, height x width
```

**JavaScript** (Node 18+ or browser)

```javascript
const form = new FormData();
form.append("image", new Blob([await fs.promises.readFile("photo.jpg")], { type: "image/jpeg" }), "photo.jpg");
const res = await fetch("http://localhost:8000/analyze?return_mask=rle", { method: "POST", body: form });
if (!res.ok) throw new Error(`${res.status} ${(await res.json()).detail}`);
const answer = await res.json();

// Decode a mask into a Uint8Array (row-major, 1 = plant)
function decodeRle({ size: [h, w], counts }) {
  const mask = new Uint8Array(h * w);
  let pos = 0, value = 0;
  for (const c of counts) {
    if (value) for (let i = pos; i < pos + c; i++) mask[(i % h) * w + Math.floor(i / h)] = 1;
    pos += c; value ^= 1;
  }
  return mask;
}
```

## Versioning

- `service_version` follows semantic versioning (`1.1.0`); the image tag is the same (`ghcr.io/tahnoonalmazrouei/weed-vlm-service:1.1.0`, also `:1.1`).
- `schema_version` changes for any change to the fields of this answer format. Within `"1"` the fields stay exactly as in `docs/contract_v1.schema.json` (it allows no extra fields); only values can change, e.g. `impact_status` became `checked` in 1.1.0. `/describe` is not part of the contract and can gain fields.
- `model_version` changes when the model file changes; accuracy can change with it (see MODEL_CARD.md).
- The Jetson version (later) keeps the same API.

## Example `/analyze` answer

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
        "impact_status": "checked"
      }
    }
  ],
  "warnings": [
    "The model never answers 'no weeds': on 300 weed-free internal test photos it reported at least one weed on every photo. Treat detections on clean fields with caution.",
    "Impact sentences are sourced and reviewed by the author, not by an agronomist."
  ],
  "timings_ms": {"vlm": 1288.0, "sam": 1326.0, "total": 2910.0}
}
```

(Real answer for a 12 MP validation photo on an RTX 5060 laptop GPU; the RLE counts are omitted here.)

## Speed (measured on an RTX 5060 Laptop 8 GB / 24-thread CPU)

| Profile | Per photo, 12 MP phone photo, one weed |
|---|---|
| `gpu` | about 2-3 s (model ~1 s, SAM ~1 s) |
| `cpu` | about 15 s (model ~11 s, SAM ~3 s) |
| `gpu`, `/describe` | 3-5 s (3 validation photos, including the overlay) |

## Options

| Environment variable | Default | Meaning |
|---|---|---|
| `LLM_MODEL` | `weed_vlm_v1-Q4_K_M.gguf` | Model file; `weed_vlm_v1-Q8_0.gguf` after `download_models.sh --with-q8` |
| `MODEL_VERSION` | `weed_vlm_v1-Q4_K_M` | Reported in every answer; set with `LLM_MODEL` |
| `APP_TAG` | `1.1.0` | App image tag (`ghcr.io/tahnoonalmazrouei/weed-vlm-service`) |
| `HF_REPO` | `Sgp26-winners/weed-vlm-qwen3vl4b` | Model repo used by `download_models.sh` |

## Development

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/ruff check . && .venv/bin/python -m pytest -q     # tests use a fake model, no GPU needed
```

The resize, prompt, generation settings and answer parser are exact copies of the training pipeline (`app/model_io.py`, `app/parser.py`); change them only together with a new accuracy check.
