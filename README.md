# Weed VLM service

![Three result views side by side: 3 Waterhemp, 3 Carpetweed and 3 Morning glory plants, each outlined in its species colour](docs/images/hero.png)
*Three validation photos, one species each, every plant found and outlined in its species colour.*

![The full result view for 3 vegetative Waterhemp plants: masks, legend and cited advice](docs/images/hero_single.png)
*One result: 3 Waterhemp plants (vegetative, as in the gold labels), the colour legend and cited advice.*

![The ask chat with three answers: a count, a yes/no and a location, with the Waterhemp masks on the photo](docs/images/ask.png)
*Ask about the photo: a count ("Count the waterhemp plants."), a yes/no and a location; the photo shows the plants the answer is about.*

<img src="docs/images/phone.png" width="260" alt="The result for 3 vegetative Carpetweed plants on a 390 px wide phone screen">

*On a phone (390 px wide): 3 Carpetweed plants (vegetative, as in the gold labels).*

Photos: val_select (development set) photos from 2SeasonWeedDet8 (Yuzhen Lu, Michigan State University; [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), [zenodo.org/records/10762138](https://zenodo.org/records/10762138)): `20220825_iPhoneSE_YL_8.jpg` (Waterhemp), `20221009_iPhoneSE_YL_34.jpg` (Carpetweed), `20220710_IphoneSE_YL_8.jpg` (Morning glory). On each, the service's species and boxes match the gold labels.

## What it does

Send it a field photo; it finds the weed plants (20 species), numbers and marks each plant in its species colour, counts them per species and tells you their growth stage and why it matters.
It runs on your computer in Docker, with or without an NVIDIA GPU, and answers in a web page or as JSON for your app.

![Example result: three Waterhemp plants tinted in their species colour, each with a numbered box](docs/images/example_overlay.png)

> 3 Waterhemp weeds (plants 1-3). They are currently in the vegetative stage (leafy, not yet flowering). Waterhemp competes with crops, but its tiny seedlings are highly susceptible to rotary hoeing. It can keep emerging into late July, so continue in-row weeding as long as possible to remove later flushes. (Source: Waterhemp, Cornell University CALS, Weed Science.)

Version 2.3 runs the 2.0.1 model file unchanged for `/describe` and `/analyze`, plus one small "difference" LoRA that turns it into the ask model for `/ask` (one-sentence answers about a photo); see [CHANGELOG.md](CHANGELOG.md). **2.1.0 and 2.2.0 had a CropAndWeed regression** (more "No weeds found" on CropAndWeed photos; species F1 on those photos 0.43 instead of 0.52). 2.3.0 fixes it, so use 2.3.0. On 1,159 held-out validation photos it found 45% of the weed plants (plant F1 0.51, species F1 0.80) and reported a weed on 7% of the weed-free photos; it does well on clear single plants and often misses tiny seedlings, so counts are a lower bound ([MODEL_CARD.md](MODEL_CARD.md)).

## Before you start (one time)

1. **Docker:** install Docker with Compose ([Linux](https://docs.docker.com/engine/install/), or Docker Desktop on Windows/Mac) and check that `docker compose version` works.
2. **NVIDIA toolkit (GPU only):** install the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) and check that `docker run --rm --gpus all ubuntu nvidia-smi` lists your GPU. No NVIDIA GPU? Skip this and use `cpu` instead of `gpu` below.
3. **GitHub image login:** accept the repo invite, create a [classic token with only `read:packages`](https://github.com/settings/tokens/new?scopes=read:packages&description=weed-vlm-ghcr), then run `docker login ghcr.io -u YOUR_GITHUB_USERNAME` and paste the token as the password.
4. **Hugging Face login:** send the owner your Hugging Face username and accept the invite to the `Sgp26-winners` organisation (the private model repo `Sgp26-winners/weed-vlm-qwen3vl4b` holds both v1 and v2). Then install the `hf` tool (`pipx install huggingface_hub`), create a [Read token](https://huggingface.co/settings/tokens) and run `hf auth login`.
5. **Hardware:** an NVIDIA GPU with 8 GB (the model uses ~6.9 GB) or the `cpu` profile (much slower); about 7 GB of free disk and 6 GB of free RAM.

## Run it

1. `git clone https://github.com/TahnoonAlmazrouei/weed-vlm-service.git && cd weed-vlm-service`: downloads this repo.
2. `bash scripts/download_models.sh`: downloads the model files (about 6.2 GB) into `./models` and checks them.
3. `docker compose --profile gpu pull`: downloads the two container images.
4. `docker compose --profile gpu up -d`: starts the service in the background.
5. `docker compose --profile gpu ps`: shows both containers; wait until both say "(healthy)" (30-60 s).
6. `curl -s http://localhost:8000/health`: must say `"status":"ok"`; if not, `problems` tells you what is wrong.

## Use it

- **In the browser:** open http://localhost:8000/ui. Drop, choose or take a photo (or click one of the 3 sample photos) and press Analyze. The page shows the photo with numbered outlines, one chip per species (hover or tap to highlight it), the summary with cited advice, and a chat box: type a question or click a suggested one, and the photo switches to the plants that answer is about. It works offline, on a phone and on a desktop, in light and dark mode.
- **From an app, simple:** `curl -F image=@/path/to/your/photo.jpg http://localhost:8000/describe` (use the path of a real photo; keep the `@`). You get a short text per species, a colour legend and the picture with numbered plants.
- **Ask a question:** `/describe` returns a `photo_id`; then `curl -H 'Content-Type: application/json' -d '{"photo_id":"<photo_id>","question":"How many waterhemp plants are there?"}' http://localhost:8000/ask`. You get a one-sentence `answer` and the masks of the plants it is about. The plants from `/describe` are the facts: if the sentence disagrees with them on species or count, `answer` is the `/describe` fact instead, `"disagreement": true`, and the sentence is in `model_answer`. The service keeps the last 100 photos until it restarts (`ASK_CACHE_PHOTOS`). On 200 validation questions the ask LoRA named the right species with F1 0.73, answered yes/no right 87% and counts right 88% of the time.
- **From an app, full data:** `curl -F image=@/path/to/your/photo.jpg http://localhost:8000/analyze` gives the numbered plants (box, mask, stage), a per-species summary and every field. See [docs/INTEGRATION.md](docs/INTEGRATION.md).

### Sample photos on the page

The 3 sample photos in `app/static/samples/` are unchanged copies of val_select photos (development set, SGP `outputs/vlm_v2_20261112/splits/val_select.tsv`), all from 2SeasonWeedDet8 (Yuzhen Lu, Michigan State University; [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), [zenodo.org/records/10762138](https://zenodo.org/records/10762138)). CropAndWeed photos are not used here: their terms do not allow sharing.

| File | Original photo | Dataset |
|---|---|---|
| `sample-1.jpg` | `20221011_iPhoneSE_YL_32.jpg` | 2SeasonWeed |
| `sample-2.jpg` | `20220908_iPhoneSE_YL_86.jpg` | 2SeasonWeed |
| `sample-3.jpg` | `20220825_iPhoneSE_YL_8.jpg` | 2SeasonWeed |

## Switch back to 2.0.1

2.0.1 (one merged model, no `/ask`) stays available: its image `weed-vlm-service:2.0.1` and model `weed_vlm_v2-Q4_K_M.gguf` are kept.
`git switch --detach v2.0.1 && docker compose --profile gpu up -d --force-recreate`; back to 2.3: `git switch -` and the same `up` command.

## Stop it

`docker compose --profile gpu down` stops everything and frees the GPU.

## Troubleshooting

| Problem | Fix |
|---|---|
| `download_models.sh`: "install hf CLI or export HF_TOKEN" | Install `hf` and log in (Before you start, step 4) |
| `download_models.sh`: 401, 403 or "Repository Not Found" | Log in with `hf auth login`, and make sure you accepted the `Sgp26-winners` invite |
| `pull`: "unauthorized" or "denied" | `docker login ghcr.io` with the classic `read:packages` token (step 3) |
| `up`: "could not select device driver nvidia" | Install the NVIDIA Container Toolkit, or use `--profile cpu` |
| `ps`: "unhealthy" or "Restarting" | Read `curl -s localhost:8000/health`; usually model files are missing: rerun step 2, then `docker compose --profile gpu up -d --force-recreate` |
| `llm-gpu` restarts after many photos | Make sure `compose.yaml` passes `--cache-ram 0` to llama-server (it does by default) |
| Webcam button does nothing | Browsers allow the webcam only on `localhost` or HTTPS; use "Use camera" or choose a file |

## Links

- [docs/INTEGRATION.md](docs/INTEGRATION.md): every endpoint and field, examples (curl, Python, JavaScript), speeds, options
- [MODEL_CARD.md](MODEL_CARD.md): the model, its accuracy and limitations
- [CHANGELOG.md](CHANGELOG.md): what changed in each version
- http://localhost:8000/docs: interactive API page (while running)
