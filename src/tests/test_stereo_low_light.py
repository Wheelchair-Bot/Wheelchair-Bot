"""Dim images need structure in both forward views before stereo processing."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live.stereo_input import _exposed

pytestmark = pytest.mark.safety


@pytest.mark.parametrize("margin", [4, 10])
@pytest.mark.parametrize("width,height", [(1344, 760), (1928, 1208)])
def test_dim_texture_passes_without_modifying_luma(margin, width, height):
    tiles = np.random.default_rng(615).choice([24, 44], size=(height // 16 + 1, width // 16 + 1))
    image = tiles.repeat(16, 0).repeat(16, 1)[:height, :width].astype(np.uint8)
    original = image.copy()
    assert image.mean() < 38
    assert _exposed(image, margin)
    np.testing.assert_array_equal(image, original)


@pytest.mark.parametrize("margin", [4, 10])
def test_darkness_flat_fields_and_saturation_fail(margin):
    for level in (0, 16, 32, 128, 255):
        assert not _exposed(np.full((320, 640), level, np.uint8), margin)
    # A textured pattern cannot rescue clipped shadows or highlights.
    stripes = np.indices((320, 640))[1] // 24 % 2
    for level in (8, 232):
        assert not _exposed((level + 20 * stripes).astype(np.uint8), margin)


@pytest.mark.parametrize("margin", [4, 10])
def test_dim_noise_and_single_edge_are_insufficient(margin):
    rng = np.random.default_rng(451)
    for sigma in (8, 16, 32):
        image = rng.normal(30, sigma, (320, 640)).clip(0, 255).astype(np.uint8)
        assert image.std() > 6
        assert not _exposed(image, margin)
    image = np.full((320, 640), 24, np.uint8)
    image[:, 320:] = 44
    assert not _exposed(image, margin)
    assert not _exposed(image.T, margin)


@pytest.mark.parametrize("margin", [4, 10])
def test_isolated_glare_does_not_qualify_a_dark_background(margin):
    y, x = np.indices((320, 640))
    for peak in (64, 110, 255):
        image = np.full((320, 640), 28, np.uint8)
        image[(x - 320) ** 2 + (y - 160) ** 2 < 35**2] = peak
        assert not _exposed(image, margin)


@pytest.mark.parametrize("margin", [4, 10])
def test_well_lit_checkerboard_keeps_black_squares(margin):
    y, x = np.indices((760, 1344))
    board = np.where((x // 80 + y // 80) % 2, 210, 16).astype(np.uint8)
    assert _exposed(board, margin)
