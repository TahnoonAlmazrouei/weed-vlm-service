# Setup, use and troubleshooting

The detailed guide behind the [README](../README.md) quick start. Photo credits: [PHOTOS.md](PHOTOS.md).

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
- **Ask a question:** `/describe` returns a `photo_id`; then `curl -H 'Content-Type: application/json' -d '{"photo_id":"<photo_id>","question":"How many waterhemp plants are there?"}' http://localhost:8000/ask`. You get a one-sentence `answer` and the masks of the plants it is about. The plants from `/describe` are the facts: if the sentence disagrees with them on species or count, `answer` is the `/describe` fact instead, `"disagreement": true`, and the sentence is in `model_answer`. The service keeps the last 100 photos until it restarts (`ASK_CACHE_PHOTOS`).
- **From an app, full data:** `curl -F image=@/path/to/your/photo.jpg http://localhost:8000/analyze` gives the numbered plants (box, mask, stage), a per-species summary and every field. See [INTEGRATION.md](INTEGRATION.md).

### Example result

![Example result: three Waterhemp plants tinted in their species colour, each with a numbered box](images/example_overlay.png)

> 3 Waterhemp weeds (plants 1-3). They are currently in the vegetative stage (leafy, not yet flowering). Waterhemp competes with crops, but its tiny seedlings are highly susceptible to rotary hoeing. It can keep emerging into late July, so continue in-row weeding as long as possible to remove later flushes. (Source: Waterhemp, Cornell University CALS, Weed Science.)

![The full result view for 3 vegetative Waterhemp plants: masks, legend and cited advice](images/hero_single.png)
*One result (2.2.0 UI): 3 Waterhemp plants (vegetative, as in the gold labels), the colour legend and cited advice.*

![The ask chat with three answers: a count, a yes/no and a location, with the Waterhemp masks on the photo](images/ask.png)
*Ask about the photo (2.2.0 UI): a count ("Count the waterhemp plants."), a yes/no and a location; the photo shows the plants the answer is about.*

<img src="images/phone.png" width="260" alt="The P01 result (Goosegrass and Carpetweed) on a 390 px wide phone screen">

*On a phone (390 px wide), 2.3.2.*

## Versions

Version 2.3 runs the 2.0.1 model file unchanged for `/describe` and `/analyze`, plus one small "difference" LoRA that turns it into the ask model for `/ask` (one-sentence answers about a photo); see [CHANGELOG.md](../CHANGELOG.md). **2.1.0 and 2.2.0 had a CropAndWeed regression** (more "No weeds found" on CropAndWeed photos; species F1 on those photos 0.43 instead of 0.52). 2.3.0 fixes it, so use 2.3.0 or later. Accuracy and limitations: [MODEL_CARD.md](../MODEL_CARD.md).

### Switch back to 2.0.1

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
| Camera button does nothing | Browsers allow the webcam only on `localhost` or HTTPS; use the file picker instead |

## Links

- [INTEGRATION.md](INTEGRATION.md): every endpoint and field, examples (curl, Python, JavaScript), speeds, options
- [MODEL_CARD.md](../MODEL_CARD.md): the model, its accuracy and limitations
- [CHANGELOG.md](../CHANGELOG.md): what changed in each version
- [tools/architecture/](../tools/architecture/): rebuilds `images/architecture.png`
- http://localhost:8000/docs: interactive API page (while running)
