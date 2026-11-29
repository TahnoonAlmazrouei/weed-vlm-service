<div align="center">

# Weed finder

**A fine-tuned vision-language model (Qwen3-VL-8B + QLoRA) for weed detection.**

**Take a photo of a field. Weed finder marks every weed, names its species and growth stage,<br>gives cited control advice, and answers your questions about the photo.**

Runs offline on one laptop with an 8 GB NVIDIA GPU.

<a href="https://github.com/TahnoonAlmazrouei/weed-vlm-service/actions/workflows/ci.yml"><img src="https://github.com/TahnoonAlmazrouei/weed-vlm-service/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="https://github.com/TahnoonAlmazrouei/weed-vlm-service/releases"><img src="https://img.shields.io/github/v/release/TahnoonAlmazrouei/weed-vlm-service?color=2E6B3A" alt="Latest release"></a> <img src="https://img.shields.io/badge/model-Qwen3--VL--8B%20%2B%20QLoRA-2E6B3A" alt="Model: Qwen3-VL-8B + QLoRA"> <img src="https://img.shields.io/badge/serving-llama.cpp%20%2B%20Docker-2E6B3A" alt="Serving: llama.cpp + Docker"> <a href="LICENSE"><img src="https://img.shields.io/badge/code-Apache%202.0-blue" alt="Code licence: Apache 2.0"></a>

<img src="docs/images/chase.gif" width="100%" alt="Animated band: a farmer chases a weed across the soil">

[Quick start](#quick-start) · [The app](#the-app) · [How it works](#how-it-works) · [Results](#results) · [API](#api) · [Model access](#model-access)

</div>

<img src="docs/images/gallery.jpg" width="100%" alt="Six field photos, each weed outlined, numbered and coloured by species">

<sub>Four validation photos from 2SeasonWeedDet8 and two web photos, marked by service 2.3.2. Credits below.</sub>

## What it does

- **Finds and names** every weed plant: species, growth stage and box, from Qwen3-VL-8B fine-tuned with QLoRA.
- **Outlines** each plant with SAM 2.1, numbered and coloured by species.
- **Advises** with a short control note per species, each one citing its extension or research source.
- **Answers questions** such as "How many goosegrass?" or "Is it flowering?", and checks every answer against the marked plants before showing it.

## The app

<p align="center">
  <img src="docs/images/hero.png" width="64%" alt="Weed finder result: numbered masks, summary and advice">
  <img src="docs/images/ask.png" width="33%" alt="Asking about the photo: a question and the checked answer">
</p>

Drop a photo, pick one of the samples, or use the camera. Toggle the outlines, tap a species to see its plants, then ask about the photo in the chat below the result. Light and dark themes, works on a phone.

## How it works

<img src="docs/images/architecture.png" width="100%" alt="Architecture: browser, app container, llama.cpp container on the GPU, model files, and the external services they come from">

Two containers share one GPU. The **app** (FastAPI) serves the page and the API, cuts the masks with SAM and adds the advice. **llm-gpu** (llama.cpp) runs the fine-tuned model. One small adapter switches it between modes: scale 0 lists the weeds, scale 1 answers questions, so both run from a single 5 GB model file.

## Results

| Task | Metric | Score | Photos |
|---|---|---|---|
| Find weeds | species F1 | 0.800 | held-out validation (val_final), 1,159 photos |
| Find weeds | false alarm on weed-free photos | 7.2% (31 of 428) | held-out validation |
| Answer questions | species F1 / yes-no / count | 0.761 / 0.851 / 0.850 | development set, 200 questions |

It names species well but can miss small seedlings, so treat counts as a minimum. Full numbers, per dataset, in [MODEL_CARD.md](MODEL_CARD.md); the question-answering numbers are from [CHANGELOG.md](CHANGELOG.md) (2.3.0).

## Quick start

You need an NVIDIA GPU with 8 GB, Docker with GPU support (WSL2 works), and about 7 GB of disk.

```bash
git clone https://github.com/TahnoonAlmazrouei/weed-vlm-service.git && cd weed-vlm-service
hf auth login                      # after your model access request is approved
bash scripts/download_models.sh    # fetches the model files and checks their sha256
docker compose --profile gpu up -d
```

Open **http://localhost:8000/ui**. No GPU? `--profile cpu` works, slowly. First time, or something fails? See [docs/SETUP.md](docs/SETUP.md) for the one-time setup (NVIDIA toolkit, container registry login) and troubleshooting.

## API

```bash
curl -F "image=@field.jpg" http://localhost:8000/describe
curl -X POST http://localhost:8000/ask -H "Content-Type: application/json" \
     -d '{"photo_id": "...", "question": "How many goosegrass?"}'
```

Interactive reference at `/docs`. The integration guide is in [docs/INTEGRATION.md](docs/INTEGRATION.md).

## Model access

Model weights are private. To request access, contact me through my [GitHub profile](https://github.com/TahnoonAlmazrouei). The weights are for noncommercial use (CC BY-NC 4.0), because the training data is.

## Training

Qwen3-VL-8B, fine-tuned with QLoRA on a weed benchmark we built by combining three public datasets (2SeasonWeedDet8, CropAndWeed, WeedVision14).

- **Our own growth-stage labels.** None of the source datasets had them, so the team labelled and reviewed every plant by hand.
- **One model, three jobs.** It names each weed's species, growth stage and location, and a second adapter lets the same model answer questions about the photo.
- **From 25% to 83%.** Fine-tuning raised species F1 from 25% for the untrained model to 83%.

## Credits and licence

- **Code:** Apache 2.0, see [LICENSE](LICENSE). **Weights:** CC BY-NC 4.0.
- **Training data:** 2SeasonWeedDet8 (Yuzhen Lu, Michigan State University, CC BY-NC 4.0), CropAndWeed (no images in this repo), WeedVision14.
- **Photos in this README:** listed with their sources in [docs/PHOTOS.md](docs/PHOTOS.md).
- **Built with** Qwen3-VL, llama.cpp, SAM 2.1 and FastAPI.
