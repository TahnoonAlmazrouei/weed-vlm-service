# Changelog

All notable changes to this service. The answer format is versioned separately (`schema_version`).

## [2.2.0] - unreleased (2026-11-28)

New web page at `/ui`; the API (`/analyze`, `/describe`, `/ask`), the answers and the model files are the same as 2.1.0.

- One page for Analyze and Ask: a welcome screen with a drop zone (drag and drop, choose a file, "Use camera" on a phone, "Webcam" on a desktop) and 3 sample photos to try with one click; a progress state with a scanning line and step text ("Finding plants", "Drawing outlines", "Writing advice"), elapsed time after 8 s and Cancel; the result with the outlines fading in plant by plant, a legend chip per species that highlights it on hover or tap, a "Show outlines" toggle, the summary and cited advice, and the JSON under "Details (JSON)".
- Ask in chat style under the result: 6 suggested questions built from the result, a typing indicator, Enter sends. Each answer switches the photo to that answer's plants (masks drawn in the browser from the `/ask` RLE masks); "Show all" goes back. When `disagreement` is true, a note says "Checked against the detector: <fact>".
- Weed-free photos get a "No weeds found" state; Ask still works. Errors (service down, timeout after 330 s, unreadable file, too large, model server not ready) show a message and a Try again button.
- Light and dark mode (follows the system, with a toggle), respects reduced motion, works from 360 px phone width, keyboard and screen-reader labels, `aria-live` answers. Plain HTML/CSS/JS, no build step and no external resources.
- `GET /static/...` serves the page's sample photos (`app/static/samples/`, sources in the README) and icon.
- Footer: "About this model" and "API reference" links and one muted line ("Runs on your own computer. Photos never leave it."); the service version and model names are shown only under "About this model".
- Sample 3 is now a 2SeasonWeed photo (`20220825_iPhoneSE_YL_8.jpg`, 3 Waterhemp) instead of a CropAndWeed photo (`vwg-0506-0006.jpg`), whose terms do not allow sharing. All 3 samples are 2SeasonWeedDet8 (CC BY-NC 4.0).
- README: showcase screenshots at the top (`docs/images/hero.png`, `hero_single.png`, `ask.png`, `phone.png`) of 3 val_select 2SeasonWeed photos whose species and boxes match the gold labels, with captions and photo credits.

## [2.1.0] - unreleased (2026-11-28)

Same `/analyze` and `/describe` answers as 2.0.1 (`schema_version` "2"); new `POST /ask`. The model files change.

- llama-server loads one base (`qwen3vl8b-nf4base-Q4_K_M.gguf`: the Qwen3-VL-8B base as the QLoRA training saw it, NF4 then dequantized, Q4_K_M) and two LoRAs, chosen per request: id 0 = v5 (`weed_vlm_v5-lora.gguf`; JSON, boxes, masks), id 1 = ask pilot (`weed_vlm_ask_pilot-lora.gguf`; sentences only, never JSON). The projector `weed_vlm_v2-mmproj-F16.gguf` is unchanged. On val_select_300 the base + v5 LoRA gave plant F1 0.573 and species F1 0.833 (2.0.1 merged model: 0.575 and 0.836) and 0/104 weed-free false alarms (2.0.1: 4/104); 1.4 s per photo, 6.9 GB GPU memory.
- `/describe` also returns `photo_id` (first 16 hex digits of the photo's SHA-256) and keeps the photo's plants and masks in memory (last `ASK_CACHE_PHOTOS`=100 photos).
- `POST /ask {photo_id, question}`: the ask LoRA's sentence, the question type (describe, species, count, yes/no, stage, locate) and the masks of the plants the question or answer is about (all plants for describe questions). If the sentence disagrees with the cached plants on species or count, `answer` is the plants' fact, `disagreement` is true and the sentence stays in `model_answer`. Ask LoRA on val_select_text_200 (laptop, Q4_K_M; accepted): species F1 0.735, yes/no 0.866, count 0.875 (pod bf16: 0.776, 0.851, 0.850; the gap is Q4_K_M quantization).
- New settings: `LLM_LORAS` (LoRA files in `--lora` order; empty = one merged model, no `/ask`), `ASK_CACHE_PHOTOS`.
- 2.0.1 stays runnable: tag `v2.0.1`, image `weed-vlm-service:2.0.1`, model `weed_vlm_v2-Q4_K_M.gguf` (README, "Switch back").

## [2.0.1] - 2026-11-15

Documentation and warning text only; same model, code paths, settings and answer format (`schema_version` "2").

- Headline accuracy is now the held-out `val_final` set (1,159 photos, scored once with the released 2.0.0): plant F1 0.512, plant recall 45%, species F1 0.800, 7.2% false alarms on weed-free photos; by source and on mixed-species photos in MODEL_CARD.md. The `val_select_300` numbers stay next to them as the development set.
- The always-present limits warning (`/analyze`, `/describe`) and the `/ui` "About this model" text quote the held-out numbers (recall 45%, weed on 7% of weed-free photos) instead of the development ones (52%, 3%).

## [2.0.0] - 2026-11-15

Breaking: new model and answer format (`schema_version` "2").

- Model `weed_vlm_v2-Q4_K_M` (Qwen3-VL-8B fine-tune, one box per plant, answers `[]` on weed-free photos). Prompt = the v2 training prompt ("... bounding box of each plant"); 1,024 new tokens.
- `/analyze`: numbered `plants` (number, species, scientific name, stage, box, mask, mask area), `species_summary` (count, count per stage, most advanced stage, impact text and source for that stage), `summary` ("No weeds found." when empty), `debug` (dropped objects with reasons, raw answer). Schema: `docs/contract_v2.schema.json`.
- Rescue parser: keeps every complete plant of an answer that never closes, drops duplicates (IoU >= 0.9), max 10 per species, taxonomy checks, box clipping. A cut-off answer is no longer a 502.
- Impact texts from `app/data/impact_table_v2.csv` (`impact_text`; drafts, reported as `needs_check`). `impact_table.csv` is unchanged.
- `/describe` and `/ui`: one paragraph per species with v1's opening and stage sentences (plural and per stage group for several plants), then the impact text and source; overlay with numbered boxes; plant check per plant.
- New overlay colours (`app/data/species_colors.csv`): the 8 CropAndWeed species were near-identical pastels in the training colour table; now distinct author-chosen colours (as is Waterhemp), the other 11 picked for the largest smallest CIEDE2000 distance (no greens or browns; smallest pair 10.3, co-occurring pairs at least 11.0). Each mask also gets a thin dark outline.
- llama-server runs with `--cache-ram 0` (fixes out-of-memory kills after ~80 photos on 8 GB-RAM machines).
- Optional, off by default: DRY sampler (`LLM_DRY=1`), mask clean-up (`SAM_CLEANUP=1`); neither passed its validation rule. New dependency: scipy.

## [1.1.0] - 2026-11-07

Same model and same `/analyze` fields (contract v1, `schema_version` "1"); two values change (see Changed). Includes the onboarding fixes planned as 1.0.1, which was never released.

Added
- `POST /describe`: one photo in; a `text` with one paragraph per species from a fixed template (display name, growth stage, the impact sentence for that species and stage, its source; no model-written text), a colour `legend`, an overlay PNG (species-coloured mask, box and display name; longest side at most 1280 px) and the `warnings`. `?include=analysis` also returns the full `/analyze` answer without a second model call.
- `GET /ui`: a single web page to try the service: choose, drop or take a photo (phone camera, or webcam on localhost), then see the marked-up picture next to the colour legend and the text, the warnings in small grey type, and a "Show details (JSON)" view.
- Plant check in `/describe` and `/ui`: a detection is hidden when fewer than 5% of its mask pixels are clearly green (Excess Green 2G-R-B > 20); if all are hidden the text says no known weed species was found. Chosen on validation data: hides 8 of 1,376 correct validation detections (0.58%), cleared 10 of 14 real no-plant photos and 5 of 8 synthetic non-plant images. `/analyze` is not filtered. `?include=analysis` also returns the per-detection `plant_check`.
- `app/data/species_colors.csv`: one fixed colour per species (the training colour table) and a friendly display name, used only by `/describe` and `/ui`.

Changed
- All 60 impact sentences were reviewed by the author: table status `REVIEWED_BY_AUTHOR`, reported as `impact_status: "checked"` (contract v1 value); the warning now reads "Impact sentences are sourced and reviewed by the author, not by an agronomist." Spelling "Morning glory" fixed in three sentences.
- `/ui` no longer shows the warnings under the text; an "About this model" link at the bottom shows the two limitations. The JSON answers still contain `warnings`.

Fixed
- The app no longer crashes when model files are missing: it starts, logs "SERVICE NOT READY" with the missing files and the fix, and `/health` returns `status: "degraded"` with a new `problems` list (also for an unreachable or still-loading model server).
- The app container is "healthy" only when `/health` says `ok` (checked every 15 s), so `docker compose ps` shows the problem.
- When SAM failed to load, answers warn "SAM did not load" instead of "SAM_ENABLED=0".

Docs
- README rewritten for first-time users: before you start (Docker, NVIDIA Container Toolkit, `docker login ghcr.io` with a classic `read:packages` token, `hf` install and login with a Read token, `Sgp26-winners` membership), run, use, stop, troubleshooting. The full JSON example, speeds and options moved to `docs/INTEGRATION.md`, which now also documents `/describe` and `/ui`.

## [1.0.0] - 2026-11-07

First release.

- `POST /analyze`: photo in; for each weed species found (20 species), its growth stage (Vegetative / Flowering_Seeding / Uncertain), a box around its largest plant, a SAM 2.1 tiny mask (RLE, PNG or none) and a sourced impact sentence.
- Contract v1 (`docs/contract_v1.schema.json`); `GET /health`, `/version`, `/species`, `/docs`.
- Model: `weed_vlm_v1-Q4_K_M` (Qwen3-VL-4B-Instruct fine-tune, 4-bit GGUF, 2.5 GB). Optional `weed_vlm_v1-Q8_0` (4.3 GB).
- Two containers: the official llama.cpp server (pinned build b12169; `gpu` and `cpu` compose profiles) and this app (amd64).
- Photos are rotated upright from EXIF; boxes and masks are in the upright frame (`image.exif_rotated`).
- Known limitations: the model never answers "no weeds" (it reported a weed on every one of 300 weed-free test photos); weak on CropAndWeed seedling species; impact sentences not yet expert-checked (`impact_status: "needs_check"`). See MODEL_CARD.md.
