# Weed VLM service

## What it does

Send it a field photo; it finds the weeds (20 species), marks each one in its own colour and tells you its growth stage and why it matters.
It runs on your computer in Docker, with or without an NVIDIA GPU, and answers in a web page or as JSON for your app.

![Illustration of a result: the weed tinted in its species colour, with a box and a label](docs/images/example.svg)

> This is a "Congress grass" weed. It is currently in the flowering or seeding stage. Congress grass can produce seed repeatedly, and buried seed can persist; preventing further seed set limits continuing spread. (Source: New South Wales Department of Primary Industries and Regional Development, WeedWise.)

## Before you start (one time)

1. **Docker:** install Docker with Compose ([Linux](https://docs.docker.com/engine/install/), or Docker Desktop on Windows/Mac) and check that `docker compose version` works.
2. **NVIDIA toolkit (GPU only):** install the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) and check that `docker run --rm --gpus all ubuntu nvidia-smi` lists your GPU. No NVIDIA GPU? Skip this and use `cpu` instead of `gpu` below.
3. **GitHub image login:** accept the repo invite, create a [classic token with only `read:packages`](https://github.com/settings/tokens/new?scopes=read:packages&description=weed-vlm-ghcr), then run `docker login ghcr.io -u YOUR_GITHUB_USERNAME` and paste the token as the password.
4. **Hugging Face login:** send the owner your Hugging Face username and accept the invite to the `Sgp26-winners` organisation. Then install the `hf` tool (`pipx install huggingface_hub`), create a [Read token](https://huggingface.co/settings/tokens) and run `hf auth login`.

## Run it

1. `git clone https://github.com/TahnoonAlmazrouei/weed-vlm-service.git && cd weed-vlm-service`: downloads this repo.
2. `bash scripts/download_models.sh`: downloads the model files (about 3.5 GB) into `./models` and checks them.
3. `docker compose --profile gpu pull`: downloads the two container images.
4. `docker compose --profile gpu up -d`: starts the service in the background.
5. `docker compose --profile gpu ps`: shows both containers; wait until both say "(healthy)" (30-60 s).
6. `curl -s http://localhost:8000/health`: must say `"status":"ok"`; if not, `problems` tells you what is wrong.

## Use it

- **In the browser:** open http://localhost:8000/ui, choose or take a photo, press Analyze.
- **From an app, simple:** `curl -F image=@/path/to/your/photo.jpg http://localhost:8000/describe` (use the path of a real photo; keep the `@`). You get a short text, a colour legend and the marked-up picture.
- **From an app, full data:** `curl -F image=@/path/to/your/photo.jpg http://localhost:8000/analyze` gives boxes, masks and every field. See [docs/INTEGRATION.md](docs/INTEGRATION.md).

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
| Webcam button does nothing | Browsers allow the webcam only on `localhost` or HTTPS; use "Use camera" or choose a file |

## Links

- [docs/INTEGRATION.md](docs/INTEGRATION.md): every endpoint and field, examples (curl, Python, JavaScript), speeds, options
- [MODEL_CARD.md](MODEL_CARD.md): the model, its accuracy and limitations
- [CHANGELOG.md](CHANGELOG.md): what changed in each version
- http://localhost:8000/docs: interactive API page (while running)
