"""Check both close edges, including evidence that must never yield a reading."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live.stereo import _SyntheticRig
from wheelchair.live.stereo_depth import StereoDepth, Surface, _edge_surface

pytestmark = pytest.mark.safety


class _Reversed(_SyntheticRig):
    def rectification(self):
        first, second, f, baseline = super().rectification()
        return first, second, f, -baseline


@pytest.mark.parametrize("x", [96, 356])
@pytest.mark.parametrize("reverse", [False, True])
def test_small_shadow_patch_on_either_camera_edge(x, reverse):
    # With disparity 30, x=96 is peripheral only in the second image.
    rng = np.random.default_rng(39)
    a = np.full((240, 400), 35, np.uint8)
    b = np.full_like(a, 36)
    patch = rng.integers(24, 48, size=(12, 12), dtype=np.uint8)
    a[92:104, x : x + 12] = patch
    b[92:104, x - 30 : x - 18] = patch + rng.integers(-2, 3, size=patch.shape)
    if reverse:
        a, b = a[:, ::-1], b[:, ::-1]
    matcher = StereoDepth(_Reversed() if reverse else _SyntheticRig())
    result = matcher.observe(a, b)
    assert result and result.depth_mm == pytest.approx(400, abs=4)
    assert x <= (400 - result.x if reverse else result.x) < x + 12
    assert 92 <= result.y < 104


def _scene(x=92):
    # Supply a coherent disparity proposal, even in negative controls. Both
    # the calibrated support and independent correspondence must still pass.
    rng = np.random.default_rng(290)
    a, b = rng.integers(20, 80, (2, 80, 400), dtype=np.uint8)
    disparity = np.full(a.shape, 30, dtype=np.float32)
    valid = np.zeros_like(a, dtype=bool)
    valid[32:48, x : x + 16] = True
    b[32:48, x - 30 : x - 14] = a[32:48, x : x + 16]
    masks = [np.ones_like(a), np.ones_like(b)]
    return a, b, disparity, valid, masks


def _check(scene, current=None, scale=12000):
    return _edge_surface(*scene, scale, 60, current)


@pytest.mark.parametrize("x", [92, 356])
def test_new_proposal_must_be_close_and_distinctly_nearer(x):
    scene = _scene(x)
    assert _check(scene, Surface(620, 160, 64)) == Surface(400, x + 8, 40)
    assert _check(scene, Surface(402, 160, 64)) is None
    assert _check(scene, Surface(310, 160, 64)) is None
    assert _check(scene, scale=15000) is None
    assert _check(_scene(200)) is None


@pytest.mark.parametrize("side", [0, 1])
def test_reject_missing_support_and_competing_patch_on_either_side(side):
    scene = _scene()
    x = 92 - 30 * side
    view = scene[side]
    mask = scene[4][side]
    mask[40, x + 8] = 0
    assert _check(scene) is None
    mask[40, x + 8] = 1
    view[32:48, x + 24 : x + 40] = view[32:48, x : x + 16]
    assert _check(scene) is None
    view.fill(50)
    assert _check(scene) is None


def test_edge_search_needs_raw_contrast_row_alignment_and_center_support():
    a, b, d, v, masks = _scene()
    assert _check((a, np.roll(b, 2, axis=0), d, v, masks)) is None
    # Correlated, low-amplitude noise can have visible gradients.
    assert _check((a // 4, b // 4, d, v, masks)) is None
    v[36:44, 96:104] = False
    assert _check((a, b, d, v, masks)) is None
