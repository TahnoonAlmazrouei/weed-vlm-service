"""COPY of the answer parser in SGP tools/vlm_eval/score_vlm.py (sha256 37b23dcf...), strict mode,
0-1000 boxes. Kept byte-for-byte equivalent in behaviour; tests/test_parser.py pins the cases.
Do not change without re-running the parity check against score_vlm.parse."""

import json
import math
import re

from .model_io import STAGES


def normalize(name):
    return re.sub(r"[\s_-]+", "", name.casefold())


def extract_list(raw):
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)

    def reject(value):
        raise ValueError("Nonfinite JSON number " + value)

    decoder = json.JSONDecoder(parse_constant=reject)
    for match in re.finditer(r"\[", text):
        try:
            value, _ = decoder.raw_decode(text, match.start())
            if isinstance(value, list):
                return value
        except (ValueError, json.JSONDecodeError):
            pass
    return None


def valid_box(box, width, height):
    return (
        isinstance(box, list)
        and len(box) == 4
        and all(type(x) in (int, float) and math.isfinite(x) for x in box)
        and 0 <= box[0] < box[2] <= width
        and 0 <= box[1] < box[3] <= height
    )


def parse(raw, species):
    """Strict parse of a model answer with 0-1000 boxes (score_vlm.parse, lenient=False)."""
    values = extract_list(raw)
    if values is None:
        return dict(json_list=False, format_valid=False, objects=[], issues=["No JSON list"])
    objects = []
    issues = []
    for i, value in enumerate(values):
        if not isinstance(value, dict):
            issues.append(f"Object {i}: not an object")
            continue
        name = value.get("species")
        name_ok = isinstance(name, str) and name in species
        stage = value.get("stage")
        box = value.get("box")
        box_ok = valid_box(box, 1000, 1000)
        if not name_ok:
            issues.append(f"Object {i}: unknown/missing species")
        if stage not in STAGES:
            issues.append(f"Object {i}: invalid stage")
        if not box_ok:
            issues.append(f"Object {i}: invalid box")
        if set(value) != {"species", "stage", "box"}:
            issues.append(f"Object {i}: invalid keys")
        if isinstance(name, str) and name.strip():
            objects.append(dict(species=name, stage=stage, box=box, box_valid=box_ok,
                                name_allowed=name_ok, object_index=i))
    return dict(json_list=True, format_valid=not issues, objects=objects, issues=issues)
