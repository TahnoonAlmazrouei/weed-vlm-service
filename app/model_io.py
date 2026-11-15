"""Everything that must match training exactly: species list, prompt, generation settings, photo resize.

Sources (SGP repo): data/vlm_weed_v2/build.py (photo_size, LANCZOS, JPEG q93 4:4:4), data/vlm_weed_v4_qwen3/build.py
(v2 prompt NEW_PROMPT: "... bounding box of each plant."; at most 10 plants per species), kit_8b_v5 predict path
(greedy decoding), Stage 8 Step 2 gate (llama-server message layout: image, then "\\n" + prompt; no system message).
"""

import io
import math

from PIL import Image, ImageOps

SPECIES = [
    "MorningGlory", "Goosegrass", "Creeping thistle", "Small geranium", "German chamomile",
    "Ragweed", "Thorn apple", "Waterhemp", "SpottedSpurge", "Carpetweed",
    "White goosefoot", "Hybrid goosefoot", "Cockspur grass", "Red-root amaranth", "Benghal Dayflower",
    "Burclover", "Rice_Sedge", "Common_Mallow", "Congress_Grass", "Horse_Purslane",
]
STAGES = ["Vegetative", "Flowering_Seeding", "Uncertain"]

PHOTO_PROMPT = (
    "Find the weeds in this photo. For each weed species, give the species, growth stage "
    "(Vegetative, Flowering_Seeding or Uncertain) and bounding box of each plant."
)
MAX_NEW_TOKENS = 1024  # normal answers on val_select_300 stay under ~680 tokens; a looping answer is cut here
GENERATION = dict(temperature=0, top_k=1, top_p=1.0, min_p=0.0, repeat_penalty=1.0, seed=42, max_tokens=MAX_NEW_TOKENS)
# llama.cpp DRY sampler, llama.cpp's documented example values (dry_multiplier 0.8, base 1.75, allowed length 2,
# penalty window 4096 = the whole -c 4096 context (b12169 rejects -1), default sequence breakers). Only when
# Settings.llm_dry is on.
DRY = dict(dry_multiplier=0.8, dry_base=1.75, dry_allowed_length=2, dry_penalty_last_n=4096)


def photo_size(native_size):
    """Copy of data/vlm_weed_v2/build.py photo_size: longest side 784, short side a multiple of 28."""
    w, h = native_size
    short = max(28, min(784, 28 * math.floor(28 * min(w, h) / max(w, h) + 0.5)))
    return (784, short) if w >= h else (short, 784)


class BadImage(ValueError):
    pass


def load_upright(data: bytes):
    """Decode, rotate upright from EXIF (approved service decision), RGB. Returns (image, exif_rotated)."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.load()
            rotated = _orientation(im) not in (None, 1)  # EXIF orientation 2-8: rotate and/or mirror
            upright = ImageOps.exif_transpose(im)
            return upright.convert("RGB"), rotated
    except (OSError, SyntaxError, ValueError) as e:
        raise BadImage(f"Cannot read image: {e}") from e


def _orientation(im):
    try:
        return im.getexif().get(0x0112)
    except Exception:  # noqa: BLE001 - broken EXIF is treated as no rotation
        return None


def model_jpeg(rgb: Image.Image):
    """Resize exactly as the dataset builder did and encode the JPEG bytes the model sees."""
    target = photo_size(rgb.size)
    with rgb.resize(target, Image.Resampling.LANCZOS) as resized:
        buf = io.BytesIO()
        resized.save(buf, format="JPEG", quality=93, subsampling=0)
    return buf.getvalue(), target
