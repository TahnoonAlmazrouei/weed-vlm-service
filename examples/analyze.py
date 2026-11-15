"""Usage: python examples/analyze.py photo.jpg [http://localhost:8000]"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "client"))
from weed_client import WeedClient, decode_rle  # noqa: E402

url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000"
answer = WeedClient(url).analyze(sys.argv[1])
print(f"{answer['image']['width']}x{answer['image']['height']} px, model {answer['model_version']}, "
      f"{answer['timings_ms']['total']:.0f} ms")
print(answer["summary"]["text"])
for p in answer["plants"]:
    area = sum(map(sum, decode_rle(p["mask"]))) if p["mask"] else 0
    print(f"  {p['number']:>2}. {p['species']} ({p['stage']}) box {p['box_xyxy']} mask {area} px")
for s in answer["species_summary"]:
    print(f"- {s['count']} {s['species']} ({s['scientific_name']}), most advanced stage {s['most_advanced_stage']}")
    if s["impact"]:
        print(f"  {s['impact']['text']} [{s['impact']['source_publisher']}, {s['impact']['impact_status']}]")
for w in answer["warnings"]:
    print("warning:", w)
