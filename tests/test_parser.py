"""v2 rescue parser: plant by plant, unclosed lists, duplicates, cap of 10 per species, taxonomy checks, clipping."""

import json

from app.parser import DUPLICATE_IOU, MAX_PER_SPECIES, clean_answer, iou, parse, read_objects

WH = '{"species": "Waterhemp", "stage": "Vegetative", "box": [%d, %d, %d, %d]}'
GOOD = "[" + WH % (437, 436, 737, 706) + "]"


def plants(r):
    return [(p["species"], p["stage"], p["box"]) for p in r["plants"]]


def test_rules_are_the_approved_ones():
    assert (DUPLICATE_IOU, MAX_PER_SPECIES) == (0.9, 10)


def test_valid_answer():
    r = parse(GOOD)
    assert plants(r) == [("Waterhemp", "Vegetative", [437, 436, 737, 706])]
    assert r["list_found"] and r["list_closed"] and r["dropped"] == [] and r["notes"] == []


def test_empty_list_is_weed_free():
    r = parse("[]")
    assert r["plants"] == [] and r["list_found"] and r["list_closed"]


def test_code_fence_and_prose_are_tolerated():
    assert plants(parse("```json\n" + GOOD + "\n```")) == plants(parse(GOOD))
    assert plants(parse("Here you go: " + GOOD)) == plants(parse(GOOD))


def test_not_a_list():
    for t in ('{"species": "Waterhemp"}', "I see no weeds.", ""):
        r = parse(t)
        assert not r["list_found"] and r["plants"] == []


def test_unclosed_list_keeps_complete_plants():
    t = "[" + WH % (10, 10, 100, 100) + ", " + WH % (500, 500, 700, 700) + ', {"species": "Waterhemp", "stage": "Veg'
    r = parse(t)
    assert len(r["plants"]) == 2 and r["list_found"] and not r["list_closed"] and r["model_objects"] == 2
    assert parse('[{"species": "Waterhemp", "box": [1, 2')["plants"] == []  # nothing complete


def test_a_box_never_starts_the_answer_list():
    values, found, closed = read_objects('noise [1, 2, 3, 4] then [' + WH % (1, 2, 30, 40) + ']')
    assert found and closed and len(values) == 1 and values[0]["species"] == "Waterhemp"


def test_looping_answer_like_the_q4_k_m():
    """The same plant repeated until the token limit, with 1-unit box jitter, then a cut mid-object."""
    loop = [WH % (288 + (i % 2), 274, 628, 672) for i in range(40)] + [WH % (40, 40, 140, 160)] * 3
    r = parse("[" + ", ".join(loop) + ', {"species": "Water')
    assert plants(r) == [("Waterhemp", "Vegetative", [288, 274, 628, 672]),
                         ("Waterhemp", "Vegetative", [40, 40, 140, 160])]
    assert not r["list_closed"] and r["model_objects"] == 43
    assert len(r["dropped"]) == 41 and {d["code"] for d in r["dropped"]} == {"duplicate"}


def test_duplicate_threshold():
    a, b = [0, 0, 100, 100], [0, 0, 100, 111]  # IoU 0.9009 -> duplicate
    c = [0, 0, 100, 112]                       # IoU 0.893 -> a second plant
    assert iou(a, b) >= 0.9 > iou(a, c)
    assert len(parse("[" + WH % tuple(a) + ", " + WH % tuple(b) + "]")["plants"]) == 1
    assert len(parse("[" + WH % tuple(a) + ", " + WH % tuple(c) + "]")["plants"]) == 2


def test_same_box_other_species_is_not_a_duplicate():
    t = "[" + WH % (0, 0, 100, 100) + ', {"species": "Burclover", "stage": "Vegetative", "box": [0, 0, 100, 100]}]'
    assert [p["species"] for p in parse(t)["plants"]] == ["Waterhemp", "Burclover"]


def test_cap_keeps_the_10_largest_and_orders_by_species_then_size():
    boxes = [(i * 60, 0, i * 60 + 10 + i, 50) for i in range(12)]  # widths 10..21, distinct, no overlap
    bc = '{"species": "Burclover", "stage": "Vegetative", "box": [0, 900, 50, 990]}'
    t = "[" + ", ".join(WH % b for b in boxes) + ", " + bc + ", " + WH % (0, 600, 400, 900) + "]"
    r = parse(t)
    wh = [p for p in r["plants"] if p["species"] == "Waterhemp"]
    assert len(wh) == 10 and wh[0]["box"] == [0, 600, 400, 900]  # largest first
    widths = [p["box"][2] - p["box"][0] for p in wh[1:]]
    assert widths == sorted(widths, reverse=True) and min(widths) == 13  # 13 plants: the 3 smallest (10-12) dropped
    assert [p["species"] for p in r["plants"]] == ["Waterhemp"] * 10 + ["Burclover"]
    assert [d["code"] for d in r["dropped"]] == ["over_cap"] * 3


def test_unknown_species_dropped_strict_names():
    for name in ("Dandelion", "waterhemp", "Waterhemp "):
        r = parse('[{"species": "' + name + '", "stage": "Vegetative", "box": [1, 2, 3, 4]}]')
        assert r["plants"] == [] and r["dropped"][0]["code"] == "unknown_species"


def test_invalid_stage_becomes_uncertain_with_a_note():
    r = parse('[{"species": "Waterhemp", "stage": "Big", "box": [1, 2, 30, 40]}]')
    assert plants(r) == [("Waterhemp", "Uncertain", [1, 2, 30, 40])] and "Big" in r["notes"][0]


def test_boxes_clipped_or_dropped():
    r = parse('[{"species": "Waterhemp", "stage": "Vegetative", "box": [-5, 0, 1200, 10]},'
              ' {"species": "Burclover", "stage": "Vegetative", "box": [500, 2, 400, 4]},'
              ' {"species": "Burclover", "stage": "Vegetative", "box": [1, 2, "x", 4]},'
              ' {"species": "Burclover", "stage": "Vegetative", "box": [1200, 0, 1300, 10]}]')
    assert plants(r) == [("Waterhemp", "Vegetative", [0, 0, 1000, 10])] and "clipped" in r["notes"][0]
    assert [d["code"] for d in r["dropped"]] == ["empty_box", "bad_box", "empty_box"]


def test_nonfinite_numbers_and_non_objects():
    r = parse('[{"species": "Waterhemp", "stage": "Vegetative", "box": [0, 0, NaN, 5]}]')
    assert r["plants"] == []
    r = parse("[" + WH % (1, 2, 30, 40) + ', "Waterhemp"]')
    assert len(r["plants"]) == 1 and r["dropped"][0]["code"] == "not_object"


def test_extra_keys_kept_with_note():
    r = parse('[{"species": "Waterhemp", "stage": "Vegetative", "box": [1, 2, 30, 40], "x": 1}]')
    assert len(r["plants"]) == 1 and "extra keys" in r["notes"][0]


def test_clean_answer_is_the_model_format():
    t = "[" + WH % (1, 2, 30, 40) + ", " + WH % (1, 2, 30, 40) + ', {"spec'
    assert json.loads(clean_answer(t)) == [{"species": "Waterhemp", "stage": "Vegetative", "box": [1, 2, 30, 40]}]
