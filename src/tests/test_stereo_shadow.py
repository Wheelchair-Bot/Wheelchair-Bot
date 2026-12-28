"""Shadow matches need real evidence before and after sharpening."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import cv2
import numpy as np

from wheelchair.live.stereo_depth import Surface
from wheelchair.live.stereo_peripheral import _sharpened, _verified

pytestmark = pytest.mark.safety


@pytest.mark.parametrize("x", [90, 348])
@pytest.mark.parametrize("side", [0, 1])
def test_sharpened_requires_unambiguous_raw_signal_and_valid_context(x, side):
    # Disparity 30 moves the left example into the fringe in camera two.
    rng = np.random.default_rng(727)
    pair = np.full((2, 80, 400), 28, np.uint8)
    masks = np.ones_like(pair)
    texture = cv2.GaussianBlur(rng.normal(size=(20, 20)), (5, 5), 1.1)
    target = np.rint(28 + texture * 8 / texture.std()).clip(1, 255).astype(np.uint8)
    pair[0, 27:47, x - 3 : x + 17] = pair[1, 27:47, x - 33 : x - 13] = target
    tile = target[3:17, 3:17]
    u = x - 30 * side
    other = u + (24 if side else -24)
    # Similar smooth structure nearby, distinguishable by fine texture.
    pair[side, 27:47, other - 3 : other + 17] = 255
    neighbor = pair[side, 30:44, other : other + 14]
    neighbor[:] = np.rint(tile + np.random.default_rng(314).normal(0, 3, tile.shape))
    args = (*pair, masks, 64, 12_000, [(x, 30, 30.0)])
    assert _verified(*args, shadow=True) is None
    assert _sharpened(*args) == Surface(400, x + 7, 37)

    # An invalid pixel outside the tile still affects the 7x7 kernel.
    masks[side, 37, u - 3] = 0
    assert _sharpened(*args) is None
    masks[side, 37, u - 3] = 1
    # A duplicate with a different surround can look unique after sharpening.
    neighbor[:] = tile
    assert _sharpened(*args) is None


@pytest.mark.parametrize("x", [90, 348])
def test_sharpening_cannot_turn_correlated_noise_into_a_surface(x):
    pair = np.full((2, 80, 400), 28, np.uint8)
    noise = np.random.default_rng(36).integers(22, 35, (20, 20), dtype=np.uint8)
    pair[0, 27:47, x - 3 : x + 17] = pair[1, 27:47, x - 33 : x - 13] = noise
    args = (np.ones_like(pair), 64, 12_000, [(x, 30, 30.0)])
    sharp = [cv2.addWeighted(im, 2, cv2.GaussianBlur(im, (7, 7), 1), -1, 12) for im in pair]
    assert _verified(*sharp, *args) == Surface(400, x + 7, 37)
    assert _sharpened(*pair, *args) is None
