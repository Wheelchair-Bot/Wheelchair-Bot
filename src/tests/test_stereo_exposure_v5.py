"""The monitoring-only corner test needs distributed detail above black."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live.stereo_input import _central_exposure, _exposed, _shadow_corners, _side_detail

pytestmark = pytest.mark.safety


@pytest.mark.parametrize("width,height", [(1344, 760), (1928, 1208)])
@pytest.mark.parametrize("side", ["left", "right"])
def test_pools_of_light_on_either_side_remain_ineligible_for_calibration(width, height, side):
    rng = np.random.default_rng(271)
    image = np.full((height, width), 9, np.uint8)
    size = width // 10
    n = size // 12 + 1
    for u, v in [(0.08, 0.24), (0.15, 0.5), (0.22, 0.7)]:
        x, y = int(u * width), int(v * height)
        patch = rng.integers(22, 56, (n, n), np.uint8).repeat(12, 0).repeat(12, 1)
        image[y : y + size, x : x + size] = patch[:size, :size]
    if side == "right":
        image = image[:, ::-1]
    original = image.copy()
    assert not _side_detail(image)
    for margin in (4, 10):
        assert not _central_exposure(image, margin)
        assert _exposed(image, margin)
    np.testing.assert_array_equal(image, original)
    assert not _shadow_corners(rng.permutation(image.ravel()).reshape(image.shape))


@pytest.mark.parametrize("width,height", [(640, 320), (1344, 760), (1928, 1208)])
@pytest.mark.parametrize("sigma", [2, 8, 12])
def test_single_reflection_with_camera_noise_cannot_rescue_exposure(width, height, sigma):
    y, x = np.ogrid[:height, :width]
    image = np.random.default_rng(632).normal(22, sigma, (height, width))
    image[(x - width // 6) ** 2 + (y - height // 2) ** 2 < (height / 10) ** 2] = 128
    image = image.clip(0, 255).astype(np.uint8)
    assert not _shadow_corners(image)
    assert not _exposed(image, 4)
    assert not _exposed(image[:, ::-1], 10)


def test_averaging_black_and_saturated_edges_cannot_manufacture_usable_texture():
    y, x = np.ogrid[:480, :800]
    image = np.where((x // 13 + y // 13) % 2, 240, 8).astype(np.uint8)
    image[:, 180:] = 8
    # Enough genuine midtones elsewhere to pass the global fraction check.
    image[100:190, 300:510] = np.linspace(24, 100, 210, dtype=np.uint8)
    assert not _shadow_corners(image)
