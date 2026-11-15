"""app/data/species_colors.csv: one fixed overlay colour per species and a friendly display name (service only).
Service 2.0.0 colours (not the training colour table classes_20.csv, whose 8 CropAndWeed colours are near-identical
pastels): the 8 CropAndWeed species and Waterhemp have colours chosen by the author; the other 11 maximize the
smallest CIEDE2000 distance to all 20 (no greens: hue 60-180; no browns; CIELAB L* >= 55 so they stay visible on soil;
chroma >= 30). Smallest distance over all 190 pairs 10.3 (Waterhemp / Creeping thistle, never in the same photo);
species that share a training photo are at least 11.0 apart (Hybrid goosefoot / Cockspur grass, 15 training photos)."""

import csv
from functools import lru_cache
from pathlib import Path

from .model_io import SPECIES

SPECIES_CSV = Path(__file__).resolve().parent / "data" / "species_colors.csv"


def load_species(path=SPECIES_CSV) -> dict:
    rows = {r["species"]: r for r in csv.DictReader(Path(path).open(encoding="utf-8"))}
    if list(rows) != SPECIES:
        raise ValueError("species_colors.csv must list the 20 species in model order")
    return {s: {"display_name": r["display_name"], "hex": r["hex"].upper(),
                "rgb": (int(r["r"]), int(r["g"]), int(r["b"]))} for s, r in rows.items()}


@lru_cache(maxsize=1)
def display_names() -> dict:
    return {s: v["display_name"] for s, v in load_species().items()}
