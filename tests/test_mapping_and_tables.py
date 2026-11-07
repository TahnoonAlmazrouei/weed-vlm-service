import numpy as np
import pytest
from conftest import jpeg_bytes

from app import rle
from app.boxes import to_int_pixels, to_pixels
from app.config import Settings
from app.impact import ImpactTable
from app.llm import build_request
from app.model_io import PHOTO_PROMPT, SPECIES, STAGES, load_upright, model_jpeg, photo_size


@pytest.mark.parametrize("size,expected", [((4032, 3024), (784, 588)), ((3024, 4032), (588, 784)),
                                           ((1000, 1000), (784, 784)), ((1920, 1080), (784, 448)),
                                           ((300, 200), (784, 532)), ((5000, 100), (784, 28))])
def test_photo_size_matches_builder(size, expected):
    assert photo_size(size) == expected


def test_box_mapping():
    assert to_pixels([100, 200, 500, 800], 4032, 3024) == [403.2, 604.8, 2016.0, 2419.2]
    assert to_int_pixels([100, 200, 500, 800], 4032, 3024) == [403, 604, 2016, 2420]
    assert to_int_pixels([0, 0, 1000, 1000], 640, 480) == [0, 0, 640, 480]


def test_exif_rotation_upright_frame():
    image, rotated = load_upright(jpeg_bytes(400, 300, orientation=6))  # 6 = rotate 90 degrees
    assert rotated and image.size == (300, 400)
    image, rotated = load_upright(jpeg_bytes(400, 300))
    assert not rotated and image.size == (400, 300)


def test_model_jpeg_size():
    from app.model_io import Image
    jpeg, size = model_jpeg(Image.new("RGB", (4032, 3024)))
    assert size == (784, 588) and jpeg[:2] == b"\xff\xd8"


def test_llm_request_layout_matches_training():
    req = build_request(b"\xff\xd8x")
    content = req["messages"][0]["content"]
    assert len(req["messages"]) == 1 and req["messages"][0]["role"] == "user"
    assert content[0]["type"] == "image_url" and content[1] == {"type": "text", "text": "\n" + PHOTO_PROMPT}
    assert req["temperature"] == 0 and req["max_tokens"] == 512


def test_impact_table_complete_and_reviewed_by_author():
    t = ImpactTable(Settings().impact_table)
    for s in SPECIES:
        for st in STAGES:
            i = t.lookup(s, st)
            # REVIEWED_BY_AUTHOR in the table -> contract v1 value "checked"
            assert i["sentence"] and i["source_url"].startswith("http") and i["impact_status"] == "checked"
            assert "orningglor" not in i["sentence"]
    assert {r["status"] for r in t.rows.values()} == {"REVIEWED_BY_AUTHOR"}
    assert t.lookup("Dandelion", "Vegetative") is None


def test_impact_table_rejects_unknown_status(tmp_path):
    import pytest
    src = open(Settings().impact_table, encoding="utf-8").read()
    bad = tmp_path / "bad.csv"
    bad.write_text(src.replace("REVIEWED_BY_AUTHOR", "MAYBE", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown status"):
        ImpactTable(bad)


def test_rle_roundtrip():
    rng = np.random.default_rng(0)
    for shape in [(5, 7), (64, 48)]:
        m = rng.random(shape) > 0.6
        m[0, 0] = True
        enc = rle.encode(m)
        assert enc["size"] == list(shape) and enc["counts"][0] == 0 and sum(enc["counts"]) == m.size
        assert np.array_equal(rle.decode(enc), m)
