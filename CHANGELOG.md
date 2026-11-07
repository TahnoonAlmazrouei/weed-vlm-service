# Changelog

All notable changes to this service. The answer format is versioned separately (`schema_version`).

## [1.0.0] - 2026-11-07

First release.

- `POST /analyze`: photo in; for each weed species found (20 species), its growth stage (Vegetative / Flowering_Seeding / Uncertain), a box around its largest plant, a SAM 2.1 tiny mask (RLE, PNG or none) and a sourced impact sentence.
- Contract v1 (`docs/contract_v1.schema.json`); `GET /health`, `/version`, `/species`, `/docs`.
- Model: `weed_vlm_v1-Q4_K_M` (Qwen3-VL-4B-Instruct fine-tune, 4-bit GGUF, 2.5 GB). Optional `weed_vlm_v1-Q8_0` (4.3 GB).
- Two containers: the official llama.cpp server (pinned build b12169; `gpu` and `cpu` compose profiles) and this app (amd64).
- Photos are rotated upright from EXIF; boxes and masks are in the upright frame (`image.exif_rotated`).
- Known limitations: the model never answers "no weeds" (it reported a weed on every one of 300 weed-free test photos); weak on CropAndWeed seedling species; impact sentences not yet expert-checked (`impact_status: "needs_check"`). See MODEL_CARD.md.
