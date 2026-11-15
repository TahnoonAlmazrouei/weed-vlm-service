"""Tiny dependency-free Python client for the Weed VLM service (schema v2, service 2.x).

    from weed_client import WeedClient, decode_rle
    client = WeedClient("http://localhost:8000")
    answer = client.analyze("photo.jpg")
    print(answer["summary"]["text"])
    for p in answer["plants"]:
        print(p["number"], p["species"], p["stage"], p["box_xyxy"])
    print(client.describe("photo.jpg")["text"])
"""

import json
import mimetypes
import urllib.request
import uuid
from pathlib import Path


class WeedClient:
    def __init__(self, base_url="http://localhost:8000", timeout_s=180):
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    def _get(self, path):
        with urllib.request.urlopen(self.base_url + path, timeout=self.timeout_s) as r:
            return json.load(r)

    def health(self):
        return self._get("/health")

    def version(self):
        return self._get("/version")

    def analyze(self, photo, return_mask="rle"):
        """Full schema v2 answer: plants, species_summary, summary, warnings, debug, timings_ms."""
        return self._post_photo(f"/analyze?return_mask={return_mask}", photo)

    def describe(self, photo, include_analysis=False):
        """{"text", "legend", "overlay_png_base64", "warnings"} (+ "analysis" if include_analysis)."""
        return self._post_photo("/describe" + ("?include=analysis" if include_analysis else ""), photo)

    def _post_photo(self, path_query, photo):
        path = Path(photo)
        boundary = uuid.uuid4().hex
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{path.name}"\r\n'
                f"Content-Type: {ctype}\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(self.base_url + path_query, data=body,
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=self.timeout_s) as r:
            return json.load(r)


def decode_rle(mask):
    """mask {"format":"rle","size":[h,w],"counts":[...]} -> list of rows of 0/1 (no numpy needed)."""
    h, w = mask["size"]
    flat = [0] * (h * w)
    pos, value = 0, 0
    for c in mask["counts"]:
        if value:
            flat[pos:pos + c] = [1] * c
        pos += c
        value = 1 - value
    return [[flat[x * h + y] for x in range(w)] for y in range(h)]  # column-major -> rows


if __name__ == "__main__":
    import sys
    print(json.dumps(WeedClient(sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000")
                     .analyze(sys.argv[1], return_mask="none"), indent=2))
