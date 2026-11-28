"""Render architecture.svg to PNG with Chromium (viewport 1560x905, deviceScaleFactor 2), from this folder:
  python3 make_architecture.py public.json && python3 render.py architecture.svg ../../docs/images/architecture.png"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
src, dst = Path(sys.argv[1]).resolve(), sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1560, 'height': 905}, device_scale_factor=2)
    pg.goto(src.as_uri()); pg.wait_for_timeout(500)
    print('fonts:', pg.evaluate("document.fonts.check('16px Inter')"))
    pg.screenshot(path=dst); b.close()
