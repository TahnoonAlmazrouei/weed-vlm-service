import io
import json

import numpy as np
import pytest
from PIL import Image

from app.boxes import to_pixels
from app.config import Settings


class FakeLLM:
    """answer: model text (str), an app.llm.Answer (e.g. cut_off=True) or an exception to raise."""

    def __init__(self, answer='[{"species": "Waterhemp", "stage": "Vegetative", "box": [100, 200, 500, 800]}]'):
        self.answer_text = answer
        self.seen = []

    def answer(self, jpeg):
        from app.llm import Answer
        self.seen.append(jpeg)
        if isinstance(self.answer_text, Exception):
            raise self.answer_text
        return self.answer_text if isinstance(self.answer_text, Answer) else Answer(self.answer_text, False, 30)

    def ask(self, jpeg, question):
        from app.llm import Answer
        self.seen.append((jpeg, question))
        return Answer(self.ask_text)

    def ready(self):
        return True


class FakeSam:
    """Mask = the box itself, so tests can check mapping and areas exactly."""

    def masks(self, image_rgb, boxes_px, cleanup=None):
        h, w = image_rgb.shape[:2]
        out = []
        for x1, y1, x2, y2 in boxes_px:
            m = np.zeros((h, w), bool)
            m[int(y1):int(y2), int(x1):int(x2)] = True
            out.append(m)
        return out


def jpeg_bytes(w, h, orientation=None, color=(40, 120, 40), right_color=None):
    """Plain photo (green by default); right_color paints the right half another colour."""
    im = Image.new("RGB", (w, h), color)
    if right_color:
        im.paste(right_color, (w // 2, 0, w, h))
    buf = io.BytesIO()
    if orientation:
        exif = Image.Exif()
        exif[0x0112] = orientation
        im.save(buf, format="JPEG", exif=exif.tobytes())
    else:
        im.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture
def make_client():
    from fastapi.testclient import TestClient

    from app.main import create_app

    def make(answer=None, sam="fake"):
        sam = FakeSam() if sam == "fake" else sam
        llm = FakeLLM() if answer is None else FakeLLM(answer)
        return TestClient(create_app(Settings(), llm=llm, sam=sam, load_sam=False)), llm
    return make


@pytest.fixture
def schema():
    from pathlib import Path
    return json.loads((Path(__file__).resolve().parents[1] / "docs/contract_v2.schema.json").read_text())


__all__ = ["FakeLLM", "FakeSam", "jpeg_bytes", "to_pixels"]
