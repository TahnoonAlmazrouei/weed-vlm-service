"""photo bytes -> answer, schema v2 (service 2.0.0): numbered plants + per-species summary + debug."""

import base64
import io
import time
from collections import Counter

import numpy as np
from PIL import Image

from . import SCHEMA_VERSION, rle
from .boxes import to_int_pixels, to_pixels
from .llm import Answer
from .model_io import STAGES, load_upright, model_jpeg
from .parser import MAX_PER_SPECIES, parse
from .species import display_names

LIMITS_WARNING = (
    "The model finds fewer than half of the weed plants (plant recall 45% on 1,159 held-out validation photos) and "
    "often misses tiny seedlings; on weed-free held-out photos it reported a weed on 7%. Counts are a lower bound."
)
IMPACT_WARNING_DRAFT = ("Impact texts are drafts written from the cited sources; they still need the author's review "
                        "and are not checked by an agronomist.")
IMPACT_WARNING_CHECKED = "Impact texts are sourced and reviewed by the author, not by an agronomist."
MASKS_OFF_WARNING = "Masks are disabled on this server (SAM_ENABLED=0)."
MASK_MODES = ("rle", "png", "none")
STAGE_ORDER = {"Flowering_Seeding": 2, "Vegetative": 1, "Uncertain": 0}  # most advanced first
NO_WEEDS_TEXT = "No weeds found."
DROP_WORDS = {"not_object": "not an object", "unknown_species": "unknown species name", "bad_box": "unreadable box",
              "empty_box": "empty box", "duplicate": "duplicate plant", "over_cap": "beyond 10 plants of a species"}


def _png(mask):
    buf = io.BytesIO()
    Image.fromarray(mask.astype(np.uint8) * 255).save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def most_advanced(stages):
    return max(stages, key=lambda s: STAGE_ORDER[s])


def species_summary(plants: list, impact) -> list:
    """Per species, in order of first plant: count, count per stage, most advanced stage, impact at that stage."""
    out = {}
    for p in plants:
        out.setdefault(p["species"], []).append(p)
    rows = []
    for name, ps in out.items():
        stages = Counter(p["stage"] for p in ps)
        top = most_advanced(stages)
        rows.append({"species": name, "scientific_name": ps[0]["scientific_name"], "count": len(ps),
                     "count_by_stage": {s: stages.get(s, 0) for s in STAGES}, "most_advanced_stage": top,
                     "plant_numbers": [p["number"] for p in ps], "impact": impact.lookup(name, top)})
    return rows


def summary(plants: list, rows: list) -> dict:
    if not plants:
        return {"weeds_found": False, "plant_count": 0, "species_count": 0, "text": NO_WEEDS_TEXT}
    names = display_names()
    parts = ", ".join(f"{r['count']} {names[r['species']]}" for r in rows)
    n, k = len(plants), len(rows)
    return {"weeds_found": True, "plant_count": n, "species_count": k,
            "text": f"{n} weed plant{'s' * (n != 1)} of {k} species found: {parts}."}


def impact_warning(rows: list):
    statuses = {r["impact"]["impact_status"] for r in rows if r["impact"]}
    if not statuses:
        return None
    return IMPACT_WARNING_DRAFT if "needs_check" in statuses else IMPACT_WARNING_CHECKED


def analyze(data: bytes, llm, sam, impact, model_version: str, return_mask: str = "rle",
            masks_off_warning: str = MASKS_OFF_WARNING, extras: dict | None = None):
    """Schema v2 answer. If `extras` is a dict it also receives the upright PIL photo ("image"), the model-size boolean
    masks by plant number ("masks") and the model-size RGB image ("model_rgb"), for /describe."""
    if return_mask not in MASK_MODES:
        raise ValueError(f"return_mask must be one of {MASK_MODES}")
    t0 = time.perf_counter()
    image, exif_rotated = load_upright(data)
    W, H = image.size
    jpeg, (tw, th) = model_jpeg(image)
    tv = time.perf_counter()
    ans = llm.answer(jpeg)
    if isinstance(ans, str):  # a client that returns plain text
        ans = Answer(ans)
    vlm_ms = (time.perf_counter() - tv) * 1000
    parsed = parse(ans.text)

    warnings = [LIMITS_WARNING]
    if ans.cut_off:
        warnings.append(f"The model answer was cut off at the token limit (it kept repeating plants); the "
                        f"{len(parsed['plants'])} complete plants before the cut are kept.")
    if not parsed["list_found"]:
        warnings.append("The model answer was not a readable JSON list; no plants returned.")
    if parsed["dropped"]:
        codes = Counter(d["code"] for d in parsed["dropped"])
        warnings.append(f"{len(parsed['dropped'])} object(s) in the model answer were dropped (see debug.dropped): "
                        + ", ".join(f"{n} {DROP_WORDS[c]}" for c, n in codes.most_common()) + ".")

    plants = []
    for n, p in enumerate(parsed["plants"], 1):
        plants.append({"number": n, "species": p["species"], "scientific_name": impact.scientific_name(p["species"]),
                       "stage": p["stage"], "box_xyxy": to_int_pixels(p["box"], W, H), "box_0_1000": p["box"],
                       "mask_area_px": None, "mask": None})

    sam_ms = 0.0
    small = None
    if extras is not None:
        extras.update(image=image, masks={}, model_rgb=None)
    if sam is not None and plants:
        ts = time.perf_counter()
        small = np.asarray(Image.open(io.BytesIO(jpeg)).convert("RGB"))  # the exact pixels the model saw
        masks = sam.masks(small, [to_pixels(p["box_0_1000"], tw, th) for p in plants])
        if extras is not None:
            extras.update(masks={p["number"]: m for p, m in zip(plants, masks, strict=True)}, model_rgb=small)
        for p, m in zip(plants, masks, strict=True):
            up = Image.fromarray(m.astype(np.uint8) * 255).resize((W, H), Image.Resampling.NEAREST)
            full = np.asarray(up) > 0
            p["mask_area_px"] = int(full.sum())
            if return_mask == "rle":
                p["mask"] = {"format": "rle", **rle.encode(full)}
            elif return_mask == "png":
                p["mask"] = {"format": "png", "data": _png(full)}
        sam_ms = (time.perf_counter() - ts) * 1000
    elif sam is None and plants:
        warnings.append(masks_off_warning)

    rows = species_summary(plants, impact)
    w = impact_warning(rows)
    if w:
        warnings.append(w)
    return {
        "schema_version": SCHEMA_VERSION,
        "model_version": model_version,
        "image": {"width": W, "height": H, "exif_rotated": exif_rotated},
        "plants": plants,
        "species_summary": rows,
        "summary": summary(plants, rows),
        "warnings": warnings,
        "debug": {"answer_complete": parsed["list_closed"], "cut_off": ans.cut_off, "new_tokens": ans.new_tokens,
                  "model_objects": parsed["model_objects"], "plants_kept": len(plants),
                  "max_plants_per_species": MAX_PER_SPECIES, "dropped": parsed["dropped"], "notes": parsed["notes"],
                  "raw_answer": ans.text},
        "timings_ms": {"vlm": round(vlm_ms, 1), "sam": round(sam_ms, 1),
                       "total": round((time.perf_counter() - t0) * 1000, 1)},
    }
