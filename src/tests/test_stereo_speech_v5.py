"""Exercise the first numerical warning and close repeats after lost depth."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")

from wheelchair.live import stereo
from wheelchair.live.speech import RATE, Speaker
from wheelchair.live.stereo_depth import Surface

pytestmark = pytest.mark.safety


@pytest.fixture
def stream(monkeypatch):
    speaker = Speaker(text_only=True, words=stereo.WORDS, clip_names=stereo.StereoAlerts.CLIP_NAMES)
    alerts = stereo.StereoAlerts()
    now = stereo.NS
    monkeypatch.setattr(stereo, "boot_ns", lambda: now)

    def step(depth, x=100, ms=50):
        nonlocal now
        count = RATE * ms // 1000
        speaker.render(bytearray(2 * count), count, None, None)
        now += ms * 1_000_000
        patch = Surface(depth, x, 120) if depth is not None else None
        return alerts.update(speaker, alerts.sequence + 1, now, patch)

    return step, speaker


@pytest.mark.parametrize("fault", [None, "gap", "jump", "switch", "boundary", "swing"])
def test_first_far_number_needs_unbroken_band_and_settled_patch(stream, fault):
    step, speaker = stream
    speaker.say(stereo.OPENING, 1)
    depth = 1030 if fault == "boundary" else 1080
    for frame in range(61):
        reading = depth
        if frame == 30:
            reading = {"gap": None, "switch": 900}.get(fault, depth)
        if fault == "swing" and frame == 55:
            reading = 1160
        step(reading, 220 if frame % 2 else 100)
    assert speaker.last == stereo.OPENING
    step(depth, 100 if fault == "jump" else 220)
    step(depth, 220)
    assert step(depth, 220) == depth
    assert speaker.last == (stereo.OPENING if fault else "stereoFar")


@pytest.fixture
def after_loss(stream):
    step, speaker = stream
    for _ in range(80):
        step(None)
    assert speaker.last == "noDepth"
    return step, speaker


def test_smooth_approach_still_cancels_on_immediate_disagreement(after_loss):
    step, speaker = after_loss
    for frame in range(20):
        step(1080 - 8 * frame)
    assert speaker.last == "noDepth"
    assert step(920) == 928
    assert speaker.last == "stereoMid"
    assert speaker.current
    assert step(1100) is None
    assert not speaker.current


@pytest.mark.parametrize(
    "fault", ["gap", "clock_gap", "jump", "reversal", "rapid", "long_clip", "short_track"]
)
def test_approach_excludes_ambiguous_or_short_lived_ranges(after_loss, fault):
    step, speaker = after_loss
    if fault == "long_clip":
        speaker.clips["stereoMid"] *= 2
    for frame in range(21):
        depth = 1130 - 12 * frame if fault == "rapid" else 1080 - 8 * frame
        if fault == "reversal" and frame == 12:
            depth = 1000
        if fault == "gap" and frame == 6:
            depth = None
        ms = 45 if fault == "short_track" else 50
        if fault == "clock_gap" and frame == 6:
            ms = 150
        step(depth, 200 if fault == "jump" and frame == 6 else 100, ms)
    assert speaker.last == "noDepth"


def test_recent_acceleration_can_veto_an_otherwise_steady_crossing(after_loss):
    step, speaker = after_loss
    # Over the full second the consensus has moved 135 mm. All that
    # motion occurred in the last half, fast enough to reach 500 mm mid-clip.
    for _ in range(11):
        step(1030)
    for frame in range(1, 10):
        step(1030 - 15 * frame)
    assert step(880) == 895
    assert speaker.last == "noDepth"


def test_receding_close_repeat_waits_for_rearm_after_loss(stream):
    step, speaker = stream
    step(None)
    for _ in range(15):
        step(380)
    assert speaker.last == "stereoClose"
    for _ in range(65):
        step(None)
    for frame in range(12):
        step(410 + 3 * frame)
        assert speaker.last == "noDepth"
    assert step(446) == 443
    assert speaker.last == "stereoClose"
