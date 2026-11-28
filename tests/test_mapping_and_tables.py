from pathlib import Path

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
    assert req["temperature"] == 0 and req["top_k"] == 1 and req["max_tokens"] == 1024
    assert not any(k.startswith("dry_") for k in req)
    dry = build_request(b"x", 1536, dry=True)
    assert dry["max_tokens"] == 1536 and dry["dry_multiplier"] == 0.8 and dry["dry_penalty_last_n"] == 4096


def test_lora_scale_is_always_sent(monkeypatch):
    """2.3.0: /describe = difference LoRA at scale 0, /ask = scale 1, both explicit (the server default was 1.0)."""
    from app.llm import LlamaServer
    sent = []
    llm = LlamaServer("http://x", loras=1)
    monkeypatch.setattr(llm, "_post", lambda body: sent.append(body))
    llm.answer(b"x")
    llm.ask(b"x", "Is there ragweed?")
    assert sent[0]["lora"] == [{"id": 0, "scale": 0.0}] and sent[1]["lora"] == [{"id": 0, "scale": 1.0}]
    assert sent[1]["messages"][0]["content"][1]["text"] == "\nIs there ragweed?"


def test_prompt_is_the_v2_training_prompt():
    """= data/vlm_weed_v4_qwen3/build.py NEW_PROMPT (the user turn after <image>\n)."""
    assert PHOTO_PROMPT == ("Find the weeds in this photo. For each weed species, give the species, growth stage "
                            "(Vegetative, Flowering_Seeding or Uncertain) and bounding box of each plant.")


def test_impact_table_v2_complete():
    t = ImpactTable(Settings().impact_table)
    assert Settings().impact_table.endswith("impact_table_v2.csv")
    for s in SPECIES:
        names = {t.rows[(s, st)]["scientific_name"] for st in STAGES}
        assert len(names) == 1 and t.scientific_name(s) == names.pop()
        for st in STAGES:
            i = t.lookup(s, st)
            assert i["text"] == t.rows[(s, st)]["impact_text"].strip() and i["source_url"].startswith("http")
            assert i["stage"] == st and i["source_title"] and i["source_publisher"]
            assert i["year"] is None or 1990 < i["year"] < 2030
    # every impact_text is a draft that still needs the author's review -> "needs_check"
    assert {r["impact_text_status"] for r in t.rows.values()} == {"DRAFT_NEEDS_AUTHOR_REVIEW"}
    assert {t.lookup(s, st)["impact_status"] for s in SPECIES for st in STAGES} == {"needs_check"}
    assert t.lookup("Dandelion", "Vegetative") is None


def test_impact_table_v1_is_untouched_for_1_1_0():
    import hashlib
    v1 = Path(Settings().impact_table).with_name("impact_table.csv")
    want = "45e111d2da27e57610a072b29357e6158cf5f28a956745dd7538680c6a66ad7c"  # = tag v1.1.0
    assert hashlib.sha256(v1.read_bytes()).hexdigest() == want


def test_impact_table_rejects_unknown_status_and_missing_text(tmp_path):
    src = open(Settings().impact_table, encoding="utf-8").read()
    bad = tmp_path / "bad.csv"
    bad.write_text(src.replace("DRAFT_NEEDS_AUTHOR_REVIEW", "MAYBE", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="unknown impact_text_status"):
        ImpactTable(bad)
    with pytest.raises(ValueError, match="lacks columns"):
        ImpactTable(Path(Settings().impact_table).with_name("impact_table.csv"))


def test_rle_roundtrip():
    rng = np.random.default_rng(0)
    for shape in [(5, 7), (64, 48)]:
        m = rng.random(shape) > 0.6
        m[0, 0] = True
        enc = rle.encode(m)
        assert enc["size"] == list(shape) and enc["counts"][0] == 0 and sum(enc["counts"]) == m.size
        assert np.array_equal(rle.decode(enc), m)
