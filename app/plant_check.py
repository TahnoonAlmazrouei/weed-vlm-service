"""Plant check for /describe and /ui (not part of /analyze). Since 2.0.0 it is applied per numbered plant.
After SAM, a plant fails if fewer than MIN_GREEN_PCT % of its mask pixels are clearly green: Excess Green 2G-R-B > EXG_T
on the 784-px image the model saw (raw 0-255 RGB). Thresholds unchanged from 1.1.0, where they were chosen on VAL only
for the v1 model and one mask per species (SGP outputs/vlm_package_20261107/step6_plantcheck/NOTES.md): dropped 8 of
1,376 correct val detections (0.58%), removed 10 of 14 real no-plant photos and 5 of 8 synthetic non-plant false alarms.
They were not re-chosen for v2's per-plant masks. No area check."""

import numpy as np

EXG_T = 20
MIN_GREEN_PCT = 5.0


def green_pct(rgb: np.ndarray, mask: np.ndarray) -> float:
    """Share (%) of mask pixels with 2G-R-B > EXG_T; 0 for an empty mask."""
    px = rgb[mask].astype(np.int32)
    if not len(px):
        return 0.0
    return 100.0 * float(((2 * px[:, 1] - px[:, 0] - px[:, 2]) > EXG_T).mean())


def check(rgb: np.ndarray, mask: np.ndarray) -> dict:
    g = green_pct(rgb, mask)
    return {"passed": g >= MIN_GREEN_PCT, "green_pct": round(g, 1)}
