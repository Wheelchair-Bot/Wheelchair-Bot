"""Check support and uniqueness when verifying half-pixel disparities."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import cv2
import numpy as np

from wheelchair.live.stereo_depth import Surface, _surface

pytestmark = pytest.mark.safety


def test_half_pixel_match_needs_extra_column_and_unique_reverse():
    rng = np.random.default_rng(7)
    a, b = rng.integers(15, 240, (2, 32, 96), np.uint8)
    # In the narrow view, the actual sample starts at x=48.5.
    b[8:24, 23:39] = cv2.addWeighted(a[8:24, 48:64], 0.5, a[8:24, 49:65], 0.5, 0)
    disparity = np.full(a.shape, 25.5, dtype=np.float32)
    valid = np.zeros_like(a, dtype=bool)
    valid[8:24, 48:64] = True
    masks = [np.ones_like(a), np.ones_like(b)]

    def observe():
        return _surface(a, b, disparity, valid, masks, 10200, 48)

    assert observe() == Surface(400, 56, 16)
    masks[0][:, 64] = 0
    assert observe() is None
    masks[0][:, 64] = 1
    a[8:24, 70:87] = a[8:24, 48:65]
    assert observe() is None
