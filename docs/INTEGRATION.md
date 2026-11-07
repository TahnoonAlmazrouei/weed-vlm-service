# Integration guide (contract v1)

For developers calling the Weed VLM service from an app backend. One endpoint does the work: send a photo, get JSON.

## Requirements

- Docker with Docker Compose. NVIDIA GPU optional (NVIDIA driver + NVIDIA Container Toolkit for the `gpu` profile).
- ~3.5 GB disk for model files (+4.3 GB for the optional Q8_0), ~6 GB free RAM; GPU profile: ~4 GB GPU memory.
- Access (ask the owner): membership of the Hugging Face organisation `Sgp26-winners` for the private model repo `Sgp26-winners/weed-vlm-qwen3vl4b`, and read access to the GitHub repo, which also gives the private app image on ghcr.io.

```bash
docker login ghcr.io -u YOUR_GITHUB_USER          # password: a GitHub token with read:packages
hf auth login                                      # Hugging Face token with read access
bash scripts/download_models.sh
docker compose --profile gpu up -d                 # or --profile cpu
curl -s http://localhost:8000/health               # {"status":"ok","llm":true,"sam":true} when ready (~30 s)
```

Only port **8000** is published. Call it from your backend, not directly from phones over the internet: there is no authentication, rate limiting or TLS in the service. Put it behind your own backend or a reverse proxy.

## Endpoints

| Method | Path | Answer |
|---|---|---|
| POST | `/analyze?return_mask=rle\|png\|none` | The analysis (below). Form field `image` = the photo (JPEG/PNG/WebP...). Default `rle`. |
| GET | `/health` | `{"status": "ok"\|"degraded", "llm": bool, "sam": bool}`; `degraded` = the model server is not reachable yet |
| GET | `/version` | `{"service_version": "1.0.0", "schema_version": "1", "model_version": "weed_vlm_v1-Q4_K_M"}` |
| GET | `/species` | The 20 species names and 3 stage names |
| GET | `/docs` | Interactive OpenAPI page |

Requests are handled one at a time by the model; send photos sequentially or expect queuing (GPU: ~2-3 s per photo, CPU: ~15 s).

## The answer, field by field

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
| `detections[].impact.impact_status` | string | `needs_check`: the sentence is sourced but not yet checked by an expert. Show it as advisory. |
| `warnings` | list of strings | Always at least one (the no-weeds note). Show or log them. |
| `timings_ms` | `{vlm, sam, total}` | Milliseconds spent in the model, in SAM, and in total. |

### Masks

- `return_mask=rle` (default): `{"format": "rle", "size": [height, width], "counts": [...]}`. COCO uncompressed RLE: pixels are read **column by column** (top to bottom, then left to right); counts alternate background/plant runs and **start with background** (a leading 0 if the first pixel is plant). `pycocotools` can decode it directly.
- `return_mask=png`: `{"format": "png", "data": "<base64>"}`, a black/white PNG the size of the upright photo (255 = plant).
- `return_mask=none`: smallest answers; `mask_area_px` is still filled.

Masks are computed on the 784-px image the model sees and scaled up, so edges are blocky at full resolution.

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
- When an impact sentence is present: *"Impact sentences are sourced but not yet expert-checked ..."*.
- Occasionally: format issues in the model answer, ignored unknown/repeated species, masks disabled.

## Examples

**curl**

```bash
curl -s -F image=@photo.jpg "http://localhost:8000/analyze?return_mask=none"
```

**Python** (no dependencies; `client/weed_client.py` in this repo)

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

- `service_version` follows semantic versioning (`1.0.0`); the image tag is the same (`ghcr.io/tahnoonalmazrouei/weed-vlm-service:1.0.0`, also `:1.0`).
- `schema_version` changes only for breaking changes to this answer format. New optional fields can appear within `"1"`: ignore fields you do not know.
- `model_version` changes when the model file changes; accuracy can change with it (see MODEL_CARD.md).
- The Jetson version (later) keeps the same API.
