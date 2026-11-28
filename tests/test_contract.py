"""POST /analyze, schema v2 (service 2.0.0): numbered plants, per-species summary, summary, debug."""

import base64
import io
import sys
from pathlib import Path

import jsonschema
import numpy as np
from conftest import jpeg_bytes
from PIL import Image

from app import rle
from app.llm import Answer, LLMError
from app.pipeline import IMPACT_WARNING_DRAFT, LIMITS_WARNING, NO_WEEDS_TEXT

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "client"))
from weed_client import decode_rle  # noqa: E402

WH = '{"species": "Waterhemp", "stage": "%s", "box": [%d, %d, %d, %d]}'
BC = '{"species": "Burclover", "stage": "Uncertain", "box": [600, 100, 900, 400]}'


def post(client, data, mode="rle"):
    return client.post(f"/analyze?return_mask={mode}", files={"image": ("p.jpg", data, "image/jpeg")})


def test_analyze_schema_and_mapping(make_client, schema):
    client, llm = make_client()
    r = post(client, jpeg_bytes(4032, 3024))
    assert r.status_code == 200
    a = r.json()
    jsonschema.validate(a, schema)
    assert a["schema_version"] == "2" and a["model_version"] == "weed_vlm_v2-Q4_K_M + weed_vlm_v5_to_pilot_diff-lora"
    assert a["image"] == {"width": 4032, "height": 3024, "exif_rotated": False}
    p = a["plants"][0]
    assert p["number"] == 1 and p["species"] == "Waterhemp" and p["scientific_name"] == "Amaranthus tuberculatus"
    assert p["box_0_1000"] == [100, 200, 500, 800] and p["box_xyxy"] == [403, 604, 2016, 2420]
    mask = rle.decode(p["mask"])
    assert mask.shape == (3024, 4032) and int(mask.sum()) == p["mask_area_px"]
    ys, xs = np.nonzero(mask)  # fake SAM mask = the box, run at 784x588 and scaled back up
    assert abs(xs.min() - 403) <= 6 and abs(xs.max() + 1 - 2016) <= 6 and abs(ys.max() + 1 - 2419) <= 6
    assert decode_rle(p["mask"])[700][1000] == int(mask[700, 1000])
    s = a["species_summary"][0]
    assert s["count"] == 1 and s["count_by_stage"] == {"Vegetative": 1, "Flowering_Seeding": 0, "Uncertain": 0}
    assert s["most_advanced_stage"] == "Vegetative" and s["plant_numbers"] == [1]
    assert s["impact"]["stage"] == "Vegetative" and s["impact"]["text"]
    assert s["impact"]["impact_status"] == "needs_check"
    assert a["summary"] == {"weeds_found": True, "plant_count": 1, "species_count": 1,
                            "text": "1 weed plant of 1 species found: 1 Waterhemp."}
    assert LIMITS_WARNING in a["warnings"] and IMPACT_WARNING_DRAFT in a["warnings"]
    assert a["debug"]["answer_complete"] and not a["debug"]["cut_off"] and a["debug"]["dropped"] == []
    with Image.open(io.BytesIO(llm.seen[0])) as im:  # model saw the builder-sized image
        assert im.size == (784, 588)


def test_numbered_plants_and_species_summary(make_client, schema):
    answer = ("[" + ", ".join([WH % ("Vegetative", 100, 100, 300, 300), BC,
                               WH % ("Flowering_Seeding", 500, 500, 600, 600),
                               WH % ("Uncertain", 700, 700, 720, 720)]) + "]")
    client, _ = make_client(answer)
    a = post(client, jpeg_bytes(1000, 1000), "none").json()
    jsonschema.validate(a, schema)
    assert [(p["number"], p["species"], p["stage"]) for p in a["plants"]] == [
        (1, "Waterhemp", "Vegetative"), (2, "Waterhemp", "Flowering_Seeding"), (3, "Waterhemp", "Uncertain"),
        (4, "Burclover", "Uncertain")]  # grouped by species (first appearance), largest box first
    wh, bc = a["species_summary"]
    assert wh["count"] == 3 and wh["count_by_stage"] == {"Vegetative": 1, "Flowering_Seeding": 1, "Uncertain": 1}
    assert wh["most_advanced_stage"] == "Flowering_Seeding" and wh["impact"]["stage"] == "Flowering_Seeding"
    assert wh["plant_numbers"] == [1, 2, 3] and bc["plant_numbers"] == [4] and bc["most_advanced_stage"] == "Uncertain"
    assert a["summary"]["text"] == "4 weed plants of 2 species found: 3 Waterhemp, 1 Burclover."


def test_weed_free_answer(make_client, schema):
    client, _ = make_client("[]")
    a = post(client, jpeg_bytes(640, 480)).json()
    jsonschema.validate(a, schema)
    assert a["plants"] == [] and a["species_summary"] == []
    assert a["summary"] == {"weeds_found": False, "plant_count": 0, "species_count": 0, "text": NO_WEEDS_TEXT}
    assert NO_WEEDS_TEXT == "No weeds found."
    assert a["warnings"] == [LIMITS_WARNING]


def test_looping_cut_off_answer_is_rescued(make_client, schema):
    loop = ", ".join([WH % ("Vegetative", 288, 274, 628, 672)] * 30 + [WH % ("Vegetative", 10, 10, 90, 90)])
    client, _ = make_client(Answer("[" + loop + ', {"species": "Waterhemp", "sta', cut_off=True, new_tokens=1024))
    a = post(client, jpeg_bytes(640, 480), "none").json()
    jsonschema.validate(a, schema)
    assert [p["box_0_1000"] for p in a["plants"]] == [[288, 274, 628, 672], [10, 10, 90, 90]]
    d = a["debug"]
    assert d["cut_off"] and not d["answer_complete"] and d["model_objects"] == 31 and d["new_tokens"] == 1024
    assert len(d["dropped"]) == 29 and all(x["code"] == "duplicate" for x in d["dropped"])
    assert any("cut off" in w and "2 complete plants" in w for w in a["warnings"])
    assert any("29 duplicate plant" in w for w in a["warnings"])


def test_messy_answers(make_client, schema):
    answer = ('[{"species": "Waterhemp", "stage": "Big", "box": [1, 2, 300, 400]},'
              ' {"species": "Dandelion", "stage": "Vegetative", "box": [1, 2, 3, 4]},'
              ' {"species": "Burclover", "stage": "Vegetative", "box": [9, 9, 1, 1]},'
              ' {"species": "Burclover", "stage": "Vegetative", "box": [900, 900, 1100, 1000]}]')
    client, _ = make_client(answer)
    a = post(client, jpeg_bytes(640, 480)).json()
    jsonschema.validate(a, schema)
    assert [(p["species"], p["stage"], p["box_0_1000"]) for p in a["plants"]] == [
        ("Waterhemp", "Uncertain", [1, 2, 300, 400]), ("Burclover", "Vegetative", [900, 900, 1000, 1000])]
    assert [x["code"] for x in a["debug"]["dropped"]] == ["unknown_species", "empty_box"]
    assert len(a["debug"]["notes"]) == 2 and a["plants"][1]["box_xyxy"] == [576, 432, 640, 480]


def test_not_json(make_client, schema):
    client, _ = make_client("I cannot see any weeds.")
    a = post(client, jpeg_bytes(640, 480)).json()
    jsonschema.validate(a, schema)
    assert a["plants"] == [] and any("not a readable JSON list" in w for w in a["warnings"])


def test_mask_modes(make_client, schema):
    client, _ = make_client()
    a = post(client, jpeg_bytes(640, 480), "none").json()
    jsonschema.validate(a, schema)
    assert a["plants"][0]["mask"] is None and a["plants"][0]["mask_area_px"] > 0
    a = post(client, jpeg_bytes(640, 480), "png").json()
    jsonschema.validate(a, schema)
    with Image.open(io.BytesIO(base64.b64decode(a["plants"][0]["mask"]["data"]))) as im:
        assert im.size == (640, 480)
    assert post(client, jpeg_bytes(64, 64), "zip").status_code == 422


def test_exif_rotated_photo_reports_upright_frame(make_client, schema):
    client, _ = make_client()
    a = post(client, jpeg_bytes(4032, 3024, orientation=6)).json()
    jsonschema.validate(a, schema)
    assert a["image"] == {"width": 3024, "height": 4032, "exif_rotated": True}
    assert a["plants"][0]["box_xyxy"] == [302, 806, 1512, 3226]


def test_errors(make_client):
    client, _ = make_client()
    assert post(client, b"not an image").status_code == 400
    client, _ = make_client(LLMError("down"))
    assert post(client, jpeg_bytes(64, 64)).status_code == 502


def test_without_sam(make_client, schema):
    client, _ = make_client(sam=None)
    a = post(client, jpeg_bytes(640, 480)).json()
    jsonschema.validate(a, schema)
    assert a["plants"][0]["mask"] is None and a["plants"][0]["mask_area_px"] is None
    assert any("SAM_ENABLED" in w for w in a["warnings"])


def test_info_endpoints(make_client):
    client, _ = make_client()
    assert client.get("/health").json()["llm"] is True
    v = client.get("/version").json()
    assert v["service_version"] == "2.3.2" and v["schema_version"] == "2"
    assert v["model_version"] == "weed_vlm_v2-Q4_K_M + weed_vlm_v5_to_pilot_diff-lora"
    assert v["prompt"].endswith("bounding box of each plant.") and v["max_new_tokens"] == 1024
    assert v["max_plants_per_species"] == 10 and v["mask_cleanup"] is False and v["dry_sampler"] is None
    assert len(client.get("/species").json()["species"]) == 20
    assert client.get("/docs").status_code == 200
