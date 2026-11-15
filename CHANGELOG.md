# Changelog

All notable changes to this service. The answer format is versioned separately (`schema_version`).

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
