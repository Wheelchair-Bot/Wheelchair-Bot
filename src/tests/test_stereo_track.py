"""Exercise the live correspondence search and reset rules with controlled inputs."""

from types import SimpleNamespace

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live import stereo, stereo_depth
from wheelchair.live.depth import SensorError
from wheelchair.live.stereo import _SyntheticRig
from wheelchair.live.stereo_depth import StereoDepth, Surface
from wheelchair.live.stereo_input import _central_exposure, _exposed
from wheelchair.live.stereo_track import MAX_STEP_NS, StereoTracker

pytestmark = pytest.mark.safety


@pytest.mark.parametrize("margin", [4, 10])
@pytest.mark.parametrize("side", ["left", "right"])
def test_real_side_detail_can_qualify_a_flat_dark_center(margin, side):
    image = np.full((480, 800), 10, np.uint8)
    rng = np.random.default_rng(8)
    image[:, 38:176] = rng.integers(22, 60, (40, 12), np.uint8).repeat(12, 0).repeat(12, 1)[:, :138]
    if side == "right":
        image = image[:, ::-1]
    assert not _central_exposure(image, margin)
    assert _exposed(image, margin)
    # Keep the same histogram but destroy spatial coherence.
    assert not _exposed(rng.permutation(image.ravel()).reshape(image.shape), margin)


def test_glare_and_sparse_hot_pixels_at_edges_are_insufficient():
    y, x = np.indices((480, 800))
    for peak in [60, 155, 250]:
        a = np.where((x - 62) ** 2 + (y - 240) ** 2 < 60**2, peak, 10).astype(np.uint8)
        a[::20, ::24] = 255
        assert not _exposed(a, 10)
        assert not _exposed(a[:, ::-1], 4)


@pytest.fixture
def images():
    return np.random.default_rng(23).integers(36, 218, (240, 480), np.uint8)


def setup(monkeypatch):
    tracker = StereoTracker(StereoDepth(_SyntheticRig()))
    # Control only the primary selector. Temporal search, current frame SGBM,
    # masking, texture, agreement and the reciprocal checks run unmodified.
    winner = [Surface(400, 216, 96)]
    monkeypatch.setattr(stereo_depth, "_surface", lambda *a, **kw: winner[0])
    monkeypatch.setattr(stereo_depth, "_vertical_surface", lambda *a, **kw: None)
    monkeypatch.setattr(stereo_depth, "_edge_surface", lambda *a, **kw: None)
    return tracker, winner


def test_reacquisition_uses_new_disparity_and_never_overrides_a_closer_match(monkeypatch, images):
    tracker, winner = setup(monkeypatch)
    assert tracker.observe(images[:, :400], images[:, 30:430], stamp=1) == winner[0]
    winner[0] = Surface(1200, 290, 112)
    current = np.roll(images, (3, -9), axis=(0, 1))
    got = tracker.observe(current[:, :400], current[:, 31:431], stamp=50_000_001)
    assert got == Surface(387, 207, 99)
    assert tracker.support == "track"
    winner[0] = Surface(350, 184, 140)
    assert tracker.observe(images[:, :400], images[:, 30:430], stamp=100_000_001) == winner[0]
    assert tracker.support == "tile"


@pytest.mark.parametrize(
    "fault", ["reset", "expired", "occluded", "wrong_row", "depth_change", "gone"]
)
def test_tracker_cannot_replay_an_old_distance(monkeypatch, images, fault):
    tracker, winner = setup(monkeypatch)
    a, b = images[:, :400], images[:, 30:430]
    assert tracker.observe(a, b, stamp=1) == winner[0]
    winner[0] = None
    stamp = 50_000_001
    if fault == "reset":
        tracker.reset()
    if fault == "expired":
        stamp = MAX_STEP_NS + 2
    if fault == "occluded":
        b = b.copy()
        b[75:115, 162:212] = 50
    if fault == "wrong_row":
        b = np.roll(b, 3, 0)
    if fault == "depth_change":
        b = images[:, 16:416]
    if fault == "gone":
        a = b = np.zeros_like(a)
    assert tracker.observe(a, b, stamp=stamp) is None
    assert tracker.support is None
    assert tracker.previous is None
    assert tracker.observe(images[:, :400], images[:, 30:430], stamp=stamp + 50_000_000) is None


def test_bad_time_clears_association(monkeypatch, images):
    tracker, winner = setup(monkeypatch)
    a, b = images[:, :400], images[:, 30:430]
    assert tracker.observe(a, b, stamp=10) == winner[0]
    with pytest.raises(SensorError, match="Out-of-order"):
        tracker.observe(a, b, stamp=10)
    assert tracker.previous is None


def test_background_track_cannot_fill_missing_evidence(monkeypatch, images):
    tracker, winner = setup(monkeypatch)
    a, b = images[:, :400], images[:, 16:416]
    winner[0] = Surface(750, 216, 96)
    assert tracker.observe(a, b, stamp=1) == winner[0]
    winner[0] = None
    # Even a freshly matched background patch does not establish a range
    # if the normal foreground search has just lost its evidence.
    assert tracker.observe(a, b, stamp=50_000_001) is None
    assert tracker.support is None


def test_worker_rechecks_the_pair_and_forgets_it_after_an_exposure_gap(monkeypatch, images):
    _, winner = setup(monkeypatch)
    a, b = images[:, :400], images[:, 30:430]

    def pairs(service, *, monitor):
        assert monitor
        yield 1, 1, a, b
        winner[0] = None
        yield 2, 50_000_001, a, images[:, 31:431]
        yield 3, 100_000_001, None, None
        yield 4, 150_000_001, a, b

    monkeypatch.setattr(stereo, "pairs", pairs)
    sent = []
    pipe = SimpleNamespace(send=sent.append, close=lambda: None)
    stereo._worker(pipe, _SyntheticRig(), "test")
    assert sent == [
        (1, 1, Surface(400, 216, 96)),
        (2, 50_000_001, Surface(387, 216, 96)),
        (3, 100_000_001, None),
        (4, 150_000_001, None),
    ]
