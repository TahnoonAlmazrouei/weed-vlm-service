"""Optional mask clean-up after SAM (service 2.0.0, SAM_CLEANUP=1; off by default because it was not better than SAM's
own mask on val_select_300; no training). Works on the model-size image (longest side 784).

For each numbered plant SAM gives 3 candidate masks for its box; the clean-up:
  1. keeps the candidate with the best SAM predicted score
  2. cuts the mask to the plant's own box plus a small margin (BOX_MARGIN of the box side, at least MIN_MARGIN_PX)
  3. gives every pixel claimed by two or more plants to one plant only: the one with the highest SAM logit there
  4. removes specks (8-connected pieces smaller than SPECK_SHARE of the mask, at least MIN_SPECK_PX) and fills
     holes up to the same size, never with pixels that belong to another plant
"""

import numpy as np

BOX_MARGIN = 0.05
MIN_MARGIN_PX = 2
SPECK_SHARE = 0.01
MIN_SPECK_PX = 16


def box_window(box_px, h, w):
    """Integer window (x1, y1, x2, y2) of a float pixel box plus the margin, clipped to the image."""
    x1, y1, x2, y2 = box_px
    mx = max(MIN_MARGIN_PX, BOX_MARGIN * (x2 - x1))
    my = max(MIN_MARGIN_PX, BOX_MARGIN * (y2 - y1))
    return (max(0, int(np.floor(x1 - mx))), max(0, int(np.floor(y1 - my))),
            min(w, int(np.ceil(x2 + mx))), min(h, int(np.ceil(y2 + my))))


def _small_pieces(mask, limit):
    """Boolean image of the 8-connected pieces of `mask` with fewer than `limit` pixels."""
    from scipy import ndimage
    labels, n = ndimage.label(mask, structure=np.ones((3, 3), bool))
    if n == 0:
        return np.zeros_like(mask)
    sizes = np.bincount(labels.ravel(), minlength=n + 1)
    small = sizes < limit
    small[0] = False
    return small[labels]


def _holes(mask, limit):
    """Background pieces fully enclosed by `mask` (4-connected, not touching the border) smaller than `limit`."""
    from scipy import ndimage
    labels, n = ndimage.label(~mask)
    if n == 0:
        return np.zeros_like(mask)
    sizes = np.bincount(labels.ravel(), minlength=n + 1)
    border = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    small = sizes < limit
    small[0] = False
    small[border] = False
    return small[labels]


def clean(logits: list, boxes_px: list) -> list:
    """logits: one float array (H, W) per plant (SAM logits of its best-scoring candidate; > 0 = plant).
    Returns one boolean mask per plant; no pixel belongs to two plants."""
    if not logits:
        return []
    h, w = logits[0].shape
    stack = np.full((len(logits), h, w), -np.inf, np.float32)
    for k, (lg, box) in enumerate(zip(logits, boxes_px, strict=True)):
        x1, y1, x2, y2 = box_window(box, h, w)
        win = np.asarray(lg[y1:y2, x1:x2], np.float32)
        stack[k, y1:y2, x1:x2] = np.where(win > 0, win, -np.inf)
    claimed = np.isfinite(stack)
    owner = np.where(claimed.any(0), stack.argmax(0), -1)
    out = [owner == k for k in range(len(logits))]
    for m in out:
        limit = max(MIN_SPECK_PX, SPECK_SHARE * int(m.sum()))
        m &= ~_small_pieces(m, limit)
    taken = np.any(out, axis=0)
    for k, m in enumerate(out):
        limit = max(MIN_SPECK_PX, SPECK_SHARE * int(m.sum()))
        x1, y1, x2, y2 = box_window(boxes_px[k], h, w)
        inside = np.zeros_like(m)
        inside[y1:y2, x1:x2] = True
        fill = _holes(m, limit) & inside & ~taken
        m |= fill
        taken |= fill
    return out
