"""Replay the production stereo speech callback at an isolated 20 Hz bench cadence."""

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")

from wheelchair.live import stereo
from wheelchair.live.depth import SensorError
from wheelchair.live.speech import RATE, Speaker
from wheelchair.live.stereo_depth import Surface

pytestmark = pytest.mark.safety
STEP = stereo.NS // 20


class Replay:
    def __init__(self, monkeypatch):
        self.speaker = Speaker(
            text_only=True, words=stereo.WORDS, clip_names=stereo.StereoAlerts.CLIP_NAMES
        )
        self.alerts = stereo.StereoAlerts()
        self.pcm = bytearray()
        self.events = []
        self.frame = 0
        self.now = stereo.NS
        monkeypatch.setattr(stereo, "boot_ns", lambda: self.now)

    def step(self, depth, **kwargs):
        chunk = bytearray(2 * (RATE // 20))
        self.speaker.render(chunk, RATE // 20, None, None)
        self.pcm.extend(chunk)
        last = self.speaker.last_at
        surface = Surface(depth, 200, 120) if depth is not None else None
        result = self.alerts.update(self.speaker, self.frame, self.now, surface, **kwargs)
        if self.speaker.last_at != last:
            self.events.append((self.frame, self.speaker.last))
        self.frame += 1
        self.now += STEP
        return result

    def run(self, depth, count):
        return [self.step(depth) for _ in range(count)]


def test_thin_target_replays_entire_phrase_without_holding_a_measurement(monkeypatch):
    # The original 60-frame 3X thin-target control dropped matches at these indices.
    replay = Replay(monkeypatch)
    gaps = {11, 26, 27, 28}
    depths = [399 if i in {5, 7, 8, 9, 14} else 400 for i in range(60)]
    samples = [replay.step(None if i in gaps else depth) for i, depth in enumerate(depths)]
    rejected = {0, 1, 11, 12, 13, 26, 27, 28, 29, 30}
    assert {i for i, mm in enumerate(samples) if mm is None} == rejected
    assert replay.events == [(2, "stereoNear")]
    assert replay.speaker.clips["stereoNear"] in replay.pcm


@pytest.mark.parametrize("depth", [490, 500, 1300])
def test_conflict_within_or_across_bands_cancels_immediately(monkeypatch, depth):
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    assert replay.speaker.current
    assert replay.step(depth) is None
    assert not replay.speaker.current
    assert replay.events == [(2, "stereoNear")]


def test_no_grace_for_disagreement_around_the_previous_median(monkeypatch):
    replay = Replay(monkeypatch)
    for depth in (400, 370, 405):
        replay.step(depth)
    assert replay.speaker.current
    assert replay.step(436) is None
    assert not replay.speaker.current


def test_stale_during_dropout_cancels_immediately(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    replay.step(None)
    assert replay.speaker.current
    replay.now += stereo.FRAME_LIMIT_NS
    with pytest.raises(SensorError, match="Stale"):
        replay.step(400)
    assert not replay.speaker.current


def test_invalid_range_and_audio_fault_cancel_immediately(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    with pytest.raises(SensorError, match="outside"):
        replay.step(2200)
    assert not replay.speaker.current
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    replay.speaker.underflow = True
    with pytest.raises(RuntimeError, match="interrupted"):
        replay.step(400)
    assert not replay.speaker.current


def test_matching_but_unconfirmed_returns_do_not_extend_grace(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    for depth in (None, 400, None, 400):
        assert replay.step(depth) is None
    assert replay.speaker.current
    replay.step(400)
    replay.step(None)
    assert not replay.speaker.current


def test_persistent_loss_stops_range_and_finishes_unavailable(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    assert replay.run(None, 4) == [None] * 4
    assert not replay.speaker.current
    replay.run(None, 70)
    assert replay.events == [(2, "stereoNear"), (25, "noDepth")]
    assert replay.speaker.clips["noDepth"] in replay.pcm


def test_stable_recovery_restarts_an_interrupted_cue_from_the_beginning(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    replay.run(None, 5)
    assert replay.run(400, 3) == [None, None, 400]
    assert not replay.speaker.current
    replay.run(400, 60)
    assert replay.events == [(2, "stereoNear"), (22, "stereoNear")]
    assert replay.pcm.count(replay.speaker.clips["stereoNear"]) == 1


def test_completed_cue_keeps_its_normal_repeat_limit(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(400, 42)
    replay.run(None, 5)
    replay.run(400, 56)
    assert replay.events == [(2, "stereoNear"), (102, "stereoNear")]


def test_flapping_cannot_produce_repeated_fragments(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    for _ in range(12):
        replay.run(None, 5)
        replay.run(400, 4)
    assert replay.events == [(2, "stereoNear"), (25, "noDepth")]
    assert replay.speaker.clips["noDepth"] in replay.pcm


def test_one_early_restart_at_most_per_repeat_interval(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(400, 5)
    for _ in range(4):
        replay.run(None, 5)
        replay.run(400, 14)
    assert replay.events == [(2, "stereoNear"), (22, "stereoNear")]


@pytest.mark.parametrize("depth", [400, 750, 1500, None])
def test_no_late_start_before_planned_end(monkeypatch, depth):
    replay = Replay(monkeypatch)
    end = replay.now + 3 * stereo.NS // 2
    while replay.now < end:
        replay.step(depth, end=end)
    assert replay.events == []


def test_close_word_completes_in_brief_desk_window(monkeypatch):
    # The desk replay lost consensus within 590 ms of the first usable range.
    replay = Replay(monkeypatch)
    replay.run(None, 3)
    assert replay.run(397, 3) == [None, None, 397]
    replay.run(410, 8)
    assert replay.run(None, 4) == [None] * 4
    assert replay.events == [(5, "stereoClose")]
    assert replay.speaker.clips["stereoClose"] in replay.pcm
    assert not replay.speaker.current
    replay.run(400, 42)
    # Close and the numerical near cue share a single repeat timer.
    assert replay.events == [(5, "stereoClose")]


def test_new_close_surface_preempts_cancelled_far_range(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(1500, 6)
    assert replay.step(360) is None
    assert not replay.speaker.current
    assert replay.run(360, 2) == [None, 360]
    assert replay.events == [(2, "stereoFar"), (8, "stereoClose")]
    assert replay.speaker.current == replay.speaker.clips["stereoClose"]
    replay.run(360, 12)
    assert replay.speaker.clips["stereoClose"] in replay.pcm


@pytest.mark.parametrize("conflict", [530, 1150])
def test_compact_warning_cancels_on_band_conflict(monkeypatch, conflict):
    replay = Replay(monkeypatch)
    replay.run(None, 3)
    replay.run(420, 3)
    assert replay.speaker.last == "stereoClose"
    assert replay.step(None) is None
    assert replay.step(420) is None
    assert replay.speaker.current
    assert replay.step(conflict) is None
    assert not replay.speaker.current


def test_recovery_requires_sustained_support_for_nonurgent_phrase(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(None, 3)
    assert replay.run(1280, 4) == [None, None, 1280, 1280]
    assert replay.events == []
    replay.run(None, 1)
    replay.run(730, 21)
    assert replay.events == []
    replay.step(730)
    assert replay.events == [(29, "stereoMid")]
    replay.run(730, 40)
    assert replay.speaker.clips["stereoMid"] in replay.pcm


def test_repeated_confirmed_returns_do_not_cut_off_live_mid_range(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(750, 4)
    # Each single-frame gap is followed by a fresh, confirmed reading.
    for _ in range(10):
        assert replay.step(None) is None
        assert replay.run(750, 3) == [None, None, 750]
    assert replay.events == [(2, "stereoMid")]
    assert replay.speaker.clips["stereoMid"] in replay.pcm


def test_close_word_can_finish_on_near_evidence_without_extending_consensus(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(None, 3)
    replay.run(420, 3)
    assert replay.speaker.last == "stereoClose"
    for depth in (300, 420, 300, 420, 300):
        assert replay.step(depth) is None
        assert replay.speaker.current
    # At 300 ms, the measured range still lacks a fresh consensus.
    assert replay.step(420) is None
    assert not replay.speaker.current
    assert replay.events == [(5, "stereoClose")]


def test_no_numerical_start_while_approaching_next_band(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(None, 3)
    for frame in range(27):
        replay.step(625 - frame * 2)
    assert replay.events == []
    replay.run(573, 30)
    assert [cue for _, cue in replay.events] == ["stereoMid"]


def test_terminal_fault_preserves_only_an_active_loss_notice(monkeypatch):
    replay = Replay(monkeypatch)
    replay.run(None, 25)
    speaker = replay.speaker
    assert speaker.last == "noDepth"
    started = speaker.last_at
    replay.now += stereo.FRAME_LIMIT_NS
    with pytest.raises(SensorError, match="Stale"):
        replay.step(None)
    remaining = speaker.current
    assert 0 < len(remaining) < len(speaker.clips["noDepth"])
    stereo.announce_failure(speaker, replay.now)
    assert speaker.last_at == started
    assert speaker.current == remaining
    speaker.cancel()
    stereo.announce_failure(speaker, replay.now)
    assert speaker.last_at > started
    assert speaker.current == speaker.clips["noDepth"]
    # ALSA retains a full buffer even after the player finishes.
    speaker.alsa = type("FakeAlsa", (), {"play": lambda self, pcm: None})()
    replay.now += 5 * stereo.NS
    stereo.announce_failure(speaker, replay.now)
    assert speaker.last_at == replay.now / stereo.NS
