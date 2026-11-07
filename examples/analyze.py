"""Usage: python examples/analyze.py photo.jpg [http://localhost:8000]"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "client"))
from weed_client import WeedClient, decode_rle  # noqa: E402

url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000"
answer = WeedClient(url).analyze(sys.argv[1])
print(f"{answer['image']['width']}x{answer['image']['height']} px, model {answer['model_version']}, "
      f"{answer['timings_ms']['total']:.0f} ms")
for d in answer["detections"]:
    area = sum(map(sum, decode_rle(d["mask"]))) if d["mask"] else 0
    print(f"- {d['species']} ({d['stage']}) box {d['box_xyxy']} mask {area} px")
    if d["impact"]:
        print(f"  {d['impact']['sentence']} [{d['impact']['impact_status']}]")
for w in answer["warnings"]:
    print("warning:", w)
