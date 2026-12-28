"""Exercise speech handoffs with the actual clips and a 20 Hz camera clock."""

from types import SimpleNamespace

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
    pcm = bytearray()
    now = stereo.NS
    monkeypatch.setattr(stereo, "boot_ns", lambda: now)

    def step(depth, x=100):
        nonlocal now
        chunk = bytearray(2 * (RATE // 20))
        speaker.render(chunk, RATE // 20, None, None)
        pcm.extend(chunk)
        now += stereo.NS // 20
        patch = Surface(depth, x, 120) if depth is not None else None
        return alerts.update(speaker, alerts.sequence + 1, now, patch)

    return step, speaker, pcm


@pytest.mark.parametrize("near,other,x", [(390, 760, 200), (490, 506, 100)])
def test_brief_patch_switch_or_boundary_jitter_preserves_word_only(stream, near, other, x):
    step, speaker, pcm = stream
    step(None)
    for _ in range(7):
        step(near)
    assert speaker.last == "stereoClose"
    assert step(other, x) is None
    assert [step(near) for _ in range(3)] == [None, None, near]
    for _ in range(10):
        step(near)
    assert pcm.count(speaker.clips["stereoClose"]) == 1


def test_confirmed_change_cuts_word_even_inside_grace(stream):
    step, speaker, _ = stream
    step(None)
    for _ in range(3):
        step(380)
    assert speaker.last == "stereoClose"
    assert [step(900, 220) for _ in range(2)] == [None, None]
    assert speaker.current
    assert step(900, 220) == 900
    assert not speaker.current


def test_unconfirmed_background_never_renews_deadline(stream):
    step, speaker, _ = stream
    step(None)
    for _ in range(3):
        step(380)
    for depth in (700, 1500, 700):
        assert step(depth, 220) is None
        assert speaker.current
    assert step(1500, 220) is None
    assert not speaker.current


def test_numerical_warning_gets_no_patch_switch_grace(stream):
    step, speaker, _ = stream
    for _ in range(3):
        step(380)
    assert speaker.last == "stereoNear"
    assert step(900, 220) is None
    assert not speaker.current


def test_startup_waits_for_real_audio_tail_then_speaks_close(stream):
    step, speaker, pcm = stream
    speaker.stream = SimpleNamespace(active=True)
    speaker.say(stereo.OPENING, -2)  # Elapsed wall time alone would permit replacement.
    for _ in range(3):
        step(380)
    assert speaker.last == stereo.OPENING
    for _ in range(50):
        step(380)
    assert speaker.clips[stereo.OPENING] in pcm
    assert speaker.clips["stereoClose"] in pcm


def test_late_exposure_and_brief_boundary_crossing_do_not_launch_fragments(stream):
    step, speaker, _ = stream
    speaker.say(stereo.OPENING, -2)
    assert [step(720) for _ in range(3)] == [None, None, 720]
    assert speaker.last == stereo.OPENING
    assert [step(493) for _ in range(3)] == [None, None, 493]
    assert speaker.last == stereo.OPENING
    for _ in range(4):
        step(493)
    assert speaker.last == "stereoClose"


def test_distant_recovery_needs_two_seconds_of_consensus(stream):
    step, speaker, _ = stream
    step(None)
    for _ in range(42):
        step(1300)
    assert speaker.last is None
    assert step(1300) == 1300
    assert speaker.last == "stereoFar"


@pytest.mark.parametrize("backend", ["alsa", "stream"])
@pytest.mark.parametrize("notice", ["noDepth", stereo.OPENING])
@pytest.mark.parametrize("depth,expected", [(710, "stereoMid"), (1400, "stereoFar")])
def test_slow_output_finishes_notice_before_number(stream, backend, notice, depth, expected):
    step, speaker, _ = stream
    speaker.say(notice, -2)
    if backend == "alsa":
        speaker.alsa = SimpleNamespace(
            process=SimpleNamespace(poll=lambda: None), check=lambda: None, play=lambda pcm: None
        )
    else:
        speaker.stream = SimpleNamespace(active=True)
        speaker.current += bytes(2 * RATE)
    for _ in range(28):
        step(depth)
    assert speaker.last == notice
    if backend == "alsa":
        speaker.alsa.process.poll = lambda: 0
    else:
        speaker.current = b""
    assert step(depth) == depth
    assert speaker.last == expected


@pytest.mark.parametrize("depth", [360, 460])
def test_strong_close_return_after_loss_skips_rearm(stream, depth):
    step, speaker, _ = stream
    step(None)
    for _ in range(15):
        step(380)
    for _ in range(65):
        step(None)
    assert speaker.last == "noDepth"
    assert [step(depth) for _ in range(3)] == [None, None, depth]
    if depth == 460:
        assert speaker.last == "noDepth"
        for _ in range(4):
            step(depth)
    assert speaker.last == "stereoClose"


def test_patch_jumps_at_band_edge_defer_number_until_settled(stream):
    step, speaker, _ = stream
    step(None)
    for frame in range(60):
        step(1080, 100 if frame % 2 else 220)
    assert speaker.last is None
    for _ in range(22):
        assert step(1080) == 1080
    assert speaker.last == "stereoFar"


def test_distant_repeat_waits_out_reversing_motion(stream):
    step, speaker, _ = stream
    for _ in range(6):
        step(1400)
    assert speaker.last == "stereoFar"
    first = speaker.last_at
    for frame in range(110):
        assert step(1400 if frame % 2 else 1460)
    assert speaker.last_at == first
    for _ in range(25):
        step(1400)
    assert speaker.last_at > first
