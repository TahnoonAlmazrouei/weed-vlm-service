"""SAM 2.1 tiny, box prompts only, settings as SGP Stage 6 (official package rev 2b90b9f5,
multimask_output=False, default single-mask stability fallback; BF16 autocast on CUDA, FP32 on CPU).
torch / sam2 are imported lazily so the API and tests run without them."""

import numpy as np


class SamTiny:
    CONFIG = "configs/sam2.1/sam2.1_hiera_t.yaml"

    def __init__(self, checkpoint: str, device: str = "cpu"):
        import torch
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor

        if device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        self.torch = torch
        self.device = device
        torch.manual_seed(42)
        self.predictor = SAM2ImagePredictor(build_sam2(self.CONFIG, checkpoint, device=device, mode="eval"))

    def masks(self, image_rgb: np.ndarray, boxes_px):
        """One boolean mask (same size as image_rgb) per float xyxy pixel box."""
        if not boxes_px:
            return []
        torch = self.torch
        autocast = torch.autocast("cuda", dtype=torch.bfloat16) if self.device == "cuda" else _null()
        out = []
        with torch.inference_mode(), autocast:
            self.predictor.set_image(image_rgb)
            for box in boxes_px:
                m, _, _ = self.predictor.predict(box=np.asarray(box, dtype=np.float32), point_coords=None,
                                                 point_labels=None, mask_input=None, multimask_output=False)
                out.append(np.asarray(m[0], dtype=bool))
        return out


class _null:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False
