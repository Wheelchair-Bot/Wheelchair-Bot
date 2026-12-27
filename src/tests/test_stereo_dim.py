"""The dim exception needs real spatial detail above the sensor's dark floor."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live.stereo_input import _exposed
from wheelchair.live.stereo_luma import matching_pair

pytestmark = pytest.mark.safety


@pytest.mark.parametrize("width,height", [(1344, 760), (1928, 1208)])
def test_mixed_exposure_keeps_a_textured_region(width, height):
    rng = np.random.default_rng(4844)
    blocks = rng.integers(16, 58, (height // 28 + 1, width // 28 + 1), np.uint8)
    image = blocks.repeat(28, 0).repeat(28, 1)[:height, :width]
    image[: height // 4] = image[3 * height // 4 :] = 7
    image[:, : width // 4] = image[:, 3 * width // 4 :] = 7
    original = image.copy()
    assert image.mean() < 16
    assert _exposed(image, 10)
    assert _exposed(image, 4)
    np.testing.assert_array_equal(image, original)


@pytest.mark.parametrize("margin", [4, 10])
def test_downsampling_does_not_make_detail_from_a_clipped_boundary(margin):
    height, width = 760, 1344
    y, x = np.indices((height, width))
    for pattern, level in (
        (x < y + width // 4, 34),
        ((x // 20 + y // 24) % 2, 34),
        ((x - width // 2) ** 2 + (y - height // 2) ** 2 < (height // 5) ** 2, 140),
    ):
        image = np.where(pattern, level, 8).astype(np.uint8)
        assert not _exposed(image, margin)


@pytest.mark.parametrize("margin", [4, 10])
def test_shadow_noise_and_hot_pixels_do_not_qualify(margin):
    rng = np.random.default_rng(375)
    for sigma in (6, 12, 24):
        noise = rng.normal(16, sigma, (458, 739)).clip(0, 255).astype(np.uint8)
        noise[::20, ::20] = 255
        assert not _exposed(noise, margin)


def test_shadow_lift_requires_detail_in_both_calibrated_views():
    # The valid central area of both cameras must contain usable luma.
    image = np.full((240, 400), 11, dtype=np.uint8)
    image[:, ::4] = 42
    other = np.flipud(image)
    mask = np.ones_like(image)
    assert image.mean() < 24
    a, b = matching_pair(image, other, [mask, mask])
    np.testing.assert_array_equal(a, b)
    assert a[0, 0] > image[0, 0] and a[0, 1] == image[0, 1]
    other_mask = mask.copy()
    other_mask[:, ::4] = 0
    assert matching_pair(image, other, [mask, other_mask])[0] is image
    assert matching_pair(image, np.full_like(image, 19), [mask, mask])[0] is image
