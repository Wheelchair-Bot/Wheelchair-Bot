"""The low-light fallback needs independent stereo evidence on each edge."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live.stereo import _SyntheticRig
from wheelchair.live.stereo_depth import StereoDepth, Surface, _edge_surface
from wheelchair.live.stereo_peripheral import recover
from wheelchair.live.stereo_track import StereoTracker

pytestmark = pytest.mark.safety


def _example(x):
    rng = np.random.default_rng(1945)
    a, b = rng.integers(18, 40, (2, 80, 400), dtype=np.uint8)
    b[30:44, x - 30 : x - 16] = a[30:44, x : x + 14]
    disparity = np.full(a.shape, 30, dtype=np.float32)
    valid = np.zeros_like(a, dtype=bool)
    valid[30:44, x : x + 14] = True
    masks = [np.ones_like(a), np.ones_like(b)]
    return a, b, disparity, valid, masks


@pytest.mark.parametrize("x", [90, 348])
def test_small_low_contrast_target_at_both_projected_edges(x):
    # For positive disparity, x=90 is peripheral only in the second image.
    scene = _example(x)
    background = Surface(900, 180, 88)
    assert _edge_surface(*scene, 12_000, 64, background) is None
    assert recover(*scene, 12_000, 64, background) == Surface(400, x + 7, 37)
    assert recover(*scene, 12_000, 64, Surface(390, 120, 96)) is None
    assert recover(*scene, 15_000, 64, None) is None
    assert recover(*scene, 6_000, 64, None) is None


def test_interior_and_bright_pairs_do_not_use_the_extra_search():
    assert recover(*_example(168), 12_000, 64, None) is None
    a, b, d, v, masks = _example(90)
    assert recover(a + 90, b, d, v, masks, 12_000, 64, None) is None
    assert recover(a, b + 90, d, v, masks, 12_000, 64, None) is None


@pytest.mark.parametrize("x", [90, 348])
@pytest.mark.parametrize("side", [0, 1])
def test_reject_mask_holes_repeated_texture_and_off_row_peaks(x, side):
    scene = _example(x)
    image = scene[side]
    mask = scene[-1][side]
    start = x - 30 * side
    mask[37, start + 3] = 0
    assert recover(*scene, 12_000, 64, None) is None
    mask[37, start + 3] = 1
    # Copy the same texture next door, challenging forward and reverse searches.
    image[30:44, start + 24 : start + 38] = image[30:44, start : start + 14]
    assert recover(*scene, 12_000, 64, None) is None
    image[30:44, start + 24 : start + 38] = 0
    image[:] = np.roll(image, 2, axis=0)
    assert recover(*scene, 12_000, 64, None) is None


def test_bad_disparity_too_little_support_and_correlated_noise():
    a, b, d, v, masks = _example(90)
    assert recover(a, b, d - 4, v, masks, 12_000, 64, None) is None
    assert recover(a // 2, b // 2, d, v, masks, 12_000, 64, None) is None
    holes = v.copy()
    holes[35:39, 95:99] = False
    assert recover(a, b, d, holes, masks, 12_000, 64, None) is None
    v[30:33] = False
    assert recover(a, b, d, v, masks, 12_000, 64, None) is None


class _Reversed(_SyntheticRig):
    def rectification(self):
        first, second, f, baseline = super().rectification()
        return first, second, f, -baseline


@pytest.mark.parametrize("x", [90, 348])
@pytest.mark.parametrize("reverse", [False, True])
def test_matching_low_contrast_shadow_texture_for_either_camera_order(x, reverse):
    # The pattern spans only 14 pixels and has 13 possible gray levels.
    a = np.full((240, 400), 32, np.uint8)
    b = a.copy()
    rng = np.random.default_rng(49)
    a[90:104, x : x + 14] = rng.integers(26, 39, (14, 14), np.uint8)
    b[90:104, x - 30 : x - 16] = a[90:104, x : x + 14]
    if reverse:
        a, b = a[:, ::-1], b[:, ::-1]
    matcher = StereoDepth(_Reversed() if reverse else _SyntheticRig())
    tracker = StereoTracker(matcher)
    result = tracker.observe(a, b, stamp=0)
    assert tracker.support == "peripheral"
    assert result and result.depth_mm == pytest.approx(400, abs=4)
    assert x <= (400 - result.x if reverse else result.x) < x + 14
    assert 90 <= result.y < 104
    blank = np.full_like(a, 32)
    assert tracker.observe(blank, blank, stamp=50_000_000) is None
    assert tracker.support is None
