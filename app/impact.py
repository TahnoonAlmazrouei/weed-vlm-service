"""Impact sentence lookup from the sourced table (SGP outputs/impact_table_v1_20261105, sha256 ae5b3271...).
Every row is still marked NEEDS_CHECK by its curator, so answers carry impact_status "needs_check"."""

import csv
from pathlib import Path

from .model_io import SPECIES, STAGES


class ImpactTable:
    def __init__(self, path):
        rows = list(csv.DictReader(Path(path).open(encoding="utf-8")))
        self.rows = {(r["species"], r["stage"]): r for r in rows}
        missing = [(s, t) for s in SPECIES for t in STAGES if (s, t) not in self.rows]
        if missing:
            raise ValueError(f"Impact table is missing {len(missing)} species/stage rows, e.g. {missing[0]}")

    def lookup(self, species, stage):
        r = self.rows.get((species, stage))
        if r is None:
            return None
        return dict(
            sentence=r["impact_sentence"],
            source_title=r["source_title"],
            source_publisher=r["source_publisher"],
            source_url=r["source_url"],
            year=int(r["year"]) if r["year"].isdigit() else None,
            impact_status="needs_check" if r["status"].upper() == "NEEDS_CHECK" else r["status"].lower(),
        )
