from app.model_io import SPECIES
from app.parser import parse

GOOD = '[{"species": "Waterhemp", "stage": "Vegetative", "box": [437, 436, 737, 706]}]'


def test_valid_answer():
    r = parse(GOOD, SPECIES)
    assert r["format_valid"] and r["objects"][0]["species"] == "Waterhemp" and r["objects"][0]["box_valid"]


def test_code_fence_and_prose_are_tolerated():
    assert parse("```json\n" + GOOD + "\n```", SPECIES)["format_valid"]
    assert parse("Here you go: " + GOOD, SPECIES)["objects"][0]["species"] == "Waterhemp"


def test_not_a_list():
    r = parse('{"species": "Waterhemp"}', SPECIES)
    assert not r["json_list"] and r["objects"] == []


def test_empty_list_is_valid():
    r = parse("[]", SPECIES)
    assert r["format_valid"] and r["objects"] == []


def test_unknown_species_kept_but_flagged():
    r = parse('[{"species": "Dandelion", "stage": "Vegetative", "box": [1, 2, 3, 4]}]', SPECIES)
    assert not r["format_valid"] and r["objects"][0]["name_allowed"] is False


def test_strict_names_no_normalisation():
    r = parse('[{"species": "waterhemp", "stage": "Vegetative", "box": [1, 2, 3, 4]}]', SPECIES)
    assert r["objects"][0]["name_allowed"] is False


def test_invalid_box_and_stage():
    r = parse('[{"species": "Waterhemp", "stage": "Big", "box": [500, 2, 400, 4]}]', SPECIES)
    o = r["objects"][0]
    assert not o["box_valid"] and o["stage"] == "Big" and len(r["issues"]) == 2


def test_box_out_of_range_and_nonfinite():
    r = parse('[{"species": "Waterhemp", "stage": "Vegetative", "box": [0, 0, 1001, 5]}]', SPECIES)
    assert not r["objects"][0]["box_valid"]
    assert not parse('[{"species": "Waterhemp", "stage": "Vegetative", "box": [0, 0, NaN, 5]}]', SPECIES)["json_list"]


def test_extra_keys_flagged():
    r = parse('[{"species": "Waterhemp", "stage": "Vegetative", "box": [1, 2, 3, 4], "x": 1}]', SPECIES)
    assert not r["format_valid"] and r["objects"][0]["box_valid"]
