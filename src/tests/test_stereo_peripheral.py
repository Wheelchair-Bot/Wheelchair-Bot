"""The low-light fallback needs independent stereo evidence on each edge."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import cv2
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


def _bounded_patch(x, y, fractional=False):
    """A 14-pixel patch with invalid data immediately beyond its boundary."""
    rng = np.random.default_rng(399)
    a, b = rng.integers(16, 54, (2, 80, 400), dtype=np.uint8)
    tile = a[y : y + 14, x : x + 14]
    if fractional:
        tile = cv2.addWeighted(tile, 0.5, a[y : y + 14, x + 1 : x + 15], 0.5, 0)
    b[y : y + 14, x - 30 : x - 16] = tile
    d = np.full(a.shape, 30.5 if fractional else 30, dtype=np.float32)
    masks = [np.zeros_like(a), np.zeros_like(b)]
    masks[0][y : y + 14, x : x + 14 + int(fractional)] = 1
    masks[1][y : y + 14, x - 30 : x - 16] = 1
    return a, b, d, masks[0] != 0, masks


@pytest.mark.parametrize("x", [91, 349])
def test_between_grid_points_requires_fully_observed_patch(x):
    pair = _bounded_patch(x, 31)
    assert recover(*pair, 12000, 64, None) == Surface(400, x + 7, 38)
    pair[-1][1][31, x - 30] = 0
    assert recover(*pair, 12000, 64, None) is None


@pytest.mark.parametrize("x", [90, 348])
def test_fractional_edge_requires_extra_column_and_reciprocity(x):
    pair = _bounded_patch(x, 30, fractional=True)
    assert recover(*pair, 12200, 64, None) == Surface(400, x + 7, 37)
    pair[-1][0][30, x + 14] = 0
    assert recover(*pair, 12200, 64, None) is None
    pair[-1][0][30, x + 14] = 1
    pair[1][30:44, x - 6 : x + 8] = pair[1][30:44, x - 30 : x - 16]
    assert recover(*pair, 12200, 64, None) is None


@pytest.mark.parametrize("x", [91, 349])
def test_shadow_texture_needs_structure_and_preserves_existing_close_surface(x):
    pair = _bounded_patch(x, 31)
    rng = np.random.default_rng(165)
    pattern = cv2.GaussianBlur(rng.normal(size=(14, 14)), (5, 5), 1.1)
    tile = np.rint(28 + pattern * 4 / pattern.std()).astype(np.uint8)
    assert 3 < tile.std() < 5
    pair[0][31:45, x : x + 14] = pair[1][31:45, x - 30 : x - 16] = tile
    assert recover(*pair, 12000, 64, None) == Surface(400, x + 7, 38)
    assert recover(*pair, 12000, 64, Surface(460, 200, 40)) is None
    # Keep the histogram and perfect two-view agreement, destroy the structure.
    noise = rng.permutation(tile.ravel()).reshape(tile.shape)
    pair[0][31:45, x : x + 14] = pair[1][31:45, x - 30 : x - 16] = noise
    assert recover(*pair, 12000, 64, None) is None


@pytest.mark.parametrize("x", [91, 349])
def test_dense_search_rejects_weak_center_or_incomplete_disparity(x):
    pair = _bounded_patch(x, 31)
    valid = pair[3]
    valid[37, x + 5 : x + 7] = False
    assert recover(*pair, 12000, 64, None) is None
    valid[37, x + 5 : x + 7] = True
    valid[31:33, x : x + 10] = False
    assert recover(*pair, 12000, 64, None) is None


@pytest.mark.parametrize("x", [89, 335])
@pytest.mark.parametrize("width,height", [(24, 8), (8, 24), (18, 10), (10, 18)])
def test_dim_rectangles_use_two_complete_and_unambiguous_views(x, width, height):
    # Widths and heights deliberately leave too little room for a square.
    rng = np.random.default_rng(473)
    a, b = rng.integers(16, 48, (2, 80, 400), dtype=np.uint8)
    m, n = np.zeros_like(a), np.zeros_like(b)
    rows = slice(21, 21 + height)
    start = x - 30
    m[rows, x : x + width] = 1
    n[rows, start : start + width] = 1
    b[rows, start : start + width] = a[rows, x : x + width]
    disparity = np.full_like(a, 30, dtype=np.float32)
    pair = a, b, disparity, m != 0, [m, n]
    assert recover(*pair, 12000, 64, None) == Surface(400, x + width // 2, 21 + height // 2)
    assert recover(*pair, 12000, 64, Surface(460, 200, 52)) is None
    n[21, start] = 0
    assert recover(*pair, 12000, 64, None) is None
    n[21, start] = 1
    pair[3][21 + height // 2, x + width // 2 - 1 : x + width // 2 + 1] = False
    assert recover(*pair, 12000, 64, None) is None
    pair[3][:] = m != 0
    b[rows, start + 36 : start + 36 + width] = a[rows, x : x + width]
    assert recover(*pair, 12000, 64, None) is None
