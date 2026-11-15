"""v2 answer parser: reads the model answer plant by plant, so a list that never closes (the model sometimes repeats
the same plant until the token limit) still gives every complete plant object before the cut.

Rules (service 2.0.0), applied in this order; every dropped or changed object is reported with the reason:
  1. read objects one by one from the first "[" (a ```json fence and text before the list are tolerated)
  2. species must be one of the 20 taxonomy names, exactly (strict, as the scorer); otherwise dropped
  3. box: 4 finite numbers on the 0-1000 scale, clipped to 0..1000; dropped if empty after clipping
  4. stage not in the taxonomy -> the plant is kept with stage "Uncertain" (reported)
  5. duplicates: same species and box IoU >= DUPLICATE_IOU with a plant kept earlier -> dropped
  6. at most MAX_PER_SPECIES plants per species, largest box first (the training rule, data/vlm_weed_v4_qwen3)
Output order: species in order of first appearance, plants of a species largest box first.
Dropped-object codes: not_object, unknown_species, bad_box, empty_box, duplicate, over_cap.
"""

import json
import math
import re

from .model_io import SPECIES, STAGES

DUPLICATE_IOU = 0.9
MAX_PER_SPECIES = 10


def _reject(value):
    raise ValueError("Nonfinite JSON number " + value)


_DECODER = json.JSONDecoder(parse_constant=_reject)


def _strip_fence(raw: str) -> str:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    return re.sub(r"\s*```$", "", text)


def read_objects(raw: str):
    """-> (values, list_found, list_closed). Reads JSON values one by one from the first "[" that starts a list of
    objects ("[" followed by "{" or "]"; a box like [1, 2, 3, 4] never starts the answer list)."""
    text = _strip_fence(raw)
    for start in (m.start() for m in re.finditer(r"\[(?=\s*[{\]])", text)):
        try:  # a complete list: the normal case
            value, _ = _DECODER.raw_decode(text, start)
            if isinstance(value, list):
                return value, True, True
            continue
        except ValueError:
            pass
        values, pos, n = [], start + 1, len(text)
        while True:
            while pos < n and text[pos] in " \t\r\n,":
                pos += 1
            if pos >= n or text[pos] == "]":
                break
            try:
                value, pos = _DECODER.raw_decode(text, pos)
            except ValueError:
                break  # the incomplete object at the cut (or garbage): stop, keep what was complete
            values.append(value)
        if values or text[start + 1:].strip() == "":
            return values, True, False
    return [], False, False


def iou(a, b) -> float:
    iw = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    ih = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = iw * ih
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _num(v):
    return type(v) in (int, float) and math.isfinite(v)


def _clean(v):
    return int(v) if float(v).is_integer() else float(v)


def parse(raw: str, species=SPECIES) -> dict:
    """-> {plants: [{species, stage, box}], list_found, list_closed, model_objects, dropped: [...], notes: [...]}"""
    values, found, closed = read_objects(raw)
    dropped, notes, ok = [], [], []
    for i, v in enumerate(values):
        def drop(code, reason, v=v, i=i):
            dropped.append({"object_index": i, "code": code, "reason": reason,
                            "object": v if len(json.dumps(v, default=str)) <= 300 else str(v)[:300]})
        if not isinstance(v, dict):
            drop("not_object", "not a JSON object")
            continue
        name = v.get("species")
        if not isinstance(name, str) or name not in species:
            drop("unknown_species", f"species {name!r} is not one of the 20 taxonomy names")
            continue
        box = v.get("box")
        if not (isinstance(box, list) and len(box) == 4 and all(_num(x) for x in box)):
            drop("bad_box", "box is not 4 numbers")
            continue
        clipped = [min(1000, max(0, x)) for x in box]
        if not (clipped[0] < clipped[2] and clipped[1] < clipped[3]):
            drop("empty_box", f"box {box} is empty after clipping to 0-1000")
            continue
        if clipped != list(box):
            notes.append(f"object {i}: box {box} clipped to {[_clean(x) for x in clipped]}")
        stage = v.get("stage")
        if stage not in STAGES:
            notes.append(f"object {i}: stage {stage!r} is not a taxonomy stage; reported as Uncertain")
            stage = "Uncertain"
        extra = sorted(set(v) - {"species", "stage", "box"})
        if extra:
            notes.append(f"object {i}: extra keys ignored: {extra}")
        ok.append({"species": name, "stage": stage, "box": [_clean(x) for x in clipped], "object_index": i})

    kept_by_species: dict[str, list] = {}
    for p in ok:  # duplicates against plants kept earlier (model order)
        same = kept_by_species.setdefault(p["species"], [])
        dup = next((q for q in same if iou(p["box"], q["box"]) >= DUPLICATE_IOU), None)
        if dup is not None:
            dropped.append({"object_index": p["object_index"], "code": "duplicate", "reason":
                            f"duplicate of object {dup['object_index']} (same species, box IoU "
                            f"{iou(p['box'], dup['box']):.2f} >= {DUPLICATE_IOU})",
                            "object": {k: p[k] for k in ("species", "stage", "box")}})
            continue
        same.append(p)
    plants = []
    for name, same in kept_by_species.items():
        same = sorted(same, key=lambda q: (-(q["box"][2] - q["box"][0]) * (q["box"][3] - q["box"][1]),
                                          q["object_index"]))
        for q in same[MAX_PER_SPECIES:]:
            dropped.append({"object_index": q["object_index"], "code": "over_cap", "reason":
                            f"more than {MAX_PER_SPECIES} {name} plants: only the {MAX_PER_SPECIES} largest are kept",
                            "object": {k: q[k] for k in ("species", "stage", "box")}})
        plants += same[:MAX_PER_SPECIES]
    dropped.sort(key=lambda d: d["object_index"])
    return {"plants": plants, "list_found": found, "list_closed": closed, "model_objects": len(values),
            "dropped": dropped, "notes": notes}


def clean_answer(raw: str) -> str:
    """The rescued plants as a closed JSON list in the model's own format (used to score the rescue on val)."""
    return json.dumps([{k: p[k] for k in ("species", "stage", "box")} for p in parse(raw)["plants"]])
