"""POST /describe (service 2.0.0): per-species text with impact text and source, legend, numbered overlay; GET /ui."""

import base64
import io

import jsonschema
import numpy as np
import pytest
from conftest import jpeg_bytes
from PIL import Image

from app.config import Settings
from app.describe import (
    NO_WEEDS_TEXT,
    OVERLAY_MAX_SIDE,
    legend,
    numbers_text,
    overlay_png,
    paragraph,
    source_text,
    text,
)
from app.impact import ImpactTable
from app.model_io import SPECIES
from app.species import load_species

INFO = load_species()
IMPACT = ImpactTable(Settings().impact_table)
WH = '{"species": "Waterhemp", "stage": "%s", "box": [%d, %d, %d, %d]}'
BC = '{"species": "Burclover", "stage": "Uncertain", "box": [600, 100, 900, 400]}'
IMP = {"stage": "Vegetative", "text": "It competes with crops", "source_title": "Weed guide",
       "source_publisher": "Some Extension Service", "source_url": "https://x", "year": 2024,
       "impact_status": "needs_check"}


def post(client, data, query=""):
    return client.post("/describe" + query, files={"image": ("p.jpg", data, "image/jpeg")})


def row(species, numbers, stages, impact=IMP):
    by = {s: stages.count(s) for s in ("Vegetative", "Flowering_Seeding", "Uncertain")}
    top = "Flowering_Seeding" if by["Flowering_Seeding"] else "Vegetative" if by["Vegetative"] else "Uncertain"
    return {"species": species, "count": len(numbers), "count_by_stage": by, "most_advanced_stage": top,
            "plant_numbers": numbers, "impact": impact}


# ---- species table ----

def test_species_table_has_20_species_in_order():
    assert list(INFO) == SPECIES
    assert INFO["Waterhemp"] == {"display_name": "Waterhemp", "hex": "#E6001E", "rgb": (230, 0, 30)}


@pytest.mark.parametrize("species,display", [("MorningGlory", "Morning glory"), ("Rice_Sedge", "Rice sedge"),
                                             ("Congress_Grass", "Congress grass"), ("SpottedSpurge", "Spotted spurge")])
def test_display_names(species, display):
    assert INFO[species]["display_name"] == display


# ---- text template ----

def test_numbers_text():
    assert numbers_text([4]) == "plant 4"
    assert numbers_text([1, 2, 3]) == "plants 1-3"
    assert numbers_text([1, 2, 3, 5, 7, 8]) == "plants 1-3, 5, 7-8"
    assert numbers_text([1, 3], and_=True) == "plants 1 and 3"
    assert numbers_text([1, 2, 3, 5, 7, 8], and_=True) == "plants 1-3, 5, 7 and 8"
    assert numbers_text([1, 2, 3, 5, 7, 8, 9], and_=True) == "plants 1-3, 5 and 7-9"


def test_source_text():
    assert source_text(IMP) == "(Source: Weed guide, Some Extension Service, 2024.)"
    assert source_text({**IMP, "year": None}) == "(Source: Weed guide, Some Extension Service.)"


VEG = "currently in the vegetative stage (leafy, not yet flowering)."
FLO = "currently in the flowering or seeding stage."
SRC = "(Source: Weed guide, Some Extension Service, 2024.)"


def test_paragraph_one_plant_uses_v1_wording():
    assert paragraph(row("Waterhemp", [1], ["Vegetative"]), INFO) == (
        f'This is a "Waterhemp" weed (plant 1). It is {VEG} It competes with crops. {SRC}')
    assert paragraph(row("Rice_Sedge", [4], ["Flowering_Seeding"]), INFO).startswith(
        f'This is a "Rice sedge" weed (plant 4). It is {FLO} It competes')
    assert paragraph(row("MorningGlory", [1], ["Uncertain"]), INFO).startswith(
        'This is a "Morning glory" weed (plant 1). Its growth stage could not be determined from this photo. It comp')


@pytest.mark.parametrize("stage,sentence", [
    ("Vegetative", f"They are {VEG}"), ("Flowering_Seeding", f"They are {FLO}"),
    ("Uncertain", "Their growth stage could not be determined from this photo.")])
def test_paragraph_several_plants_one_stage(stage, sentence):
    assert paragraph(row("Waterhemp", [1, 2, 3], [stage] * 3), INFO) == (
        f"3 Waterhemp weeds (plants 1-3). {sentence} It competes with crops. {SRC}")


def test_paragraph_mixed_stages_one_sentence_per_stage_group():
    stages = ["Vegetative", "Flowering_Seeding", "Vegetative", "Uncertain"]
    p = paragraph(row("Waterhemp", [1, 2, 3, 4], stages, {**IMP, "stage": "Flowering_Seeding"}), INFO,
                  dict(zip([1, 2, 3, 4], stages, strict=True)))
    assert p == (f"4 Waterhemp weeds (plants 1-4). Plants 1 and 3 are {VEG} Plant 2 is {FLO} "
                 "The growth stage of plant 4 could not be determined from this photo. At its most advanced stage here "
                 f"(flowering or seeding): It competes with crops. {SRC}")


def test_text_passes_each_plants_stage_to_the_groups():
    stages = ["Flowering_Seeding", "Vegetative", "Vegetative"]
    plants = [{"number": n, "species": "Waterhemp", "stage": s} for n, s in zip([1, 2, 3], stages, strict=True)]
    a = {"species_summary": [row("Waterhemp", [1, 2, 3], stages, None)], "plants": plants}
    assert text(a, INFO) == f"3 Waterhemp weeds (plants 1-3). Plants 2 and 3 are {VEG} Plant 1 is {FLO}"


def test_paragraph_without_impact():
    assert paragraph(row("Waterhemp", [1], ["Vegetative"], None), INFO) == (
        f'This is a "Waterhemp" weed (plant 1). It is {VEG}')


def test_text_zero_one_two():
    assert text({"species_summary": []}, INFO) == NO_WEEDS_TEXT == "No weeds found in this photo."
    one = text({"species_summary": [row("Waterhemp", [1], ["Vegetative"])]}, INFO)
    assert "\n" not in one and "I found" not in one
    two = text({"species_summary": [row("Waterhemp", [1, 2], ["Vegetative"] * 2),
                                    row("Burclover", [3], ["Uncertain"])]}, INFO)
    assert two.split("\n\n")[0] == "I found 3 weed plants of 2 species in this photo." and len(two.split("\n\n")) == 3


def test_text_has_no_colours_codes_or_warnings():
    t = text({"species_summary": [row("Waterhemp", [1, 2], ["Vegetative"] * 2), row("Burclover", [3], ["Uncertain"])]},
             INFO)
    for banned in ("#", "red", "teal", "%", "recall", "agronomist", "_"):
        assert banned not in t


def test_impact_text_comes_from_v2_table_for_species_and_most_advanced_stage():
    for stage in ("Vegetative", "Flowering_Seeding", "Uncertain"):
        imp = IMPACT.lookup("Burclover", stage)
        p = paragraph(row("Burclover", [1], [stage], imp), INFO)
        assert imp["text"].rstrip(".") in p and p.endswith(source_text(imp))
        assert imp["text"] == IMPACT.rows[("Burclover", stage)]["impact_text"]


def test_legend():
    a = {"species_summary": [row("Rice_Sedge", [1, 2], ["Vegetative"] * 2), row("Waterhemp", [3], ["Uncertain"])]}
    assert legend(a, INFO) == [
        {"species": "Rice_Sedge", "display_name": "Rice sedge", "color_hex": "#A578A5", "count": 2,
         "plant_numbers": [1, 2]},
        {"species": "Waterhemp", "display_name": "Waterhemp", "color_hex": "#E6001E", "count": 1, "plant_numbers": [3]}]


# ---- endpoint ----

@pytest.mark.parametrize("answer,n", [("[]", 0), ("[" + WH % ("Vegetative", 100, 200, 500, 800) + "]", 1),
                                      ("[" + WH % ("Flowering_Seeding", 100, 200, 500, 800) + ", " + BC + "]", 2)])
def test_describe_endpoint(make_client, answer, n):
    client, _ = make_client(answer)
    r = post(client, jpeg_bytes(2000, 1500))
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"photo_id", "text", "legend", "overlay_png_base64", "warnings"}
    assert len(d["legend"]) == n
    assert d["text"].startswith("I found 2 ") == (n == 2) and (d["text"] == NO_WEEDS_TEXT) == (n == 0)
    assert not any(w in d["text"] for w in d["warnings"])  # warnings are separate, never inside the text
    img = Image.open(io.BytesIO(base64.b64decode(d["overlay_png_base64"])))
    assert img.format == "PNG" and img.size == (OVERLAY_MAX_SIDE, 960)


def test_describe_text_uses_the_v2_impact_table(make_client):
    client, _ = make_client("[" + WH % ("Vegetative", 100, 200, 500, 800) + "]")
    d = post(client, jpeg_bytes(640, 480)).json()
    imp = IMPACT.lookup("Waterhemp", "Vegetative")
    t = imp["text"] if imp["text"].endswith(".") else imp["text"] + "."
    assert d["text"] == f'This is a "Waterhemp" weed (plant 1). It is {VEG} {t} {source_text(imp)}'


def test_describe_overlay_colours_mask_and_draws_numbers(make_client):
    client, _ = make_client("[" + WH % ("Vegetative", 250, 250, 750, 750) + "]")
    d = post(client, jpeg_bytes(400, 300)).json()
    px = np.asarray(Image.open(io.BytesIO(base64.b64decode(d["overlay_png_base64"]))).convert("RGB")).astype(int)
    assert px.shape == (300, 400, 3)  # never enlarged
    inside, outside = px[200, 250], px[10, 10]  # inside the mask, away from the number tag vs. untouched corner
    photo = np.array([40, 120, 40])
    assert abs(outside - photo).max() <= 3
    assert abs(inside - (0.55 * photo + 0.45 * np.array([230, 0, 30]))).max() <= 4
    tag = px[78:88, 102:110]  # the number tag sits in the box's top-left corner, filled with the species colour
    assert (abs(tag - np.array([230, 0, 30])).max(axis=2) <= 3).mean() > 0.3


def test_overlay_draws_thin_dark_ring_outside_each_mask():
    photo = (40, 120, 40)
    mask = np.zeros((300, 400), bool)
    mask[100:200, 150:250] = True  # well inside its box, so box lines do not cover the mask edge
    plant = {"number": 1, "species": "Waterhemp", "box_0_1000": [100, 100, 900, 900]}
    png = overlay_png(Image.new("RGB", (400, 300), photo), {"plants": [plant]}, {1: mask}, INFO)
    row = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(int)[150]
    assert abs(row[147] - np.array(photo)).max() <= 3  # photo
    assert abs(row[149] - np.array([20, 25, 23])).max() <= 3 and abs(row[148] - np.array(photo)).max() <= 3  # ring
    assert abs(row[150] - np.array([230, 0, 30])).max() <= 3  # species-coloured edge inside the mask
    assert abs(row[251] - np.array(photo)).max() <= 3 and abs(row[250] - np.array([20, 25, 23])).max() <= 3


def test_describe_include_analysis_is_schema_v2(make_client, schema):
    client, _ = make_client()
    d = post(client, jpeg_bytes(640, 480), "?include=analysis").json()
    jsonschema.validate(d["analysis"], schema)
    assert d["analysis"]["plants"][0]["mask"] is None and d["analysis"]["plants"][0]["mask_area_px"] > 0
    assert d["plant_check"] == [{"number": 1, "species": "Waterhemp", "passed": True, "green_pct": 100.0}]


def test_describe_errors_match_analyze(make_client):
    from app.llm import LLMError
    client, _ = make_client()
    assert post(client, b"not an image").status_code == 400
    assert post(client, jpeg_bytes(64, 64), "?include=bogus").status_code == 422
    client, _ = make_client(LLMError("down"))
    assert post(client, jpeg_bytes(64, 64)).status_code == 502


def test_ui_page(make_client):
    client, _ = make_client()
    r = client.get("/ui")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    for s in ('capture="environment"', "getUserMedia", "describe?include=analysis", "Analyze",
              "d.legend", "color_hex", "item.count", "item.plant_numbers"):
        assert s in r.text
    assert "http://" not in r.text.replace("http://localhost:8000/ui", "")  # no external resources
    assert "About this model" in r.text and "Good to know" in r.text
    assert "d.warnings" not in r.text  # warnings are not shown under the text
    # 2.3.1: no JSON block on the page (the JSON stays in the API answer); Emerson quote in the footer
    assert "Details (JSON)" not in r.text and 'id="json"' not in r.text
    assert "A plant whose virtues have not yet been discovered." in r.text and "Ralph Waldo Emerson, 1878" in r.text
    assert "Photos never leave it" not in r.text


def test_ui_footer_chase(make_client):
    """2.3.2 footer: a quote over an inline-SVG chase band (no images or libraries), static under reduced motion."""
    client, _ = make_client()
    html = client.get("/ui").text
    for s in ('id="chase"', 'class="field"', '<svg class="weed"', '<svg class="farmer"', 'aria-live="off"',
              "IntersectionObserver", "updatePlaybackRate", 'chase.cue(weedFree ? "stroll" : "catch")',
              "The nation that destroys its soil destroys itself.", "Franklin D. Roosevelt, 1937",
              "There can be no life without soil and no soil without life.", "Charles E. Kellogg, 1938",
              "About this model", 'href="docs"'):
        assert s in html, s
    reduced = html.split("@media (prefers-reduced-motion: reduce)")[1].split("</style>")[0]
    no_anim = ".chase *, .chase *::before, .chase *::after { animation: none !important; transition: none !important; }"
    assert no_anim in reduced
    assert "if (!reduceMotion.matches) showQuote(0);" in html  # the quote stays plain text under reduced motion
    assert "<img" not in html.split('id="chase"')[1].split("</footer>")[0]


def test_ui_page_v220(make_client):
    """2.2.0 page: analyze and ask on one page; sample photos and icon served from /static (works offline)."""
    client, _ = make_client()
    html = client.get("/ui").text
    for s in ('fetch("ask"', "photo_id", "Checked against the detector", "aria-live", "prefers-reduced-motion",
              "prefers-color-scheme", "static/samples/sample-1.jpg", "Try again", "No weeds found"):
        assert s in html
    for i in (1, 2, 3):
        r = client.get(f"/static/samples/sample-{i}.jpg")
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert client.get("/static/favicon.svg").status_code == 200
    assert "/static/samples/sample-1.jpg" not in client.get("/openapi.json").text  # not part of the API


def test_python_client_describe(make_client, tmp_path, monkeypatch):
    """client/weed_client.py builds the same multipart request; route it to the test app."""
    import urllib.request

    from weed_client import WeedClient

    client, _ = make_client()
    photo = tmp_path / "p.jpg"
    photo.write_bytes(jpeg_bytes(640, 480))

    def fake_urlopen(req, timeout):
        r = client.post(req.full_url.replace("http://test", ""), content=req.data, headers=dict(req.header_items()))

        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        return R(r.content)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    d = WeedClient("http://test").describe(photo, include_analysis=True)
    assert d["legend"] == [{"species": "Waterhemp", "display_name": "Waterhemp", "color_hex": "#E6001E", "count": 1,
                            "plant_numbers": [1]}]
    assert d["analysis"]["plants"][0]["number"] == 1
