"""Box mapping. The model answers in 0-1000 relative to the full image, so the same box maps to any
resolution of that image (score_vlm.convert_box semantics: x * width / 1000)."""

import math


def to_pixels(box_0_1000, width, height):
    """0-1000 box -> float pixel box in an image of (width, height)."""
    return [box_0_1000[i] * (width, height)[i % 2] / 1000 for i in range(4)]


def to_int_pixels(box_0_1000, width, height):
    """Integer xyxy box for clients: outward rounding, clipped, half-open."""
    x1, y1, x2, y2 = to_pixels(box_0_1000, width, height)
    return [max(0, math.floor(x1)), max(0, math.floor(y1)), min(width, math.ceil(x2)), min(height, math.ceil(y2))]
