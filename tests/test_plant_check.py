"""v1.1.0 plant check: /describe and /ui hide detections whose mask is not green; /analyze keeps all (contract v1)."""

import numpy as np
import pytest
from conftest import jpeg_bytes

from app.plant_check import EXG_T, MIN_GREEN_PCT, check, green_pct

GREY = (128, 128, 128)
TWO = ('[{"species": "Waterhemp", "stage": "Vegetative", "box": [50, 100, 400, 900]},'
       ' {"species": "Burclover", "stage": "Uncertain", "box": [600, 100, 950, 900]}]')


def post(client, data, query="?include=analysis"):
    return client.post("/describe" + query, files={"image": ("p.jpg", data, "image/jpeg")}).json()


def test_thresholds_are_the_approved_ones():
    assert (EXG_T, MIN_GREEN_PCT) == (20, 5.0)


def test_green_pct_and_boundary():
    rgb = np.zeros((10, 10, 3), np.uint8)
    rgb[:] = (100, 110, 100)          # 2G-R-B = 20: NOT green (must be > 20)
    rgb[0, :5] = (100, 111, 100)      # 2G-R-B = 22: green, 5 of 100 pixels
    mask = np.ones((10, 10), bool)
    assert green_pct(rgb, mask) == 5.0 and check(rgb, mask) == {"passed": True, "green_pct": 5.0}
    rgb[0, 4] = (100, 110, 100)       # now 4 %
    assert check(rgb, mask) == {"passed": False, "green_pct": 4.0}
    assert green_pct(rgb, np.zeros((10, 10), bool)) == 0.0


def test_green_photo_passes(make_client):
    client, _ = make_client()
    d = post(client, jpeg_bytes(800, 600))
    assert d["plant_check"] == [{"species": "Waterhemp", "passed": True, "green_pct": 100.0}]
    assert d["legend"][0]["species"] == "Waterhemp" and d["text"].startswith('This is a "Waterhemp" weed.')


def test_non_plant_photo_is_hidden_in_describe_but_kept_in_analyze(make_client, schema):
    import jsonschema
    client, _ = make_client()
    d = post(client, jpeg_bytes(800, 600, color=GREY))
    assert d["text"] == "I couldn't find any of the 20 weed species I know in this photo."
    assert d["legend"] == []
    assert d["plant_check"] == [{"species": "Waterhemp", "passed": False, "green_pct": 0.0}]
    assert len(d["analysis"]["detections"]) == 1  # /analyze answer unchanged
    jsonschema.validate(d["analysis"], schema)
    a = client.post("/analyze", files={"image": ("p.jpg", jpeg_bytes(800, 600, color=GREY), "image/jpeg")}).json()
    assert len(a["detections"]) == 1 and "plant_check" not in a["detections"][0]
    jsonschema.validate(a, schema)


def test_only_failed_detection_is_hidden(make_client):
    client, _ = make_client(TWO)
    d = post(client, jpeg_bytes(1000, 1000, right_color=GREY))  # left half green, right half grey
    assert [x["passed"] for x in d["plant_check"]] == [True, False]
    assert [x["species"] for x in d["legend"]] == ["Waterhemp"]
    assert "Burclover" not in d["text"] and "I found" not in d["text"]  # one species left: no "I found 2"
    assert len(d["analysis"]["detections"]) == 2


@pytest.mark.parametrize("query", ["", "?include=analysis"])
def test_without_sam_nothing_is_hidden(make_client, query):
    client, _ = make_client(sam=None)
    d = client.post("/describe" + query, files={"image": ("p.jpg", jpeg_bytes(800, 600, color=GREY),
                                                          "image/jpeg")}).json()
    assert [x["species"] for x in d["legend"]] == ["Waterhemp"]  # cannot check without a mask, so keep it
    if query:
        assert d["plant_check"] == [{"species": "Waterhemp", "passed": None, "green_pct": None}]
