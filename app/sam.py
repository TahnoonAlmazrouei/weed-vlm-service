"""SAM 2.1 tiny, box prompts only (official package rev 2b90b9f5; BF16 autocast on CUDA, FP32 on CPU).
One mask per numbered plant, from its box, on the image the model saw.
  cleanup=False (default, as service 1.x): multimask_output=False, SAM's own single mask, no clean-up
  cleanup=True  (optional, SAM_CLEANUP=1): 3 candidates per box, best predicted score, then app.masks.clean (cut
                to the box + margin, one plant per pixel, specks removed, small holes filled). Not the default: on
                val_select_300 it was not better than the single mask against the per-plant gold masks (gold boxes:
                mean IoU 0.775 vs 0.782; model boxes: 0.830 vs 0.830).
torch / sam2 are imported lazily so the API and tests run without them."""

import numpy as np

from .masks import clean


class SamTiny:
    CONFIG = "configs/sam2.1/sam2.1_hiera_t.yaml"

    def __init__(self, checkpoint: str, device: str = "cpu", cleanup: bool = False):
        import torch
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor

        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.torch = torch
        self.device = device
        self.cleanup = cleanup
        torch.manual_seed(42)
        self.predictor = SAM2ImagePredictor(build_sam2(self.CONFIG, checkpoint, device=device, mode="eval"))

    def masks(self, image_rgb: np.ndarray, boxes_px, cleanup: bool | None = None):
        """One boolean mask (same size as image_rgb) per float xyxy pixel box."""
        if not boxes_px:
            return []
        cleanup = self.cleanup if cleanup is None else cleanup
        torch = self.torch
        autocast = torch.autocast("cuda", dtype=torch.bfloat16) if self.device == "cuda" else _null()
        out = []
        with torch.inference_mode(), autocast:
            self.predictor.set_image(image_rgb)
            for box in boxes_px:
                b = np.asarray(box, dtype=np.float32)
                if cleanup:
                    lg, scores, _ = self.predictor.predict(box=b, multimask_output=True, return_logits=True)
                    out.append(np.asarray(lg[int(np.argmax(scores))], np.float32))
                else:
                    m, _, _ = self.predictor.predict(box=b, point_coords=None, point_labels=None, mask_input=None,
                                                     multimask_output=False)
                    out.append(np.asarray(m[0], dtype=bool))
        return clean(out, [list(map(float, b)) for b in boxes_px]) if cleanup else out


class _null:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False
