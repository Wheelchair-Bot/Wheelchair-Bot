"""Unit tests for camera overlap, search margins and full physical tile support."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live.stereo import _SyntheticRig
from wheelchair.live.stereo_depth import StereoDepth, Surface, _surface

pytestmark = pytest.mark.safety


class _Reverse(_SyntheticRig):
    def rectification(self):
        first, second, focal, baseline = super().rectification()
        return first, second, focal, -baseline


def _pair(x, *, background=False, y=32, width=24, height=48, shift=30):
    rng = np.random.default_rng(15)
    if background:
        far = rng.integers(30, 220, (240, 408), np.uint8)
        a, b = far[:, :400].copy(), far[:, 8:].copy()
    else:
        a, b = [np.full((240, 400), level, np.uint8) for level in (80, 110)]
    patch = rng.integers(30, 230, (height, width), np.uint8)
    a[y : y + height, x : x + width] = patch
    b[y : y + height, x - shift : x - shift + width] = patch
    return a, b


@pytest.mark.parametrize("x", [36, 375])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("background", [False, True])
def test_near_surface_inside_former_search_margin(x, reverse, background):
    camera = StereoDepth(_Reverse() if reverse else _SyntheticRig())
    a, b = _pair(x, background=background)
    if reverse:
        a, b = a[:, ::-1], b[:, ::-1]
    result = camera.observe(a, b)
    assert result is not None
    assert result.depth_mm == pytest.approx(400, rel=0.02)
    u = 400 - result.x if reverse else result.x
    assert x <= u < x + 24
    assert 32 <= result.y < 80
    assert u < camera.count if x == 36 else u - 30 >= 400 - camera.count


@pytest.mark.parametrize("side", [0, 1])
def test_one_view_and_invalid_calibration_at_edge(side):
    camera = StereoDepth(_SyntheticRig())
    pair = _pair(36)
    x = 36 - 30 * side
    camera.masks[side][:, x : x + 24] = 0
    assert camera.observe(*pair) is None
    pair[side].fill(95)
    assert StereoDepth(_SyntheticRig()).observe(*pair) is None


def test_reject_reverse_ambiguity_in_recovered_margin():
    a, b = _pair(36)
    # The second camera patch also matches another tile in the first view.
    a[:, 68:92] = a[:, 36:60]
    assert StereoDepth(_SyntheticRig()).observe(a, b) is None


def test_support_across_grid_lines():
    # A small textured plane centered on a four-tile junction is shorter than
    # the strip detector's minimum height and needs an overlapping broad tile.
    a, b = _pair(148, y=84, width=24, height=24)
    result = StereoDepth(_SyntheticRig()).observe(a, b)
    assert result is not None and result.depth_mm == 400
    assert 148 <= result.x < 172 and 84 <= result.y < 108


@pytest.mark.parametrize("shift", [0, 4, 50])
def test_padding_cannot_validate_unsupported_disparity(shift):
    assert StereoDepth(_SyntheticRig()).observe(*_pair(53, shift=shift)) is None


def test_distinct_close_columns_need_unique_horizontal_and_reciprocal_support():
    # Near-vertical texture can repeat a few rows up and down even when
    # only one displacement yields a strong horizontal match.
    rng = np.random.default_rng(39)
    a = rng.integers(20, 130, (2, 120), dtype=np.uint8)
    a = np.tile(a, (20, 1))
    b = np.roll(a, -30, axis=1)
    masks = [np.ones_like(a), np.ones_like(b)]
    valid = np.zeros_like(a, dtype=bool)
    valid[8:24, 40:56] = True
    disparity = np.full(a.shape, 30, np.float32)

    def observe(scale=12000, dim=True):
        return _surface(a, b, disparity, valid, masks, scale, 60, dim=dim)

    assert observe() == Surface(400, 48, 16)
    assert observe(dim=False) is None
    assert observe(21000) is None  # No same-row exception for a farther surface.
    b[:, 60:76] = b[:, 10:26]
    assert observe() is None
    b = np.roll(a, -30, axis=1)
    a[:, 18:34] = a[:, 40:56]
    assert observe() is None


def test_high_correlation_at_wrong_vertical_offset_is_rejected():
    rng = np.random.default_rng(390)
    a = rng.integers(20, 130, (40, 120), dtype=np.uint8)
    b = np.roll(a, (2, -30), axis=(0, 1))
    valid = np.zeros_like(a, dtype=bool)
    valid[8:24, 40:56] = True
    disparity = np.full(a.shape, 30, np.float32)
    masks = [np.ones_like(a), np.ones_like(b)]
    assert _surface(a, b, disparity, valid, masks, 12000, 60, dim=True) is None
