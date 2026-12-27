"""Fine shadow detail can qualify monitoring, without admitting glare or noise."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live.stereo_input import _central_exposure, _exposed, _shadow_corners, _side_detail

pytestmark = pytest.mark.safety


def _dim_scene(width, height):
    rng = np.random.default_rng(877)
    image = np.tile(np.linspace(12, 22, width, dtype=np.uint8), (height, 1))
    scale = round(width / 400)
    for u, v in [(0.12, 0.16), (0.21, 0.33), (0.06, 0.52), (0.17, 0.75), (0.1, 0.65)]:
        y, x = round(v * height), round(u * width)
        patch = rng.integers(14, 42, (13, 13), np.uint8).repeat(scale, 0).repeat(scale, 1)
        image[y : y + len(patch), x : x + len(patch)] = patch
    return image


@pytest.mark.parametrize("width,height", [(1344, 760), (1928, 1208)])
@pytest.mark.parametrize("side", ["left", "right"])
def test_small_shadow_features_after_coarse_checks_fail(width, height, side):
    image = _dim_scene(width, height)
    if side == "right":
        image = image[:, ::-1]
    original = image.copy()
    assert not _side_detail(image)
    assert not _shadow_corners(image)
    for margin in (4, 10):
        assert not _central_exposure(image, margin)
        assert _exposed(image, margin)
    np.testing.assert_array_equal(image, original)
    shuffled = np.random.default_rng(791).permutation(image.ravel()).reshape(image.shape)
    assert not _shadow_corners(shuffled, fine=True)


@pytest.mark.parametrize("width,height", [(640, 320), (1344, 760), (1928, 1208)])
@pytest.mark.parametrize(
    "noise,glare,radius,paired",
    [(12, 128, 0.10, False), (2, 95, 0.19, True), (4, 95, 0.30, False), (8, 255, 0.11, True)],
)
def test_noisy_midtones_with_isolated_reflections(width, height, noise, glare, radius, paired):
    y, x = np.ogrid[:height, :width]
    image = np.random.default_rng(34513).normal(17, noise, (height, width))
    for center in ((0.25, 0.75) if paired else (0.25,)):
        image[(x - width * center) ** 2 + (y - height / 2) ** 2 < (height * radius) ** 2] = glare
    assert not _shadow_corners(image.clip(0, 255).astype(np.uint8), fine=True)


@pytest.mark.parametrize("clip,fraction", [(0, 0.30), (255, 0.06)])
def test_reject_clipping_even_with_real_corners(clip, fraction):
    image = _dim_scene(1344, 760)
    assert _shadow_corners(image, fine=True)
    image[:, 700 : 700 + int(fraction * image.shape[1])] = clip
    assert not _shadow_corners(image, fine=True)


def test_do_not_upsample_small_input_or_recover_black_room():
    assert not _shadow_corners(_dim_scene(416, 240), fine=True)
    assert not _shadow_corners(np.zeros((760, 1344), np.uint8), fine=True)
