"""Low-contrast matching must retain geometry and reject ambiguous dark data."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live.stereo import _SyntheticRig
from wheelchair.live.stereo_depth import StereoDepth
from wheelchair.live.stereo_luma import matching_pair

pytestmark = pytest.mark.safety


def test_dim_mapping_is_shared_bounded_and_never_driven_by_black_borders():
    image = np.full((200, 260), 37, np.uint8)
    image[50, :256] = np.arange(256, dtype=np.uint8)
    other = np.full_like(image, 44)
    other[50] = image[50]
    masks = [np.ones_like(image)] * 2
    a, b = matching_pair(image, other, masks)
    assert np.array_equal(a[50], b[50])
    assert a[50, 0] == 0 and a[50, 255] == 255
    assert np.all((0 <= np.diff(a[50, :256].astype(int))) & (np.diff(a[50, :256].astype(int)) <= 2))
    assert a[20, 20] > image[20, 20] == 37
    # A single brighter view or near-black view must not be remapped.
    for value in [0, 14, 75, 235]:
        other.fill(value)
        assert matching_pair(image, other, masks)[0] is image
    # Large unmapped rectification borders can make a bright view look dark.
    other.fill(0)
    other[:, :100] = 110
    assert matching_pair(image, other, [masks[0], (other > 0).astype(np.uint8)])[0] is image


@pytest.mark.parametrize("shift,expected", [(30, 400), (16, 750), (8, 1500)])
def test_shadow_texture_with_independent_noise(shift, expected):
    rng = np.random.default_rng(512)
    texture = rng.integers(24, 72, size=(240, 460), dtype=np.uint8)
    noise = rng.integers(-2, 3, (240, 400))
    a = texture[:, :400]
    b = (texture[:, shift : shift + 400] + noise).astype(np.uint8)
    assert StereoDepth(_SyntheticRig()).observe(a, b).depth_mm == expected


def test_shadows_do_not_turn_weak_evidence_into_ranges():
    rng = np.random.default_rng(42)
    matcher = StereoDepth(_SyntheticRig())
    a = rng.integers(24, 72, size=(240, 400), dtype=np.uint8)
    flat = np.full_like(a, 38)
    repeated = np.tile(a[:, :12], (1, 34))[:, :400]
    faint = rng.integers(32, 39, size=a.shape, dtype=np.uint8)
    for pair in [
        (a, a),
        (a, flat),
        (a, np.flipud(a)),
        (a, rng.integers(24, 72, size=a.shape, dtype=np.uint8)),
        (repeated, np.roll(repeated, -27, 1)),
        (faint, np.roll(faint, -20, 1)),
        (a, np.roll(a, -3, 1)),
    ]:
        assert matcher.observe(*pair) is None
