"""Impact text lookup from the sourced table app/data/impact_table_v2.csv (service 2.0.0; one row per species and
stage).
Used columns: scientific_name, impact_text, source_title, source_publisher, source_url, year, impact_text_status.
impact_table.csv (the reviewed one-sentence table of service 1.1.0) is kept unchanged for 1.1.0 and is not read here.
Table status -> answer impact_status: REVIEWED_BY_AUTHOR -> "checked"; NEEDS_CHECK / DRAFT_NEEDS_AUTHOR_REVIEW ->
"needs_check". The answer's warnings say who checked the texts."""

import csv
from pathlib import Path

from .model_io import SPECIES, STAGES

STATUS = {"NEEDS_CHECK": "needs_check", "DRAFT_NEEDS_AUTHOR_REVIEW": "needs_check", "REVIEWED_BY_AUTHOR": "checked"}
COLUMNS = ("species", "scientific_name", "stage", "impact_text", "source_title", "source_publisher", "source_url",
           "year", "impact_text_status")


class ImpactTable:
    def __init__(self, path):
        rows = list(csv.DictReader(Path(path).open(encoding="utf-8")))
        missing_cols = [c for c in COLUMNS if rows and c not in rows[0]]
        if not rows or missing_cols:
            raise ValueError(f"Impact table {path} is empty or lacks columns {missing_cols}")
        self.rows = {(r["species"], r["stage"]): r for r in rows}
        missing = [(s, t) for s in SPECIES for t in STAGES if (s, t) not in self.rows]
        if missing:
            raise ValueError(f"Impact table is missing {len(missing)} species/stage rows, e.g. {missing[0]}")
        bad = sorted({r["impact_text_status"] for r in rows if r["impact_text_status"].upper() not in STATUS})
        if bad:
            raise ValueError(f"Impact table has unknown impact_text_status values {bad}; allowed: {sorted(STATUS)}")
        empty = [k for k, r in self.rows.items() if not r["impact_text"].strip()]
        if empty:
            raise ValueError(f"Impact table has {len(empty)} rows without impact_text, e.g. {empty[0]}")
        names = {}
        for (s, _), r in self.rows.items():
            names.setdefault(s, r["scientific_name"])
        self.scientific_names = names

    def scientific_name(self, species):
        return self.scientific_names.get(species)

    def lookup(self, species, stage):
        r = self.rows.get((species, stage))
        if r is None:
            return None
        return dict(
            stage=stage,
            text=r["impact_text"].strip(),
            source_title=r["source_title"],
            source_publisher=r["source_publisher"],
            source_url=r["source_url"],
            year=int(r["year"]) if r["year"].strip().isdigit() else None,
            impact_status=STATUS[r["impact_text_status"].upper()],
        )
