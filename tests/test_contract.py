import base64
import io
import sys
from pathlib import Path

import jsonschema
import numpy as np
from conftest import jpeg_bytes
from PIL import Image

from app import rle
from app.llm import LLMError
from app.pipeline import IMPACT_WARNING, NO_WEEDS_WARNING

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "client"))
from weed_client import decode_rle  # noqa: E402


def post(client, data, mode="rle"):
    return client.post(f"/analyze?return_mask={mode}", files={"image": ("p.jpg", data, "image/jpeg")})


def test_analyze_contract_and_mapping(make_client, schema):
    client, llm = make_client()
    r = post(client, jpeg_bytes(4032, 3024))
    assert r.status_code == 200
    a = r.json()
    jsonschema.validate(a, schema)
    d = a["detections"][0]
    assert a["image"] == {"width": 4032, "height": 3024, "exif_rotated": False}
    assert d["species"] == "Waterhemp" and d["box_0_1000"] == [100, 200, 500, 800]
    assert d["box_xyxy"] == [403, 604, 2016, 2420]
    assert d["impact"]["impact_status"] == "checked"
    mask = rle.decode(d["mask"])
    assert mask.shape == (3024, 4032) and int(mask.sum()) == d["mask_area_px"]
    ys, xs = np.nonzero(mask)  # fake SAM mask = the box, run at 784x588 and scaled back up
    assert abs(xs.min() - 403) <= 6 and abs(xs.max() + 1 - 2016) <= 6 and abs(ys.max() + 1 - 2419) <= 6
    assert NO_WEEDS_WARNING in a["warnings"] and IMPACT_WARNING in a["warnings"]
    assert IMPACT_WARNING == "Impact sentences are sourced and reviewed by the author, not by an agronomist."
    assert "plant_check" not in d  # contract v1 has no such field
    with Image.open(io.BytesIO(llm.seen[0])) as im:  # model saw the builder-sized image
        assert im.size == (784, 588)
    assert decode_rle(d["mask"])[700][1000] == int(mask[700, 1000])


def test_exif_rotated_photo_reports_upright_frame(make_client, schema):
    client, _ = make_client()
    a = post(client, jpeg_bytes(4032, 3024, orientation=6)).json()
    jsonschema.validate(a, schema)
    assert a["image"] == {"width": 3024, "height": 4032, "exif_rotated": True}
    assert a["detections"][0]["box_xyxy"] == [302, 806, 1512, 3226]


def test_mask_modes(make_client, schema):
    client, _ = make_client()
    a = post(client, jpeg_bytes(640, 480), "none").json()
    jsonschema.validate(a, schema)
    assert a["detections"][0]["mask"] is None and a["detections"][0]["mask_area_px"] > 0
    a = post(client, jpeg_bytes(640, 480), "png").json()
    jsonschema.validate(a, schema)
    with Image.open(io.BytesIO(base64.b64decode(a["detections"][0]["mask"]["data"]))) as im:
        assert im.size == (640, 480)
    assert post(client, jpeg_bytes(64, 64), "zip").status_code == 422


def test_messy_answers(make_client, schema):
    answer = ('[{"species": "Waterhemp", "stage": "Vegetative", "box": [1, 2, 3, 4]},'
              ' {"species": "Waterhemp", "stage": "Uncertain", "box": [5, 6, 7, 8]},'
              ' {"species": "Dandelion", "stage": "Vegetative", "box": [1, 2, 3, 4]},'
              ' {"species": "Burclover", "stage": "Big", "box": [9, 9, 1, 1]}]')
    client, _ = make_client(answer)
    a = post(client, jpeg_bytes(640, 480)).json()
    jsonschema.validate(a, schema)
    assert [d["species"] for d in a["detections"]] == ["Waterhemp", "Burclover"]
    burclover = a["detections"][1]
    assert burclover["stage"] is None and burclover["box_xyxy"] is None and burclover["mask"] is None
    assert any("Dandelion" in w for w in a["warnings"]) and any("repeated" in w for w in a["warnings"])


def test_not_json_and_empty(make_client, schema):
    for answer in ("I cannot see any weeds.", "[]"):
        client, _ = make_client(answer)
        a = post(client, jpeg_bytes(640, 480)).json()
        jsonschema.validate(a, schema)
        assert a["detections"] == [] and NO_WEEDS_WARNING in a["warnings"]


def test_errors(make_client):
    client, _ = make_client()
    assert post(client, b"not an image").status_code == 400
    client, _ = make_client(LLMError("down"))
    assert post(client, jpeg_bytes(64, 64)).status_code == 502


def test_without_sam(make_client, schema):
    client, _ = make_client(sam=None)
    a = post(client, jpeg_bytes(640, 480)).json()
    jsonschema.validate(a, schema)
    assert a["detections"][0]["mask"] is None and any("SAM_ENABLED" in w for w in a["warnings"])


def test_info_endpoints(make_client):
    client, _ = make_client()
    assert client.get("/health").json()["llm"] is True
    v = client.get("/version").json()
    assert v["schema_version"] == "1" and v["model_version"] == "weed_vlm_v1-Q4_K_M"
    assert len(client.get("/species").json()["species"]) == 20
    assert client.get("/docs").status_code == 200
