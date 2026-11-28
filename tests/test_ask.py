"""POST /ask (service 2.1.0): pilot sentence, cached /describe plants as the facts, masks filtered by species."""

import pytest
from conftest import jpeg_bytes

from app import ask
from app.config import Settings
from app.impact import ImpactTable

NAMES = ask.aliases(ImpactTable(Settings().impact_table).scientific_names)
TWO = ('[{"species": "Waterhemp", "stage": "Vegetative", "box": [100, 100, 300, 300]},'
       ' {"species": "Waterhemp", "stage": "Vegetative", "box": [500, 500, 700, 700]},'
       ' {"species": "Ragweed", "stage": "Flowering_Seeding", "box": [100, 600, 300, 900]}]')


@pytest.mark.parametrize("q, want", [
    ("What weeds are in this photo?", ("describe", None)),
    ("What plants are in this image and what stage are they at?", ("describe", None)),
    ("List the weed species you can see.", ("species", None)),
    ("Is there more than one waterhemp here? How many?", ("count", "Waterhemp")),
    ("Point out the ragweed: where is it and what is its box?", ("locate", "Ragweed")),
    ("Is the spotted spurge flowering yet?", ("stage", "SpottedSpurge")),
    ("Do you see Amaranthus tuberculatus here?", ("yesno", "Waterhemp")),
])
def test_question_type(q, want):
    assert ask.question_type(q, NAMES) == want


def test_readers():
    assert ask.mentions("I see waterhemp, but no ragweed.", NAMES) == ["Waterhemp"]
    assert ask.parse_count("There are two waterhemp plants.") == 2
    assert ask.parse_count("I count at least ten.") == "10+"
    assert ask.parse_yesno("I don't see any ragweed.") is False


@pytest.mark.parametrize("q, sentence, disagree, answer, shown", [
    ("How many waterhemp plants are in this photo?", "There are two waterhemp plants.", False, None, ["Waterhemp"] * 2),
    ("How many waterhemp plants are in this photo?", "I see one waterhemp plant.", True, "I count 2 waterhemp plants.",
     ["Waterhemp"] * 2),
    ("Is there any ragweed in this photo?", "No, there is no ragweed.", True, "Yes, I see ragweed (1 plant).",
     ["Ragweed"]),
    ("Which weed species are present?", "I see waterhemp.", True, "I see waterhemp (2 plants) and ragweed (1 plant).",
     ["Waterhemp", "Waterhemp", "Ragweed"]),
    ("Describe the weeds in this image.", "Waterhemp and ragweed, vegetative.", False, None,
     ["Waterhemp", "Waterhemp", "Ragweed"]),
    ("Do you see carpetweed here?", "No, I don't see any carpetweed.", False, None, []),
])
def test_ask_endpoint(make_client, q, sentence, disagree, answer, shown):
    client, llm = make_client(TWO)
    llm.ask_text = sentence
    d = client.post("/describe", files={"image": ("p.jpg", jpeg_bytes(400, 300), "image/jpeg")}).json()
    assert all(p["mask"] is None for p in client.post("/describe?include=analysis", files={
        "image": ("p.jpg", jpeg_bytes(400, 300), "image/jpeg")}).json()["analysis"]["plants"])  # 2.0.1 output
    r = client.post("/ask", json={"photo_id": d["photo_id"], "question": q}).json()
    assert r["disagreement"] is disagree and r["model_answer"] == sentence
    assert r["answer"] == (answer or sentence)
    assert [p["species"] for p in r["plants"]] == shown
    assert all(p["mask"]["format"] == "rle" for p in r["plants"])
    assert llm.seen[-1][1] == q


def test_ask_unknown_photo(make_client):
    client, _ = make_client()
    assert client.post("/ask", json={"photo_id": "0" * 16, "question": "What weeds?"}).status_code == 404
    assert client.post("/ask", json={"photo_id": "x", "question": "What weeds?"}).status_code == 422
