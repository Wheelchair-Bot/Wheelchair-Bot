"""Stereo strip matching on synthetic data at a known virtual scale."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live import stereo
from wheelchair.live.stereo_depth import StereoDepth

pytestmark = pytest.mark.safety


@pytest.fixture
def camera():
    return StereoDepth(stereo._SyntheticRig())


def stripe(x=134, y=71, width=6, height=89, shift=21, *, seed=7, backdrop=None):
    """Place one upright texture over a flat or a displaced textured background."""
    rng = np.random.default_rng(seed)
    if backdrop is None:
        a = np.full((240, 400), 100, np.uint8)
        b = np.full_like(a, 140)
    else:
        a = rng.integers(30, 220, (240, 400), dtype=np.uint8)
        b = np.roll(a, -backdrop, axis=1)
    patch = rng.integers(30, 220, (height, width), dtype=np.uint8)
    a[y : y + height, x : x + width] = patch
    b[y : y + height, x - shift : x + width - shift] = patch
    return a, b


@pytest.mark.parametrize(
    "x,y,width,height,shift,seed",
    [
        (100, 33, 4, 96, 40, 1),
        (155, 80, 5, 75, 24, 2),
        (202, 30, 6, 82, 16, 3),
        (263, 71, 7, 90, 12, 4),
        (301, 65, 8, 104, 8, 0),
        (99, 109, 9, 57, 20, 1),
    ],
)
def test_upright_texture_at_different_positions(camera, x, y, width, height, shift, seed):
    pair = stripe(x, y, width, height, shift, seed=seed)
    result = camera.observe(*pair)
    assert result is not None
    assert result.depth_mm == pytest.approx(camera.scale / shift, rel=0.02)
    assert x <= result.x < x + width
    assert y <= result.y < y + height


def test_nearer_strip_in_front_of_broad_surface(camera):
    pair = stripe(202, 30, 6, 82, 16, seed=3, backdrop=8)
    result = camera.observe(*pair)
    assert result is not None and 202 <= result.x < 208
    assert result.depth_mm == pytest.approx(750, rel=0.02)


def test_reverse_camera_order_keeps_narrow_coordinates():
    class Reverse(stereo._SyntheticRig):
        def rectification(self):
            first, second, focal, baseline = super().rectification()
            return first, second, focal, -baseline

    camera = StereoDepth(Reverse())
    a, b = stripe(124, 70, 6, 85, 32)
    result = camera.observe(a[:, ::-1], b[:, ::-1])
    assert result is not None and 270 <= result.x < 276
    assert result.depth_mm == pytest.approx(375, rel=0.02)


@pytest.mark.parametrize("shift", [0, 1, 4, 5, 49, 80, -22])
def test_missing_reversed_or_out_of_range_disparity(camera, shift):
    assert camera.observe(*stripe(shift=shift)) is None


@pytest.mark.parametrize("side", [0, 1])
def test_masked_occluded_or_ambiguous_strip_in_either_view(camera, side):
    x = 134 - 21 * side
    images = stripe()
    region = images[side][:, x : x + 6]
    # Competing matches in either search direction must invalidate a strip.
    images[side][:, x + 16 : x + 22] = region
    assert camera.observe(*images) is None
    images = stripe()
    images[side][100:130, x : x + 6] = 128
    assert camera.observe(*images) is None
    images = stripe()
    images[side].fill(128)
    assert camera.observe(*images) is None
    camera.masks[side][100:130, x : x + 6] = 0
    assert camera.observe(*stripe()) is None


def test_plain_single_edge_and_inconsistent_strips(camera):
    a, b = stripe()
    left, right = a[71:160, 134:140], b[71:160, 113:119]
    left[:] = right[:] = 185
    assert camera.observe(a, b) is None
    left[44:] = right[44:] = 40
    assert camera.observe(a, b) is None
    assert camera.observe(*stripe(height=26)) is None
    a, b = stripe()
    assert camera.observe(a, np.roll(b, 2, axis=0)) is None
    for i in range(75, 160, 24):
        b[i : i + 12] = np.roll(b[i : i + 12], 8, axis=1)
    assert camera.observe(a, b) is None


def test_independent_noise_and_single_view_on_a_detailed_background(camera):
    rng = np.random.default_rng(985)
    a, b = stripe(backdrop=0)
    b[:, 113:119] = a[:, 113:119]
    assert camera.observe(a, b) is None
    for _ in range(3):
        first, second = rng.integers(24, 225, (2, 240, 400), dtype=np.uint8)
        assert camera.observe(first, second) is None
