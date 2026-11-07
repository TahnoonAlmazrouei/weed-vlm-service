---
base_model: Qwen/Qwen3-VL-4B-Instruct
tags:
  - gguf
  - llama.cpp
  - vision-language
  - agriculture
  - weeds
pipeline_tag: image-text-to-text
---

# weed_vlm_v1 (Qwen3-VL-4B weed finder)

A fine-tune of [Qwen/Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct) (revision `ebb281ec`) that reads a field photo and answers, for each of **20 weed species** present: the species, its **growth stage** (Vegetative / Flowering_Seeding / Uncertain) and a **box (0-1000)** around its largest plant. It is served by the [weed-vlm-service](https://github.com/TahnoonAlmazrouei/weed-vlm-service) (llama.cpp server + SAM 2.1 tiny masks + impact sentences).

**Status: research prototype, private.** License: not decided yet (the base model is Apache-2.0; the training datasets have their own terms). Do not redistribute.

## Files

Repo: `Sgp26-winners/weed-vlm-qwen3vl4b` (private; access through membership of the `Sgp26-winners` organisation).

| File | Size | sha256 | Use |
|---|---|---|---|
| `weed_vlm_v1-Q4_K_M.gguf` | 2.5 GB | `bf9283b5bb61...` | **Shipped model (v1.0.0)** |
| `mmproj-weed_vlm_v1-F16.gguf` | 0.84 GB | `c8ad3bb8db6f...` | Vision projector, needed with any of the GGUFs |
| `weed_vlm_v1-Q8_0.gguf` | 4.3 GB | `a5ee376d693d...` | Optional, slightly closer to the original |
| `SHA256SUMS` | | | Full hashes |

Made with llama.cpp b12169 (`convert_hf_to_gguf.py`, `llama-quantize`) from the LoRA merged into the bf16 base. Run with `llama-server -m weed_vlm_v1-Q4_K_M.gguf --mmproj mmproj-weed_vlm_v1-F16.gguf --jinja --image-min-tokens 64 --image-max-tokens 600`, temperature 0, and the exact prompt below.

## How to prompt it

Image first, then a newline and this text, no system message, greedy decoding, up to 512 new tokens. The image must be resized like training: longest side 784 px, short side a multiple of 28 (LANCZOS). The service does this for you.

```
Find the weeds in this photo. For each weed species, give the species, growth stage (Vegetative, Flowering_Seeding or Uncertain) and bounding box of its largest plant.
```

Answer format: `[{"species": "Waterhemp", "stage": "Vegetative", "box": [273, 371, 654, 661]}]`.

Species: MorningGlory, Goosegrass, Creeping thistle, Small geranium, German chamomile, Ragweed, Thorn apple, Waterhemp, SpottedSpurge, Carpetweed, White goosefoot, Hybrid goosefoot, Cockspur grass, Red-root amaranth, Benghal Dayflower, Burclover, Rice_Sedge, Common_Mallow, Congress_Grass, Horse_Purslane.

## Training data

- Photos from three public datasets merged into 20 classes: **2SeasonWeed** (6 species), **WeedVision14** (single-species photos, 6 species) and **CropAndWeed** (`ave-` and `vwg-` photos, 8 species).
- Splits: 5,759 training photos (+6,322 single-plant cutouts), 1,465 validation photos, 1,841 internal test photos. The test split was used once, with a frozen configuration.
- **Boxes** come from the datasets' segmentation masks: the largest connected plant of each species (15 px dilation), padded.
- **Growth stages are machine labels**, not human labels: produced by qwen2.5vl:7b with a fixed prompt (weed-growth-stage v1.2; flowers first; crops under 64 px -> Uncertain). Stage accuracy below is agreement with these labels.

Training: QLoRA (4-bit NF4 base, LoRA r=16, alpha=32 on all attention and MLP projections of the language model), LLaMA-Factory 0.9.4, template `qwen3_vl_nothink`, best checkpoint at step 1512 chosen on validation.

## Results

Species metrics treat each photo as a set of species. *Joint* = species found **and** stage correct, over all labelled weeds. *Box IoU* is for correctly found species.

**Validation (1,465 photos), original fine-tuned model (4-bit QLoRA, before GGUF):**

| | Species macro F1 | Stage accuracy | Joint | Box IoU |
|---|---|---|---|---|
| Fine-tuned | 82.9% | 84.6% | 72.1% | 0.706 |
| Untrained Qwen3-VL-4B | 24.6% | 51.4% | 18.7% | 0.497 |

**GGUF accuracy gate (300 validation photos, seed 48), against the original on the same photos:**

| | Joint | Valid JSON | Box IoU | s/photo (RTX 5060 Laptop) |
|---|---|---|---|---|
| Original | 70.7% | 100% | 0.683 | |
| **Q4_K_M** | 69.5% | 100% | 0.687 | 1.13 |
| Q8_0 | 70.4% | 100% | 0.698 | 1.18 |

**Internal test (1,841 photos, used once), original fine-tuned model:**

| | Species macro F1 | Species micro F1 | Stage accuracy | Joint | Box IoU | Valid JSON |
|---|---|---|---|---|---|---|
| Fine-tuned | 68.6% | 82.1% | 86.4% | 69.9% | 0.707 | 99.8% |
| Untrained | 32.0% | 42.4% | 57.6% | 22.7% | 0.550 | 94.0% |

By source on test (fine-tuned, joint): WeedVision14 88.0% (932 photos), 2SeasonWeed 71.9% (325), CropAndWeed `vwg-` 44.5% (564), CropAndWeed `ave-` 30.0% (20).

**Masks (SAM 2.1 tiny, off the shelf, test):** mean mask IoU 0.81 with the true boxes and 0.65 with the model's boxes; about 86% of masks from model boxes land on the right species.

## Limitations

- **It never says "no weeds".** On 300 test photos containing none of the 20 species, it reported at least one weed on all 300 (mostly White goosefoot and Small geranium). Do not use it to decide that a field is clean.
- **Weak on CropAndWeed seedling species.** Test species F1: Red-root amaranth 14%, Cockspur grass 33%, Hybrid goosefoot 40%, Thorn apple 49%, Small geranium 52%, White goosefoot 61%. Species macro F1 drops from 82.9% (val) to 68.6% (test) mainly here.
- **Only 20 species.** Other weeds and crops are either ignored or forced into one of the 20 names.
- **One box per species**, around the largest plant only; other plants of the same species are not reported.
- **Stage labels are machine-made**; for 7 species the test stage mix differs from validation by more than 10 points (Burclover, Small geranium, Red-root amaranth, German chamomile, Creeping thistle, White goosefoot, SpottedSpurge), so their per-species stage numbers are not comparable.
- **Photo conditions:** trained on dataset photos taken as stored (no EXIF rotation). The service rotates phone photos upright, a frame the model saw less often.
- **Impact sentences** (in the service, not this model) are sourced and reviewed by the author, not by an agronomist.

## Plant check (service, from v1.1.0)

Because the model names a weed even on photos without plants (it did so on all 14 of the author's own no-plant photos: cars, coffee, screens, sky, sand...), the service's `/describe` and `/ui` hide a detection when fewer than **5%** of its SAM mask pixels are clearly green (Excess Green **2G-R-B > 20**, raw RGB of the model's 784-px input). No minimum mask size: correct weeds can cover as little as 0.03% of a photo. Chosen on **validation data only** (1,376 correct-species validation detections), plus 14 real no-plant photos and 8 synthetic non-plant images that produced a detection:

| Green threshold T | Min green share Y | Correct val weeds hidden (of 1,376) | Real no-plant photos cleared (of 14) | Synthetic non-plant cleared (of 8) |
|---|---|---|---|---|
| 10 | 10% | 7 (0.51%) | 5 | 5 |
| 20 | 3% | 7 (0.51%) | 9 | 5 |
| **20** | **5%** | **8 (0.58%)** | **10** | **5** |
| 20 | 7% | 13 (0.94%) | 12 | 5 |
| 20 | 10% | 20 (1.45%) | 12 | 5 |
| 30 | 5% | 18 (1.31%) | 12 | 5 |

Of the 8 validation detections it hides, 4 had masks that missed the plant anyway (mask IoU 0.00-0.02). It does not catch green non-plant objects or weed-free crop fields. `/analyze` is not filtered.
