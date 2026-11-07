"""Impact sentence lookup from the sourced table (from SGP outputs/impact_table_v1_20261105, sha256 ae5b3271...;
v1.1.0: all 60 rows reviewed by the author, status REVIEWED_BY_AUTHOR, "Morning glory" spelling fixed;
sha256 45e111d2...).
Contract v1 allows impact_status "needs_check" or "checked": REVIEWED_BY_AUTHOR is reported as "checked", and the
answer's warnings say who checked (the author, not an agronomist)."""

import csv
from pathlib import Path

from .model_io import SPECIES, STAGES

STATUS = {"NEEDS_CHECK": "needs_check", "REVIEWED_BY_AUTHOR": "checked"}  # table status -> contract v1 value


class ImpactTable:
    def __init__(self, path):
        rows = list(csv.DictReader(Path(path).open(encoding="utf-8")))
        self.rows = {(r["species"], r["stage"]): r for r in rows}
        missing = [(s, t) for s in SPECIES for t in STAGES if (s, t) not in self.rows]
        if missing:
            raise ValueError(f"Impact table is missing {len(missing)} species/stage rows, e.g. {missing[0]}")
        bad = sorted({r["status"] for r in rows if r["status"].upper() not in STATUS})
        if bad:
            raise ValueError(f"Impact table has unknown status values {bad}; allowed: {sorted(STATUS)}")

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
            impact_status=STATUS[r["status"].upper()],
        )
