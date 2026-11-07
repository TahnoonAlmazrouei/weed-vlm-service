"""v1.1.0: POST /describe (fixed-template text, legend, overlay PNG) and GET /ui."""

import base64
import io
import json

import jsonschema
import numpy as np
import pytest
from conftest import jpeg_bytes
from PIL import Image

from app.config import Settings
from app.describe import OVERLAY_MAX_SIDE, legend, load_species, paragraph, text
from app.impact import ImpactTable
from app.model_io import SPECIES

INFO = load_species()
IMPACT = ImpactTable(Settings().impact_table)


def post(client, data, query=""):
    return client.post("/describe" + query, files={"image": ("p.jpg", data, "image/jpeg")})


def det(species, stage, impact=True):
    return {"species": species, "stage": stage, "box_0_1000": [100, 100, 500, 500], "mask_area_px": 1000,
            "impact": {"sentence": "It competes with crops.", "source_publisher": "Some Extension Service",
                       "impact_status": "checked"} if impact else None}


def analysis(*dets, w=1000, h=1000):
    return {"image": {"width": w, "height": h}, "detections": list(dets), "warnings": []}


# ---- species table: colours (from classes_20.csv) and display names ----

def test_species_table_has_20_species_in_order():
    assert list(INFO) == SPECIES
    assert INFO["Waterhemp"] == {"display_name": "Waterhemp", "hex": "#F21841", "rgb": (242, 24, 65)}
    for c in INFO.values():
        assert c["hex"] == "#{:02X}{:02X}{:02X}".format(*c["rgb"])


@pytest.mark.parametrize("species,display", [("MorningGlory", "Morning glory"), ("Rice_Sedge", "Rice sedge"),
                                             ("Congress_Grass", "Congress grass"), ("SpottedSpurge", "Spotted spurge"),
                                             ("Benghal Dayflower", "Benghal dayflower"),
                                             ("Common_Mallow", "Common mallow"), ("Horse_Purslane", "Horse purslane")])
def test_display_names(species, display):
    assert INFO[species]["display_name"] == display


def test_display_names_are_plain_words():
    names = [c["display_name"] for c in INFO.values()]
    assert len(set(names)) == 20
    for n in names:
        assert "_" not in n and n[0].isupper() and not any(ch.isupper() for ch in n[1:].replace("-", " ").split(" ")[0])


# ---- text template: all three stages, 0 / 1 / 2 detections ----

def test_paragraph_vegetative_exact():
    assert paragraph(det("Waterhemp", "Vegetative"), INFO) == (
        'This is a "Waterhemp" weed. It is currently in the vegetative stage (leafy, not yet flowering). '
        'It competes with crops. (Source: Some Extension Service.)')


def test_paragraph_flowering_exact():
    assert paragraph(det("Congress_Grass", "Flowering_Seeding"), INFO) == (
        'This is a "Congress grass" weed. It is currently in the flowering or seeding stage. '
        'It competes with crops. (Source: Some Extension Service.)')


def test_paragraph_uncertain_replaces_stage_sentence():
    assert paragraph(det("MorningGlory", "Uncertain"), INFO) == (
        'This is a "Morning glory" weed. Its growth stage could not be determined from this photo. '
        'It competes with crops. (Source: Some Extension Service.)')


def test_paragraph_invalid_stage_uses_uncertain_impact_row():
    imp = IMPACT.lookup("Rice_Sedge", "Uncertain")
    assert paragraph(det("Rice_Sedge", None, impact=False), INFO, IMPACT) == (
        'This is a "Rice sedge" weed. Its growth stage could not be determined from this photo. '
        f'{imp["sentence"]} (Source: {imp["source_publisher"]}.)')


def test_paragraph_without_impact_table_has_no_impact_sentence():
    assert paragraph(det("Rice_Sedge", None, impact=False), INFO) == (
        'This is a "Rice sedge" weed. Its growth stage could not be determined from this photo.')


def test_stage_words_have_no_quotes_species_name_has():
    for stage in ("Vegetative", "Flowering_Seeding", "Uncertain"):
        p = paragraph(det("Waterhemp", stage, impact=False), INFO)
        assert p.count('"') == 2 and p.startswith('This is a "Waterhemp" weed.')


def test_text_zero_one_two():
    assert text(analysis(), INFO) == "I couldn't find any of the 20 weed species I know in this photo."
    one = text(analysis(det("Waterhemp", "Vegetative")), INFO)
    assert one == paragraph(det("Waterhemp", "Vegetative"), INFO) and "\n" not in one and "I found" not in one
    two = text(analysis(det("Waterhemp", "Vegetative"), det("Burclover", "Uncertain")), INFO)
    assert two.split("\n\n") == ["I found 2 weed species in this photo.",
                                  paragraph(det("Waterhemp", "Vegetative"), INFO),
                                  paragraph(det("Burclover", "Uncertain"), INFO)]


def test_text_has_no_colours_codes_or_cover_and_no_warnings():
    t = text(analysis(det("Waterhemp", "Vegetative"), det("Burclover", "Flowering_Seeding")), INFO)
    for banned in ("#", "red", "teal", "Covers", "%", "never answers", "expert-checked", "Waterhemp |"):
        assert banned not in t


def test_impact_sentence_comes_from_table_for_species_and_stage():
    for stage in ("Vegetative", "Flowering_Seeding", "Uncertain"):
        imp = IMPACT.lookup("Burclover", stage)
        p = paragraph({"species": "Burclover", "stage": stage, "impact": imp}, INFO)
        assert imp["sentence"] in p and p.endswith(f"(Source: {imp['source_publisher']}.)")


def test_legend():
    assert legend(analysis(det("Rice_Sedge", "Vegetative"), det("Waterhemp", "Uncertain")), INFO) == [
        {"species": "Rice_Sedge", "display_name": "Rice sedge", "color_hex": "#6A00A8"},
        {"species": "Waterhemp", "display_name": "Waterhemp", "color_hex": "#F21841"}]


# ---- endpoint ----

WH = '{"species": "Waterhemp", "stage": "%s", "box": [100, 200, 500, 800]}'
BC = '{"species": "Burclover", "stage": "Uncertain", "box": [600, 100, 900, 400]}'


@pytest.mark.parametrize("answer,n", [("[]", 0), (f"[{WH % 'Vegetative'}]", 1),
                                      (f"[{WH % 'Flowering_Seeding'}, {BC}]", 2)])
def test_describe_endpoint(make_client, answer, n):
    client, _ = make_client(answer)
    r = post(client, jpeg_bytes(2000, 1500))
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"text", "legend", "overlay_png_base64", "warnings"}
    assert len(d["legend"]) == n
    assert d["text"].count("This is a ") == n and d["text"].startswith("I found 2 ") == (n == 2)
    assert any("never answers 'no weeds'" in w for w in d["warnings"])
    assert not any(w in d["text"] for w in d["warnings"])  # warnings are separate, never inside the text
    img = Image.open(io.BytesIO(base64.b64decode(d["overlay_png_base64"])))
    assert img.format == "PNG" and img.size == (OVERLAY_MAX_SIDE, 960)


def test_describe_text_uses_real_impact_table(make_client):
    client, _ = make_client(f"[{WH % 'Vegetative'}]")
    d = post(client, jpeg_bytes(640, 480)).json()
    imp = IMPACT.lookup("Waterhemp", "Vegetative")
    assert d["text"] == ('This is a "Waterhemp" weed. It is currently in the vegetative stage (leafy, not yet '
                         f'flowering). {imp["sentence"]} (Source: {imp["source_publisher"]}.)')


def test_describe_invalid_stage_gets_uncertain_impact_but_analyze_keeps_null(make_client):
    client, _ = make_client('[{"species": "Burclover", "stage": "Seedling", "box": [100, 200, 500, 800]}]')
    d = post(client, jpeg_bytes(640, 480), "?include=analysis").json()
    imp = IMPACT.lookup("Burclover", "Uncertain")
    assert d["text"].endswith(f'{imp["sentence"]} (Source: {imp["source_publisher"]}.)')
    assert d["analysis"]["detections"][0]["stage"] is None and d["analysis"]["detections"][0]["impact"] is None


def test_describe_overlay_colours_mask_and_keeps_small_photos(make_client):
    client, _ = make_client('[{"species": "Waterhemp", "stage": "Vegetative", "box": [250, 250, 750, 750]}]')
    d = post(client, jpeg_bytes(400, 300)).json()
    px = np.asarray(Image.open(io.BytesIO(base64.b64decode(d["overlay_png_base64"]))).convert("RGB")).astype(int)
    assert px.shape == (300, 400, 3)  # never enlarged
    inside, outside = px[150, 200], px[10, 10]  # centre of the mask vs. untouched corner
    photo = np.array([40, 120, 40])
    assert abs(outside - photo).max() <= 3
    expected = 0.55 * photo + 0.45 * np.array([242, 24, 65])
    assert abs(inside - expected).max() <= 4


def test_describe_include_analysis_is_contract_v1(make_client, schema):
    client, _ = make_client()
    d = post(client, jpeg_bytes(640, 480), "?include=analysis").json()
    jsonschema.validate(d["analysis"], schema)
    assert d["analysis"]["detections"][0]["mask"] is None and d["analysis"]["detections"][0]["mask_area_px"] > 0


def test_describe_errors_match_analyze(make_client):
    from app.llm import LLMError
    client, _ = make_client()
    assert post(client, b"not an image").status_code == 400
    assert post(client, jpeg_bytes(64, 64), "?include=bogus").status_code == 422
    client, _ = make_client(LLMError("down"))
    assert post(client, jpeg_bytes(64, 64)).status_code == 502


def test_analyze_unchanged_by_describe(make_client, schema):
    client, _ = make_client()
    a = client.post("/analyze", files={"image": ("p.jpg", jpeg_bytes(640, 480), "image/jpeg")}).json()
    jsonschema.validate(a, schema)
    assert set(a) == {"schema_version", "model_version", "image", "detections", "warnings", "timings_ms"}
    assert a["detections"][0]["mask"]["format"] == "rle"
    json.dumps(a)


def test_ui_page(make_client):
    client, _ = make_client()
    r = client.get("/ui")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    for s in ('capture="environment"', "getUserMedia", "describe?include=analysis", "Show details (JSON)", "Analyze",
              "d.legend", "color_hex"):
        assert s in r.text
    assert "http://" not in r.text.replace("http://localhost:8000/ui", "")  # no external resources
    assert "About this model" in r.text and "reviewed by the author, not by an agronomist" in r.text
    assert "d.warnings" not in r.text  # warnings are not shown under the text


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
    assert d["legend"] == [{"species": "Waterhemp", "display_name": "Waterhemp", "color_hex": "#F21841"}]
    assert "analysis" in d
