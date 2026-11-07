"""POST /describe: a fixed-template paragraph per species, a colour legend and an overlay picture.
No model-generated text: the fixed sentences are in this file; every impact sentence and its publisher come only from
app/data/impact_table.csv. Colours: app/data/species_colors.csv = SGP data/combined_20/classes_20.csv
(sha256 e69f847e7b2fe5ec...), the file used by SGP tools/vlm_eval/render_overlay.py; display_name was added for this
service and is used only by /describe, its overlay labels and /ui (never by /analyze)."""

import base64
import csv
import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .model_io import SPECIES

SPECIES_CSV = Path(__file__).resolve().parent / "data" / "species_colors.csv"
OVERLAY_MAX_SIDE = 1280
OPACITY = 0.45  # as render_overlay.py

STAGE_SENTENCE = {
    "Vegetative": "It is currently in the vegetative stage (leafy, not yet flowering).",
    "Flowering_Seeding": "It is currently in the flowering or seeding stage.",
}
UNKNOWN_STAGE_SENTENCE = "Its growth stage could not be determined from this photo."  # Uncertain (or no valid stage)
NO_SPECIES_TEXT = "I couldn't find any of the 20 weed species I know in this photo."
VALID_STAGES = ("Vegetative", "Flowering_Seeding", "Uncertain")


def load_species(path=SPECIES_CSV) -> dict:
    rows = {r["species"]: r for r in csv.DictReader(Path(path).open(encoding="utf-8"))}
    if list(rows) != SPECIES:
        raise ValueError("species_colors.csv must list the 20 species in model order")
    return {s: {"display_name": r["display_name"], "hex": r["hex"].upper(),
                "rgb": (int(r["r"]), int(r["g"]), int(r["b"]))} for s, r in rows.items()}


def paragraph(det: dict, info: dict, impact=None) -> str:
    """This is a "<display name>" weed. <stage sentence> <impact sentence> (Source: <publisher>.)"""
    parts = [f'This is a "{info[det["species"]]["display_name"]}" weed.']
    parts.append(STAGE_SENTENCE.get(det["stage"], UNKNOWN_STAGE_SENTENCE))
    imp = det.get("impact")
    if imp is None and det["stage"] not in VALID_STAGES and impact is not None:
        imp = impact.lookup(det["species"], "Uncertain")  # invalid stage from the model: use the Uncertain row
    if imp and imp.get("sentence"):
        sentence = imp["sentence"].strip()
        parts.append(sentence if sentence.endswith((".", "!", "?")) else sentence + ".")
        parts.append(f"(Source: {imp['source_publisher']}.)")
    return " ".join(parts)


def text(analysis: dict, info: dict, impact=None) -> str:
    dets = analysis["detections"]
    if not dets:
        return NO_SPECIES_TEXT
    paragraphs = [paragraph(d, info, impact) for d in dets]
    if len(dets) >= 2:
        paragraphs.insert(0, f"I found {len(dets)} weed species in this photo.")
    return "\n\n".join(paragraphs)


def legend(analysis: dict, info: dict) -> list[dict]:
    return [{"species": d["species"], "display_name": info[d["species"]]["display_name"],
             "color_hex": info[d["species"]]["hex"]} for d in analysis["detections"]]


def _font(size: int):
    return ImageFont.load_default(size=size)  # Pillow's built-in scalable font; no font files needed


def overlay_png(image: Image.Image, analysis: dict, masks: dict, colors: dict) -> bytes:
    """Photo (longest side <= 1280) + semi-transparent species-coloured mask, mask outline, box and label."""
    W, H = image.size
    scale = min(1.0, OVERLAY_MAX_SIDE / max(W, H))
    ow, oh = max(1, round(W * scale)), max(1, round(H * scale))
    base = image.convert("RGB")
    if (ow, oh) != (W, H):
        base = base.resize((ow, oh), Image.Resampling.LANCZOS)
    px = np.asarray(base).astype(np.float32)
    outline = np.zeros((oh, ow, 3), np.uint8)
    edge_any = np.zeros((oh, ow), bool)
    for d in analysis["detections"]:
        m = masks.get(d["species"])
        if m is None:
            continue
        mimg = Image.fromarray(np.asarray(m, np.uint8) * 255).resize((ow, oh), Image.Resampling.NEAREST)
        mask = np.asarray(mimg) > 0
        rgb = np.asarray(colors[d["species"]]["rgb"], np.float32)
        px[mask] = (1 - OPACITY) * px[mask] + OPACITY * rgb
        edge = mask & ~(np.asarray(mimg.filter(ImageFilter.MinFilter(5))) > 0)
        outline[edge] = colors[d["species"]]["rgb"]
        edge_any |= edge
    px[edge_any] = outline[edge_any]
    canvas = Image.fromarray(np.rint(px).astype(np.uint8))
    draw = ImageDraw.Draw(canvas)
    font = _font(max(14, round(max(ow, oh) / 55)))
    lw = max(2, round(max(ow, oh) / 400))
    for d in analysis["detections"]:
        if not d["box_0_1000"]:
            continue
        x1, y1, x2, y2 = (d["box_0_1000"][0] * ow / 1000, d["box_0_1000"][1] * oh / 1000,
                          d["box_0_1000"][2] * ow / 1000, d["box_0_1000"][3] * oh / 1000)
        rgb = colors[d["species"]]["rgb"]
        draw.rectangle((x1, y1, x2, y2), outline=(20, 25, 23), width=lw + 2)  # dark halo keeps pale colours visible
        draw.rectangle((x1, y1, x2, y2), outline=rgb, width=lw)
        label = colors[d["species"]]["display_name"]
        left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
        tw, th = right - left + 12, bottom - top + 10
        lx = min(max(0, x1), ow - tw)
        ly = y1 - th if y1 - th >= 0 else min(y1 + lw, oh - th)
        draw.rectangle((lx, ly, lx + tw, ly + th), fill=(20, 25, 23), outline=rgb, width=2)
        draw.text((lx + 6 - left, ly + 5 - top), label, font=font, fill="white")
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def describe(analysis: dict, image: Image.Image, masks: dict, colors: dict, impact=None) -> dict:
    return {
        "text": text(analysis, colors, impact),
        "legend": legend(analysis, colors),
        "overlay_png_base64": base64.b64encode(overlay_png(image, analysis, masks, colors)).decode(),
        "warnings": analysis["warnings"],
    }
