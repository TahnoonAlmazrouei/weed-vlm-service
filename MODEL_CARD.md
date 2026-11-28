---
base_model: Qwen/Qwen3-VL-8B-Instruct
tags:
  - gguf
  - llama.cpp
  - vision-language
  - agriculture
  - weeds
pipeline_tag: image-text-to-text
---

# weed_vlm_v2 (Qwen3-VL-8B weed finder, one box per plant)

A fine-tune of [Qwen/Qwen3-VL-8B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct) (revision `0c351dd0`) that reads a field photo and lists **every weed plant** it sees of **20 species**: the species, its **growth stage** (Vegetative / Flowering_Seeding / Uncertain) and a **box (0-1000)** per plant, at most 10 plants per species. On a weed-free photo it answers `[]`. It is served by the [weed-vlm-service](https://github.com/TahnoonAlmazrouei/weed-vlm-service) 2.x (llama.cpp server + rescue parser + SAM 2.1 tiny masks + impact texts).

v1 (`weed_vlm_v1`, Qwen3-VL-4B, one box per species, service 1.x) is unchanged and stays available with release 1.1.0.

**Status: research prototype, private.** Weights licence: CC BY-NC 4.0 (the base model is Apache-2.0; the training datasets have their own terms). Do not redistribute.

## Files

Repo: `Sgp26-winners/weed-vlm-qwen3vl4b` (private; access through membership of the `Sgp26-winners` organisation), next to v1's files. The v2 Q8_0 and the full-precision files are not in this repo.

| File | Size | sha256 | Use |
|---|---|---|---|
| `weed_vlm_v2-Q4_K_M.gguf` | 5.03 GB | `b8669eb4a3df...` | **Shipped model (service 2.0.x)**, fits an 8 GB GPU |
| `weed_vlm_v2-mmproj-F16.gguf` | 1.16 GB | `73534bd373bd...` | Vision projector for v2 (v1 has its own) |
| `SHA256SUMS` | | | Full hashes |

Made with llama.cpp b12169 (`convert_hf_to_gguf.py`, `llama-quantize`) from checkpoint-3108 merged into the **dequantized NF4 base** that training used (a merge into the original bf16 weights gave a different model: plant F1 0.530). Run with `llama-server -m weed_vlm_v2-Q4_K_M.gguf --mmproj weed_vlm_v2-mmproj-F16.gguf -c 4096 -np 1 --jinja --image-min-tokens 64 --image-max-tokens 600 -ngl 99 --cache-ram 0`, temperature 0, and the exact prompt below. `--cache-ram 0` matters on machines with 8 GB of RAM: b12169 otherwise keeps up to 8 GB of old prompts in RAM (~90 MB per photo) and was killed by the out-of-memory killer after ~80 photos on the author's laptop.

## How to prompt it

Image first, then a newline and this text, no system message, greedy decoding, up to 1,024 new tokens (normal answers on validation are at most 684 tokens). The image must be resized like training: longest side 784 px, short side a multiple of 28 (LANCZOS). The service does this for you.

```
Find the weeds in this photo. For each weed species, give the species, growth stage (Vegetative, Flowering_Seeding or Uncertain) and bounding box of each plant.
```

Answer format: `[{"species": "Waterhemp", "stage": "Vegetative", "box": [265, 42, 815, 837]}, {"species": "Waterhemp", "stage": "Vegetative", "box": [599, 0, 1000, 548]}]`, largest plant of each species first; `[]` when there are no weeds.

Species: MorningGlory, Goosegrass, Creeping thistle, Small geranium, German chamomile, Ragweed, Thorn apple, Waterhemp, SpottedSpurge, Carpetweed, White goosefoot, Hybrid goosefoot, Cockspur grass, Red-root amaranth, Benghal Dayflower, Burclover, Rice_Sedge, Common_Mallow, Congress_Grass, Horse_Purslane.

## Training data

- Same photos and splits as v1: three public datasets merged into 20 classes, **2SeasonWeed** (iPhoneSE photos), **WeedVision14** (single-species photos) and **CropAndWeed** (`ave-` and `vwg-` photos).
- **One box per plant** (dataset v4/v5): each 15-px-dilated, 8-connected piece of a species' segmentation mask is one plant; plants under 100 px (on the 784-px photo) are dropped, except the largest; at most 10 per species, largest first.
- **Weed-free photos answer `[]`.** In v5, CropAndWeed weed-free training photos were cut to 15% of that group's training photos (304 kept of 2,085).
- 12,432 training examples (6,110 photos + 6,322 single-plant cutouts). Validation is split into `val_select` (1,163 photos, used for every choice) and `val_final` (1,159 photos, held out; scored once with the released service 2.0.0, nothing changed afterwards); the internal test split is untouched.
- **Growth stages are machine labels** (qwen2.5vl:7b, as v1), one stage per species and photo, copied to all its plants.

Training: QLoRA (4-bit NF4 base, LoRA r=16, alpha=32 on all projections of the language model; the vision tower stays frozen in NF4), LLaMA-Factory, template `qwen3_vl_nothink`, learning rate 1e-4, batch 8; checkpoint 3108 (2 epochs) chosen on `val_select`.

## Results

Plants are matched one to one within a species at box IoU >= 0.5 (scorer `tools/vlm_eval_v2/score_multi.py`, strict species names). Species F1 treats each photo as a set of species. Stage accuracy is on correctly found species.

### Held-out validation: val_final (headline numbers)

1,159 photos (731 with weeds, 428 weed-free) that were never used for any choice, scored **once** with the released service 2.0.0 exactly as shipped (docker compose, Q4_K_M, `--cache-ram 0`, 1,024 tokens, rescue parser, DRY off, mask clean-up off) on the author's RTX 5060 Laptop GPU. Next to it, the development set `val_select_300` (300 `val_select` photos, 196 with weeds and 104 weed-free) on which every choice was made, with the same service settings.

| | photos | plant F1 | plant precision | plant recall | species F1 | stage acc | count error (MAE) | weed-free false alarms | cut-off answers |
|---|---|---|---|---|---|---|---|---|---|
| **val_final (held out)** | 1,159 | **0.512** | 0.600 | **0.447** | **0.800** | 0.828 | 0.78 | **31 of 428 (7.2%)** | 13 |
| val_select_300 (development) | 300 | 0.583 | 0.668 | 0.518 | 0.841 | 0.825 | 0.58 | 3 of 104 (2.9%) | 5 |

By source:

| source | val_final photos | plant F1 | plant recall | species F1 | weed-free false alarms | development photos | plant F1 | plant recall | species F1 | weed-free false alarms |
|---|---|---|---|---|---|---|---|---|---|---|
| WeedVision14 (single species) | 368 | **0.678** | 0.611 | 0.989 | - | 105 | 0.680 | 0.656 | 0.990 | - |
| 2SeasonWeed | 156 | **0.731** | 0.692 | 0.926 | 1 of 11 | 48 | 0.686 | 0.674 | 0.800 | 2 of 4 |
| CropAndWeed (`ave-`/`vwg-`) | 635 | **0.261** | 0.214 | 0.320 | 30 of 417 | 147 | 0.408 | 0.314 | 0.518 | 1 of 100 |

Photos with 2 or more gold species (the share of their species the service found):

| gold species found | val_final (64 photos) | development (16 photos) |
|---|---|---|
| all | 9 (14%) | 1 (6%) |
| at least 2, not all | 1 (2%) | 1 (6%) |
| only 1 | 24 (38%) | 9 (56%) |
| none | 30 (47%) | 5 (31%) |

- The drop from development to held-out is almost all CropAndWeed: its plant F1 falls from 0.41 to 0.26 and it gives 30 of the 31 weed-free false alarms. WeedVision14 and 2SeasonWeed hold up.
- Speed on val_final (RTX 5060 Laptop): model 1.40 s mean / 1.19 s median per photo; whole service (with SAM on the CPU) 1.90 s mean.

### Development set: val_select_300 (model and GGUF choices)

The adapter and the merged models ran on an RTX 4090 pod; the last two rows ran on the author's RTX 5060 Laptop GPU (8 GB) with llama.cpp b12169.

| | plant F1 | plant precision | plant recall | species F1 | stage acc | count error (MAE) | weed-free false alarms | cut-off answers |
|---|---|---|---|---|---|---|---|---|
| adapter on the 4-bit base (reference) | 0.586 | 0.730 | 0.489 | 0.846 | 0.877 | 0.67 | 1.0% | 0 |
| merged (dequantized NF4), bf16 | 0.586 | 0.715 | 0.496 | 0.849 | 0.883 | 0.67 | 1.0% | 0 |
| GGUF Q8_0 (pod) | 0.599 | 0.739 | 0.504 | 0.849 | 0.871 | 0.65 | 1.0% | 0 |
| GGUF Q4_K_M (pod) | 0.575 | 0.692 | 0.492 | 0.836 | 0.834 | 0.71 | 3.8% | 5 |
| GGUF Q4_K_M (laptop), strict JSON list | 0.577 | 0.702 | 0.489 | 0.836 | 0.822 | 0.67 | 2.9% | 5 |
| **GGUF Q4_K_M (laptop), service 2.0.0** (rescue parser, 1,024 tokens) | **0.583** | 0.668 | **0.518** | **0.841** | 0.825 | 0.58 | **2.9%** | 5 |

- Q4_K_M is 1.1 points of plant F1 below the adapter on the pod (the merge gate allowed 1 point); it is shipped because it is the level that fits an 8 GB GPU.
- Laptop vs pod (same file, different GPU): 11 of the first 20 answers were byte-identical; the others differed mostly by 1-3 units in a box.
- Speed on the laptop: 1.14 s mean / 0.37 s median per photo for the model (photos 164-300; long answers take up to ~25 s), plus ~1 s for SAM on the CPU.

### Answers that loop

The Q4_K_M sometimes repeats the same plant until the token limit, so its JSON list never closes (5 of 300 on the laptop; the adapter never did). The service handles this without changing the model's answers:

| loop fix (laptop, val_select_300) | plant F1 | species F1 | cut-offs | s/photo |
|---|---|---|---|---|
| none (1,536 tokens, strict JSON list) | 0.577 | 0.836 | 5 | 1.14 |
| rescue parsing: keep every complete plant, drop duplicates (IoU >= 0.9), max 10 per species | 0.583 | 0.841 | 5 | 1.14 |
| rescue + 1,024 tokens (**shipped**) | 0.583 | 0.841 | 5 | shorter on loops |
| rescue + llama.cpp DRY sampler (0.8 / 1.75 / 2 / 4096) + 1,024 tokens | 0.584 | 0.841 | 3 | 0.97 |

DRY is **not** used: it fixed 2 of the 5 loops but changed 31 of the 295 normal answers. Seconds are the mean over the second half of the runs (photos 164-300; the first half of the unfixed run was slowed by the RAM prompt-cache problem above).

## Masks (service, SAM 2.1 tiny)

One mask per numbered plant from its box, on the 784-px photo the model saw. Compared with the per-plant gold masks (the plant's pixels in its dilated piece of the combined_20 masks) on val_select_300:

| prompt boxes | plants | mean mask IoU | median | IoU >= 0.5 |
|---|---|---|---|---|
| gold boxes | 415 | 0.782 | 0.866 | 87.0% |
| the model's boxes (correctly found plants) | 215 | 0.830 | 0.889 | 95.3% |

A cheap clean-up (best of SAM's 3 candidates, mask cut to its box, one plant per pixel, specks removed, small holes filled) was measured and **not** adopted: mean IoU 0.775 (gold boxes) and 0.830 (model boxes), worse on more plants than it helped. It is available with `SAM_CLEANUP=1`. Without it, neighbouring plants' masks can overlap (235,465 pixels claimed by two plants over the 300 photos).

## Limitations

- **Finds fewer than half of the plants.** Plant recall is 45% on val_final (52% on the development set; 49% there without the service's rescue parser); counts are a lower bound (on average 0.3 plants per photo too few).
- **Tiny CropAndWeed seedlings are often missed.** On CropAndWeed photos plant recall is 21% and species F1 32% on val_final (31% and 52% on the development set): the seedling species (Red-root amaranth, White goosefoot, Hybrid goosefoot, Cockspur grass, Thorn apple, Small geranium) are small and look alike.
- **Weed-free photos:** it answered `[]` on 397 of 428 weed-free val_final photos (7.2% false alarms, 30 of them CropAndWeed; 2.9% on the development set). Still check the picture before deciding a field is clean.
- **Looping answers** (see above): rare, handled by the service; on those photos only the plants before the loop are kept.
- **Only 20 species.** Other weeds and crops are either ignored or forced into one of the 20 names.
- **Stage labels are machine-made** and per species: all plants of a species in a photo share the stage the labeller gave.
- **Photo conditions:** trained on dataset photos taken as stored (no EXIF rotation). The service rotates phone photos upright, a frame the model saw less often.
- **Mixed photos:** on val_final photos with 2 or more weed species, the service found all of them on 14% and none on 47%.
- **Where the numbers come from:** every choice was made on `val_select`; `val_final` was scored once with the released 2.0.0, after all choices. The internal test split has not been scored for v2.
- **Impact texts** (in the service, not this model) are drafts written from the cited sources and still need the author's review (`impact_status: "needs_check"`); they are not checked by an agronomist.

## Plant check (service, since v1.1.0)

`/describe` and `/ui` hide a plant when fewer than **5%** of its SAM mask pixels are clearly green (Excess Green **2G-R-B > 20**, raw RGB of the model's 784-px input). Since 2.0.0 the check runs per numbered plant. The thresholds were chosen in 1.1.0 on validation data for v1 (one mask per species): they hid 8 of 1,376 correct validation detections (0.58%) and cleared 10 of 14 real no-plant photos and 5 of 8 synthetic non-plant images. They were not re-chosen for v2. `/analyze` is not filtered.
