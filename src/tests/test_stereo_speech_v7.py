"""Fast range announcements are contingent on fresh measured samples."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
from wheelchair.live import stereo
from wheelchair.live.speech import RATE, Speaker
from wheelchair.live.stereo_depth import Surface

pytestmark = pytest.mark.safety


@pytest.mark.parametrize("pattern", ["settling", "plateau", "approach"])
@pytest.mark.parametrize(
    "fault", [None, "late", "drop", "jump", "busy", "prior_close", "end", "range"]
)
def test_early_phrase_requires_current_evidence(monkeypatch, pattern, fault):
    alerts = stereo.StereoAlerts()
    player = Speaker(text_only=True, words=stereo.WORDS, clip_names=stereo.StereoAlerts.CLIP_NAMES)
    notice = stereo.OPENING if pattern == "settling" else "noDepth"
    player.say(notice, 0)
    if fault == "prior_close":
        alerts.last_close = stereo.NS // 2
    depths = {
        "settling": [1100, 1120, 1140, 1160, 1180, 1200] + [1200] * 5,
        "plateau": [1500] * 13,
        "approach": [900 - i * 3 for i in range(7)],
    }[pattern]
    end = 2 * stereo.NS if fault == "end" else 0
    onset = 1_900_000_000 if pattern == "settling" else 2_000_000_000
    if fault == "busy":
        onset -= stereo.NS // 4
    now = 0
    monkeypatch.setattr(stereo, "boot_ns", lambda: now)

    def step(i, mm):
        nonlocal now
        stamp = onset + (i - len(depths) + 1) * 50_000_000
        if fault == "drop" and i < 3:
            stamp -= 25_000_000
        next_time = stamp + (75_000_000 if fault == "late" else 0)
        count = round((next_time - now) * RATE / stereo.NS)
        player.render(bytearray(2 * count), count, None, None)
        now = next_time
        x = 250 if fault == "jump" and i == 3 else 100
        if fault == "range" and i == 3:
            mm = 480
        return alerts.update(player, i, stamp, Surface(mm, x, 120), end=end)

    for i, depth in enumerate(depths):
        assert player.last == notice
        step(i, depth)
    if fault:
        assert player.last == notice
    else:
        assert player.last == ("stereoMid" if pattern == "approach" else "stereoFar")
        assert player.current
        assert step(len(depths), 480) is None
        assert not player.current


@pytest.mark.parametrize(
    "depths,spoken",
    [
        ((471, 470, 468), True),
        ((490, 480, 470), False),
        ((477, 485, 488), False),
        ((460, 470, 475), False),
    ],
)
def test_opening_releases_only_well_supported_close_warnings(monkeypatch, depths, spoken):
    alerts = stereo.StereoAlerts()
    player = Speaker(text_only=True, words=stereo.WORDS, clip_names=stereo.StereoAlerts.CLIP_NAMES)
    player.say(stereo.OPENING, 0)
    now = previous = 0
    monkeypatch.setattr(stereo, "boot_ns", lambda: now)
    pcm = bytearray()
    for index, mm in enumerate(depths):
        now = stereo.NS + index * 50_000_000
        samples = (now - previous) * RATE // stereo.NS
        chunk = bytearray(2 * samples)
        player.render(chunk, samples, None, None)
        pcm.extend(chunk)
        alerts.update(player, index, now, Surface(mm, 100, 100))
        previous = now
    assert pcm.startswith(player.clips[stereo.OPENING])
    assert player.last == ("stereoClose" if spoken else stereo.OPENING)


@pytest.mark.parametrize("times", [(750, 800, 1100), (750, 1050, 1100), (950, 1000, 1100)])
def test_early_close_requires_three_uninterrupted_pairs(monkeypatch, times):
    alerts = stereo.StereoAlerts()
    player = Speaker(text_only=True, words=stereo.WORDS, clip_names=alerts.CLIP_NAMES)
    player.say(stereo.OPENING, 0)
    now = 0
    monkeypatch.setattr(stereo, "boot_ns", lambda: now)
    for index, ms in enumerate(times):
        samples = (ms * 1_000_000 - now) * RATE // stereo.NS
        player.render(bytearray(2 * samples), samples, None, None)
        now = ms * 1_000_000
        alerts.update(player, index, now, Surface(400, 100, 100))
    assert player.last == stereo.OPENING
    assert not player.current


def test_startup_grace_does_not_rush_into_loss_notice(monkeypatch):
    alerts = stereo.StereoAlerts()
    player = Speaker(text_only=True, words=stereo.WORDS, clip_names=stereo.StereoAlerts.CLIP_NAMES)
    player.say(stereo.OPENING, 0)
    now = 0
    monkeypatch.setattr(stereo, "boot_ns", lambda: now)
    for i in range(1, 36):
        assert player.last == stereo.OPENING
        now = i * 50_000_000
        player.render(bytearray(RATE // 10), RATE // 20, None, None)
        alerts.update(player, i, now, None)
    assert player.last == "noDepth"
