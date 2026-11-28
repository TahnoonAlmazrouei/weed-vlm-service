"""2.3.0 regression gate: the 12 demo photos (the A4 print set) must give the species and counts of 2.0.1.
2.1.0 and 2.2.0 answered "No weeds found" on P02, P03, P07 and P12 (CropAndWeed regression).
Needs a GPU, a running service and the photo folder; skipped otherwise:
  WEED_DEMO_DIR=~/projects/SGP/outputs/rover_print_demo/cropped \
    [WEED_SERVICE_URL=http://localhost:8000] pytest tests/test_demo12_regression.py
"""
import hashlib
import json
import os
import shutil
from pathlib import Path

import httpx
import pytest

URL = os.environ.get("WEED_SERVICE_URL", "http://localhost:8000")
DIR = Path(os.environ.get("WEED_DEMO_DIR", "")).expanduser()
CASES = json.loads((Path(__file__).parent / "data/demo12_v2.0.1.json").read_text())


def _service_up():
    try:
        return httpx.get(URL + "/version", timeout=5).status_code == 200
    except httpx.HTTPError:
        return False


pytestmark = [
    pytest.mark.skipif(shutil.which("nvidia-smi") is None, reason="no GPU"),
    pytest.mark.skipif(not os.environ.get("WEED_DEMO_DIR") or not DIR.is_dir(), reason="WEED_DEMO_DIR not set"),
]


@pytest.mark.parametrize("case", CASES, ids=[c["print_id"] for c in CASES])
def test_demo_photo_matches_v2_0_1(case):
    if not _service_up():
        pytest.skip(f"no service at {URL}")
    photo = (DIR / case["file"]).read_bytes()
    assert hashlib.sha256(photo).hexdigest() == case["sha256"], "not the same photo bytes as the 2.0.1 run"
    r = httpx.post(URL + "/describe", files={"image": (case["file"], photo, "image/png")}, timeout=300)
    assert r.status_code == 200, r.text[:300]
    got = {item["species"]: item["count"] for item in r.json()["legend"]}
    assert got == case["expected"]
