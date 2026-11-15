"""v2 mask clean-up (app.masks): cut to box + margin, one plant per pixel, specks removed, small holes filled."""

import numpy as np

from app.masks import BOX_MARGIN, MIN_MARGIN_PX, MIN_SPECK_PX, SPECK_SHARE, box_window, clean


def logit(h, w, fill=-5.0):
    return np.full((h, w), fill, np.float32)


def test_settings():
    assert (BOX_MARGIN, MIN_MARGIN_PX, SPECK_SHARE, MIN_SPECK_PX) == (0.05, 2, 0.01, 16)


def test_box_window_margin_and_clip():
    assert box_window([100, 100, 200, 300], 400, 400) == (95, 90, 205, 310)
    assert box_window([0, 0, 10, 10], 50, 50) == (0, 0, 12, 12)  # min 2 px margin, clipped at 0
    assert box_window([30, 30, 50, 50], 40, 40) == (28, 28, 40, 40)


def test_mask_cut_to_its_box():
    lg = logit(100, 100, 3.0)  # SAM says "plant" everywhere
    m = clean([lg], [[40, 40, 60, 60]])[0]
    ys, xs = np.nonzero(m)
    assert (xs.min(), xs.max(), ys.min(), ys.max()) == (38, 61, 38, 61)


def test_overlap_goes_to_the_highest_logit():
    a, b = logit(50, 100), logit(50, 100)
    a[:, 0:60] = 2.0
    b[:, 40:100] = 1.0
    b[:, 40:45] = 4.0  # b is surer on columns 40-44
    ma, mb = clean([a, b], [[0, 0, 60, 50], [40, 0, 100, 50]])
    assert not (ma & mb).any()
    assert ma[:, 45:60].all() and mb[:, 40:45].all() and mb[:, 60:].all()


def test_specks_removed_and_holes_filled():
    lg = logit(200, 200)
    lg[20:180, 20:180] = 2.0
    lg[90:95, 90:95] = -2.0  # 25 px hole inside the plant
    lg[5:8, 190:193] = 2.0   # 9 px speck, outside the main piece but inside the box window
    m = clean([lg], [[0, 0, 200, 200]])[0]
    assert m[90:95, 90:95].all()          # hole filled
    assert not m[5:8, 190:193].any()      # speck removed
    assert m.sum() == 160 * 160


def test_big_holes_kept():
    lg = logit(200, 200)
    lg[20:180, 20:180] = 2.0
    lg[60:140, 60:140] = -2.0  # 6400 px hole: a real gap, not filled
    m = clean([lg], [[0, 0, 200, 200]])[0]
    assert not m[60:140, 60:140].any()


def test_hole_not_filled_with_another_plants_pixels():
    outer, inner = logit(200, 200), logit(200, 200)
    outer[20:180, 20:180] = 2.0
    outer[95:100, 95:100] = -2.0
    inner[95:100, 95:100] = 5.0  # a small second plant inside the first one's hole
    mo, mi = clean([outer, inner], [[0, 0, 200, 200], [94, 94, 101, 101]])
    assert not (mo & mi).any()


def test_empty_input():
    assert clean([], []) == []
