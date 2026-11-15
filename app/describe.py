"""POST /describe (service 2.0.0): a short fixed-template text per species, a colour legend and an overlay picture whose
numbered boxes and masks match the numbered plant list of /analyze.
No model-generated text: the fixed sentences are in this file; every impact text and its source come only from
app/data/impact_table_v2.csv. Colours and display names: app/data/species_colors.csv (app.species)."""

import base64
import io

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .species import load_species  # noqa: F401  (re-exported for callers of 1.x)

OVERLAY_MAX_SIDE = 1280
OPACITY = 0.45  # as SGP tools/vlm_eval/render_overlay.py
DARK = (20, 25, 23)  # outlines, box halo, tag border
# stage names in the "At its most advanced stage here (...)" prefix of the impact text
STAGE_WORDS = {"Vegetative": "vegetative", "Flowering_Seeding": "flowering or seeding", "Uncertain": "stage unclear"}
NO_WEEDS_TEXT = "No weeds found in this photo."


# v1's stage sentences (service 1.x, app/describe.py on main), with plural and per-group forms for v2's plant counts
STAGE_SENTENCE = {
    "Vegetative": ("It is currently in the vegetative stage (leafy, not yet flowering).",
                   "They are currently in the vegetative stage (leafy, not yet flowering).",
                   "{who} {verb} currently in the vegetative stage (leafy, not yet flowering)."),
    "Flowering_Seeding": ("It is currently in the flowering or seeding stage.",
                          "They are currently in the flowering or seeding stage.",
                          "{who} {verb} currently in the flowering or seeding stage."),
    "Uncertain": ("Its growth stage could not be determined from this photo.",
                  "Their growth stage could not be determined from this photo.",
                  "The growth stage of {who_lower} could not be determined from this photo."),
}


def numbers_text(numbers: list, and_: bool = False) -> str:
    """[1, 2, 3, 5] -> "plants 1-3, 5" ("plants 1-3 and 5" with and_; [2, 3] -> "plants 2 and 3"); [4] -> "plant 4"."""
    runs, start = [], None
    for i, n in enumerate(numbers):
        if start is None:
            start = n
        if i + 1 == len(numbers) or numbers[i + 1] != n + 1:
            if start == n:
                runs.append(f"{start}")
            elif and_ and n == start + 1:  # in a sentence, two neighbours are named: "plants 2 and 3"
                runs += [f"{start}", f"{n}"]
            else:
                runs.append(f"{start}-{n}")
            start = None
    joined = ", ".join(runs[:-1]) + " and " + runs[-1] if and_ and len(runs) > 1 else ", ".join(runs)
    return ("plant " if len(numbers) == 1 else "plants ") + joined


def stage_sentences(row: dict, stage_of: dict | None = None) -> str:
    """One plant: v1's sentence; several plants of one stage: "They are currently ..."; mixed stages: one sentence
    per stage group, e.g. "Plants 1 and 3 are currently in the vegetative stage (...). Plant 2 is currently ..."."""
    stages = {s: n for s, n in row["count_by_stage"].items() if n}
    if len(stages) == 1:
        one, many, _ = STAGE_SENTENCE[next(iter(stages))]
        return one if row["count"] == 1 else many
    out = []
    for stage, n in stages.items():
        nums = [x for x in row["plant_numbers"] if (stage_of or {}).get(x) == stage]
        who = numbers_text(nums, and_=True) if len(nums) == n else (f"{n} of them" if n > 1 else "1 of them")
        out.append(STAGE_SENTENCE[stage][2].format(who=who[0].upper() + who[1:], who_lower=who,
                                                   verb="is" if n == 1 else "are"))
    return " ".join(out)


def source_text(imp: dict) -> str:
    parts = [imp.get("source_title"), imp.get("source_publisher"), str(imp["year"]) if imp.get("year") else None]
    return "(Source: " + ", ".join(p.strip() for p in parts if p and p.strip()) + ".)"


def paragraph(row: dict, info: dict, stage_of: dict | None = None) -> str:
    """v1's opening (1 plant: 'This is a "Waterhemp" weed (plant 1).'; several: "3 Waterhemp weeds (plants 1-3).")
    + stage sentence(s) + <impact text for the most advanced stage> (Source: <title>, <publisher>, <year>.)
    stage_of: plant number -> stage, used to name the plants of each stage group when stages are mixed."""
    name = info[row["species"]]["display_name"]
    where = numbers_text(row["plant_numbers"])
    head = f'This is a "{name}" weed ({where}).' if row["count"] == 1 else f"{row['count']} {name} weeds ({where})."
    head = f"{head} {stage_sentences(row, stage_of)}"
    imp = row.get("impact")
    if not imp or not imp.get("text"):
        return head
    t = imp["text"].strip()
    t = t if t.endswith((".", "!", "?")) else t + "."
    if sum(1 for n in row["count_by_stage"].values() if n) > 1:
        t = f"At its most advanced stage here ({STAGE_WORDS[row['most_advanced_stage']]}): {t}"
    return f"{head} {t} {source_text(imp)}"


def text(analysis: dict, info: dict) -> str:
    rows = analysis["species_summary"]
    if not rows:
        return NO_WEEDS_TEXT
    stage_of = {p["number"]: p["stage"] for p in analysis.get("plants", [])}
    paragraphs = [paragraph(r, info, stage_of) for r in rows]
    if len(rows) >= 2:
        n = sum(r["count"] for r in rows)
        paragraphs.insert(0, f"I found {n} weed plants of {len(rows)} species in this photo.")
    return "\n\n".join(paragraphs)


def legend(analysis: dict, info: dict) -> list[dict]:
    return [{"species": r["species"], "display_name": info[r["species"]]["display_name"],
             "color_hex": info[r["species"]]["hex"], "count": r["count"], "plant_numbers": r["plant_numbers"]}
            for r in analysis["species_summary"]]


def _font(size: int):
    return ImageFont.load_default(size=size)  # Pillow's built-in scalable font; no font files needed


def overlay_png(image: Image.Image, analysis: dict, masks: dict, colors: dict) -> bytes:
    """Photo (longest side <= 1280) + per plant: semi-transparent species-coloured mask with a 1-px species-coloured
    edge inside and a thin dark ring outside (readable on any background), box and its number (the plant's "number"
    in the answer)."""
    W, H = image.size
    scale = min(1.0, OVERLAY_MAX_SIDE / max(W, H))
    ow, oh = max(1, round(W * scale)), max(1, round(H * scale))
    base = image.convert("RGB")
    if (ow, oh) != (W, H):
        base = base.resize((ow, oh), Image.Resampling.LANCZOS)
    px = np.asarray(base).astype(np.float32)
    outline = np.zeros((oh, ow, 3), np.uint8)
    edge_any = np.zeros((oh, ow), bool)
    dark_any = np.zeros((oh, ow), bool)
    ring = 5 if max(ow, oh) > 800 else 3  # MaxFilter size: a thin dark ring outside each mask, 2 px (1 px when small)
    plants = analysis["plants"]
    for p in plants:
        m = masks.get(p["number"])
        if m is None:
            continue
        mimg = Image.fromarray(np.asarray(m, np.uint8) * 255).resize((ow, oh), Image.Resampling.NEAREST)
        mask = np.asarray(mimg) > 0
        rgb = np.asarray(colors[p["species"]]["rgb"], np.float32)
        px[mask] = (1 - OPACITY) * px[mask] + OPACITY * rgb
        edge = mask & ~(np.asarray(mimg.filter(ImageFilter.MinFilter(3))) > 0)
        outline[edge] = colors[p["species"]]["rgb"]
        edge_any |= edge
        dark_any |= (np.asarray(mimg.filter(ImageFilter.MaxFilter(ring))) > 0) & ~mask
    px[dark_any] = DARK  # dark ring first, so a neighbour's coloured edge stays on top
    px[edge_any] = outline[edge_any]
    canvas = Image.fromarray(np.rint(px).astype(np.uint8))
    draw = ImageDraw.Draw(canvas)
    font = _font(max(12, round(max(ow, oh) / 60)))
    lw = max(2, round(max(ow, oh) / 450))
    for p in plants:
        x1, y1, x2, y2 = (p["box_0_1000"][0] * ow / 1000, p["box_0_1000"][1] * oh / 1000,
                          p["box_0_1000"][2] * ow / 1000, p["box_0_1000"][3] * oh / 1000)
        rgb = colors[p["species"]]["rgb"]
        draw.rectangle((x1, y1, x2, y2), outline=DARK, width=lw + 2)  # dark halo keeps pale colours visible
        draw.rectangle((x1, y1, x2, y2), outline=rgb, width=lw)
        label = str(p["number"])
        left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
        tw, th = right - left + 10, bottom - top + 8
        lx = min(max(0, x1), ow - tw)
        ly = min(max(0, y1), oh - th)  # inside the box's top-left corner
        draw.rectangle((lx, ly, lx + tw, ly + th), fill=rgb, outline=DARK, width=1)
        light = sum(c * w for c, w in zip(rgb, (0.299, 0.587, 0.114), strict=True)) > 150
        draw.text((lx + 5 - left, ly + 4 - top), label, font=font, fill=DARK if light else "white")
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def describe(analysis: dict, image: Image.Image, masks: dict, colors: dict) -> dict:
    return {
        "text": text(analysis, colors),
        "legend": legend(analysis, colors),
        "overlay_png_base64": base64.b64encode(overlay_png(image, analysis, masks, colors)).decode(),
        "warnings": analysis["warnings"],
    }
