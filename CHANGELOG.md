# Changelog

All notable changes to this service. The answer format is versioned separately (`schema_version`).

## [2.3.3] - unreleased (2026-11-30)

Page text only: About lists what the model does well; Webcam renamed to Camera. Model, API and answers same as 2.3.0.

## [2.3.2] - unreleased (2026-11-28)

Web page only; the API, the answers and the model files are the same as 2.3.0.

- The footer's static quote becomes a small animated scene: a soil strip across the page (110 px tall, 90 px on a phone) where a cartoon weed hops left to right and a farmer with a hoe jogs after it (12 s loop). Inline SVG and CSS transforms only; no images, no libraries, works offline.
- Above the strip, a quote fades in word by word and changes every 15 s: Ralph Waldo Emerson (1878), Franklin D. Roosevelt (1937) and Charles E. Kellogg (1938). It is plain text and is not announced by screen readers (`aria-live="off"`).
- The scene follows the page: it runs faster while a photo is analyzed; when weeds are found the farmer catches up and the weed ducks into the soil; when none are found the farmer slows to a stroll and waves. Then the normal loop comes back.
- With reduced motion turned on, the scene stands still and the quote stays fixed. The animation pauses while the footer is off screen.
- The "About this model" and "API reference" links stay.

Web page polish only; the API, the answers and the model files are the same as 2.3.0.

- The result card no longer shows "Details (JSON)". The JSON is still the `/describe` answer (and `/analyze`, `/docs`); only the page stopped showing it.
- Footer: the line "Runs on your own computer. Photos never leave it." is replaced by a quote, "What is a weed? A plant whose virtues have not yet been discovered." (Ralph Waldo Emerson, 1878), in italic with the green accent, readable in light and dark mode and at 360 px. The "About this model" and "API reference" links stay.
- `docker/Dockerfile`: the default `MODEL_VERSION` is now the 2.3.0 model name (`weed_vlm_v2-Q4_K_M + weed_vlm_v5_to_pilot_diff-lora`); it still said `weed_vlm_v2-Q4_K_M` (compose always overrode it, a plain `docker run` did not).

## [2.3.0] - unreleased (2026-11-28)

Fixes the CropAndWeed regression of 2.1.0 and 2.2.0: `/describe` gives the 2.0.1 answers again, and `/ask` stays. The web page, the API and the answer format (`schema_version` "2") are unchanged; only the server set-up and the model files change.

- llama-server loads the 2.0.1 merged v5 model (`weed_vlm_v2-Q4_K_M.gguf`, same file and sha256 as 2.0.1), the same projector (`weed_vlm_v2-mmproj-F16.gguf`) and one difference LoRA, `weed_vlm_v5_to_pilot_diff-lora.gguf` (ask pilot minus v5: A = [A_pilot; A_v5], B = [B_pilot, -B_v5], r 32, alpha 64, F16, 175 MB), with `--lora-init-without-apply`. `/describe` sends this LoRA at scale 0 (= the 2.0.1 model); `/ask` sends scale 1 (= base + ask pilot).
- `app/llm.py` now always sends the LoRA scale in every request and never relies on the server default: llama.cpp b12169 lists the adapter at scale 1.0 after start-up even with `--lora-init-without-apply`. In a test run that left the field out, `/describe` ran on the ask model and returned "No weeds found" on 11 of the 12 demo photos.
- The 2.1.0/2.2.0 files `qwen3vl8b-nf4base-Q4_K_M.gguf`, `weed_vlm_v5-lora.gguf` and `weed_vlm_ask_pilot-lora.gguf` are no longer used (their hashes stay in `scripts/models.sha256` for those tags). `LLM_LORAS` now names the one difference LoRA.
- New tests: `tests/test_demo12_regression.py` (the 12 demo photos of the A4 print set must give the 2.0.1 species and counts; needs a GPU, a running service and `WEED_DEMO_DIR`, skipped otherwise) and a request test that checks the explicit scales (0 for `/describe`, 1 for `/ask`).

Checks (val_select only; val_final and test not used), gates fixed before the run:

| Gate | Result | Rule | Decision |
|---|---|---|---|
| a1 12 demo photos through the 2.3.0 app | 12/12 same species and counts as 2.0.1 | 12/12 (hard gate) | pass |
| a2 `/describe` on val_select_300 | plant F1 0.5767, species F1 0.8359 | 0.5746 / 0.8359 ± 0.002 | accepted by the author (see below) |
| a3 `/describe` by source | species F1 change vs 2.0.1: 2SeasonWeed -0.8, CropAndWeed +0.6, WeedVision14 0.0 points | no source drops more than 2 points | pass |
| b `/ask` on val_select_text_200 | species F1 0.761, yes/no 0.851, count 0.850 | ≥ 0.715 / 0.846 / 0.855 | accepted by the author (see below) |
| c resources (8 GB laptop GPU) | peak GPU memory 7.6 GB (whole card), load to ready 16.9 s, 1.8 s per `/describe` answer, 0.9 s per `/ask` answer | fits the 8 GB card | pass |

Accepted by the author after seeing the results: **a2**, because species F1 is identical to 2.0.1, plant F1 is 0.0021 higher (just over the ±0.002 band, in the better direction) and every source is back to the 2.0.1 numbers; **b**, because count exact 0.850 is one question (of 40) under the rule and equal to the pod pilot reference (0.850), while species F1 (0.761) and yes/no (0.851) pass. Gate a1 stayed a hard gate. Weed-free false alarms on val_select_300: 3/104 (2.0.1: 4/104).

## [2.2.0] - unreleased (2026-11-28)

**Affected by the CropAndWeed regression of 2.1.0 (fixed in 2.3.0):** same model set-up as 2.1.0; the demo photos P02, P03, P07 and P12 return "No weeds found" (2.0.1 found them all).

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

Same `/analyze` and `/describe` answer format as 2.0.1 (`schema_version` "2"); new `POST /ask`. The model files change.

**Affected by a CropAndWeed regression (fixed in 2.3.0).** Serving v5 as a LoRA on the shared base did not give the 2.0.1 answers on CropAndWeed photos. The all-photo gate below hid this because 2SeasonWeed improved. val_select_300 by source, 2.0.1 merged v5 → 2.1.0/2.2.0 base + v5 LoRA (unchanged scorer):

| Source (weedy photos) | Plant F1 | Plant recall | Species F1 | "No weeds" on a weedy photo |
|---|---|---|---|---|
| 2SeasonWeed (44) | 0.671 → 0.707 | 0.616 → 0.686 | 0.796 → 0.804 | 2 → 2 |
| CropAndWeed (47) | 0.406 → 0.356 | 0.320 → 0.256 | 0.524 → 0.427 | 25 → 30 |
| WeedVision14 (105) | 0.683 → 0.683 | 0.612 → 0.618 | 0.981 → 0.991 | 2 → 0 |
| All 300 (196) | 0.575 → 0.573 | 0.492 → 0.482 | 0.836 → 0.833 | 29 → 32 |

On the 12 demo photos of the A4 print set it missed P02 (Hybrid goosefoot), P03 (MorningGlory), P07 and P12 (Thorn apple), and Carpetweed in P01. The web page sent the same file bytes as the API, so the page was not the cause.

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
