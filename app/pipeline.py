"""photo bytes -> contract v1 answer."""

import base64
import io
import time

import numpy as np
from PIL import Image

from . import SCHEMA_VERSION, rle
from .boxes import to_int_pixels, to_pixels
from .model_io import SPECIES, load_upright, model_jpeg
from .parser import parse
from .plant_check import check as plant_check

NO_WEEDS_WARNING = (
    "The model never answers 'no weeds': on 300 weed-free internal test photos it reported at least one "
    "weed on every photo. Treat detections on clean fields with caution."
)
IMPACT_WARNING = "Impact sentences are sourced and reviewed by the author, not by an agronomist."
MASK_MODES = ("rle", "png", "none")


def _png(mask):
    buf = io.BytesIO()
    Image.fromarray(mask.astype(np.uint8) * 255).save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


MASKS_OFF_WARNING = "Masks are disabled on this server (SAM_ENABLED=0)."


def analyze(data: bytes, llm, sam, impact, model_version: str, return_mask: str = "rle",
            masks_off_warning: str = MASKS_OFF_WARNING, extras: dict | None = None):
    """Contract v1 answer. If `extras` is a dict, it also receives the upright PIL photo ("image"), the model-size
    boolean masks by species ("masks") and the plant check by species ("plant_check"), for /describe; the answer
    itself is unchanged."""
    if return_mask not in MASK_MODES:
        raise ValueError(f"return_mask must be one of {MASK_MODES}")
    t0 = time.perf_counter()
    image, exif_rotated = load_upright(data)
    W, H = image.size
    if extras is not None:
        extras.update(image=image, masks={}, plant_check={})
    jpeg, (tw, th) = model_jpeg(image)
    tv = time.perf_counter()
    raw = llm.answer(jpeg)
    vlm_ms = (time.perf_counter() - tv) * 1000
    parsed = parse(raw, SPECIES)
    warnings = [NO_WEEDS_WARNING]
    if not parsed["json_list"]:
        warnings.append("The model answer was not a JSON list; no detections returned.")
    elif parsed["issues"]:
        warnings.append("The model answer had format issues: " + "; ".join(parsed["issues"][:5]))

    detections, seen = [], set()
    for obj in parsed["objects"]:
        if not obj["name_allowed"]:
            warnings.append(f"Ignored unknown species name from the model: {obj['species']!r}")
            continue
        if obj["species"] in seen:  # first occurrence wins, as in scoring
            warnings.append(f"Ignored a repeated {obj['species']} detection")
            continue
        seen.add(obj["species"])
        stage = obj["stage"] if obj["stage"] in ("Vegetative", "Flowering_Seeding", "Uncertain") else None
        box = [int(v) if float(v).is_integer() else float(v) for v in obj["box"]] if obj["box_valid"] else None
        detections.append(dict(species=obj["species"], stage=stage, box_0_1000=box,
                               box_xyxy=to_int_pixels(box, W, H) if box else None,
                               mask=None, mask_area_px=None,
                               impact=impact.lookup(obj["species"], stage) if stage else None))

    sam_ms = 0.0
    with_box = [d for d in detections if d["box_0_1000"]]
    if sam is not None and with_box:
        ts = time.perf_counter()
        small = np.asarray(Image.open(io.BytesIO(jpeg)).convert("RGB"))  # the exact pixels the model saw
        masks = sam.masks(small, [to_pixels(d["box_0_1000"], tw, th) for d in with_box])
        if extras is not None:
            extras["masks"] = {d["species"]: m for d, m in zip(with_box, masks, strict=True)}
            extras["plant_check"] = {d["species"]: plant_check(small, m) for d, m in zip(with_box, masks, strict=True)}
        for d, m in zip(with_box, masks, strict=True):
            up = Image.fromarray(m.astype(np.uint8) * 255).resize((W, H), Image.Resampling.NEAREST)
            full = np.asarray(up) > 0
            d["mask_area_px"] = int(full.sum())
            if return_mask == "rle":
                d["mask"] = {"format": "rle", **rle.encode(full)}
            elif return_mask == "png":
                d["mask"] = {"format": "png", "data": _png(full)}
        sam_ms = (time.perf_counter() - ts) * 1000
    elif sam is None and with_box:
        warnings.append(masks_off_warning)
    if any(d["impact"] for d in detections):
        warnings.append(IMPACT_WARNING)
    return {
        "schema_version": SCHEMA_VERSION,
        "model_version": model_version,
        "image": {"width": W, "height": H, "exif_rotated": exif_rotated},
        "detections": detections,
        "warnings": warnings,
        "timings_ms": {"vlm": round(vlm_ms, 1), "sam": round(sam_ms, 1),
                       "total": round((time.perf_counter() - t0) * 1000, 1)},
    }
