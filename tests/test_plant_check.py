"""Plant check (since 1.1.0; per plant in 2.0.0): /describe and /ui hide plants whose mask is not green;
/analyze keeps all."""

import numpy as np
import pytest
from conftest import jpeg_bytes

from app.plant_check import EXG_T, MIN_GREEN_PCT, check, green_pct

GREY = (128, 128, 128)
TWO = ('[{"species": "Waterhemp", "stage": "Vegetative", "box": [50, 100, 400, 900]},'
       ' {"species": "Waterhemp", "stage": "Vegetative", "box": [100, 100, 300, 400]},'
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
    assert d["plant_check"] == [{"number": 1, "species": "Waterhemp", "passed": True, "green_pct": 100.0}]
    assert d["legend"][0]["species"] == "Waterhemp" and d["text"].startswith('This is a "Waterhemp" weed (plant 1).')


def test_non_plant_photo_is_hidden_in_describe_but_kept_in_analyze(make_client, schema):
    import jsonschema
    client, _ = make_client()
    d = post(client, jpeg_bytes(800, 600, color=GREY))
    assert d["text"] == "No weeds found in this photo."
    assert d["legend"] == []
    assert d["plant_check"] == [{"number": 1, "species": "Waterhemp", "passed": False, "green_pct": 0.0}]
    assert len(d["analysis"]["plants"]) == 1  # /analyze answer unchanged
    jsonschema.validate(d["analysis"], schema)
    a = client.post("/analyze", files={"image": ("p.jpg", jpeg_bytes(800, 600, color=GREY), "image/jpeg")}).json()
    assert len(a["plants"]) == 1 and "plant_check" not in a["plants"][0]
    jsonschema.validate(a, schema)


def test_only_failed_plant_is_hidden_and_numbers_are_kept(make_client):
    client, _ = make_client(TWO)
    d = post(client, jpeg_bytes(1000, 1000, right_color=GREY))  # left half green, right half grey
    assert [(x["number"], x["passed"]) for x in d["plant_check"]] == [(1, True), (2, True), (3, False)]
    assert d["legend"] == [{"species": "Waterhemp", "display_name": "Waterhemp", "color_hex": "#E6001E", "count": 2,
                            "plant_numbers": [1, 2]}]
    assert "Burclover" not in d["text"] and "I found" not in d["text"]  # one species left: no "I found 2"
    assert len(d["analysis"]["plants"]) == 3


def test_hidden_plant_keeps_the_numbers_of_the_others(make_client):
    two_bc = ('[{"species": "Burclover", "stage": "Uncertain", "box": [600, 100, 950, 900]},'
              ' {"species": "Burclover", "stage": "Vegetative", "box": [50, 100, 300, 900]}]')
    client, _ = make_client(two_bc)
    d = post(client, jpeg_bytes(1000, 1000, right_color=GREY))
    assert [(x["number"], x["passed"]) for x in d["plant_check"]] == [(1, False), (2, True)]
    assert d["text"].startswith('This is a "Burclover" weed (plant 2). It is currently in the vegetative')


@pytest.mark.parametrize("query", ["", "?include=analysis"])
def test_without_sam_nothing_is_hidden(make_client, query):
    client, _ = make_client(sam=None)
    d = client.post("/describe" + query, files={"image": ("p.jpg", jpeg_bytes(800, 600, color=GREY),
                                                          "image/jpeg")}).json()
    assert [x["species"] for x in d["legend"]] == ["Waterhemp"]  # cannot check without a mask, so keep it
    if query:
        assert d["plant_check"] == [{"number": 1, "species": "Waterhemp", "passed": None, "green_pct": None}]
