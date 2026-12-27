"""Archived v3 speech rules from d20ab02. Only for reconstructing published replays."""

from __future__ import annotations

from collections import deque

from wheelchair.live import stereo
from wheelchair.live.depth import SensorError
from wheelchair.live.native import FRAME_LIMIT_NS
from wheelchair.live.speech import RATE
from wheelchair.live.stereo import NS
from wheelchair.live.stereo_depth import Surface


class StereoAlerts:
    """Require three fresh matches. Brief dropouts may spare an in-flight phrase only."""

    MISSING_NS = NS // 5
    RECHECK_NS = NS // 10
    REARM_NS = NS // 2
    SETTLE_NS = NS
    REPEAT_NS = 5 * NS
    INTRO_SECONDS = 2.1

    def __init__(self):
        self.sequence = -1
        self.stamp = 0
        self.recent = deque(maxlen=3)
        self.uncertain_since = None
        self.stable_since = None
        self.spoken = None
        self.interrupted = False
        self.retry_after = 0
        self.last_close = None
        self.last_uncertain = None
        self.history = deque(maxlen=64)

    def _consensus(self, surface):
        self.recent.append(surface)
        if len(self.recent) == 3 and all(self.recent):
            depths = [item.depth_mm for item in self.recent]
            if len({item.cue for item in self.recent}) == 1 and max(depths) <= 1.1 * min(depths):
                return sorted(depths)[1]
        return None

    def _check_playback(self, speaker, surface, now):
        if self.spoken is None:
            return
        stamp, mm = self.spoken
        # Hold only the audio, never the measurement. Allow a short gap and
        # two more 20 Hz samples to confirm an already matching return.
        age = now - stamp
        if surface is None:
            if age < self.MISSING_NS:
                return
        elif (
            speaker.last == "stereoClose"
            and surface.cue == "stereoNear"
            and age < self.MISSING_NS + self.RECHECK_NS
        ):
            # A closer patch can change the distance sharply without contradicting
            # the categorical warning. Only new consensus renews the time limit.
            return
        elif age < self.MISSING_NS + self.RECHECK_NS and None in self.recent:
            depths = [mm] + [s.depth_mm for s in self.recent if s is not None]
            if surface.cue == self._band(speaker) and max(depths) <= 1.1 * min(depths):
                return
        # ALSA retains the original PCM in current even after playback.
        duration = len(speaker.clips[speaker.last]) / (2 * RATE)
        self.interrupted = bool(speaker.current) and now / NS - speaker.last_at < duration
        speaker.cancel()
        self.spoken = None

    @staticmethod
    def _band(speaker):
        return "stereoNear" if speaker.last == "stereoClose" else speaker.last

    @staticmethod
    def _fits(speaker, cue, now, end):
        # Leave headroom for callback scheduling before the end announcement.
        return not end or end - now >= len(speaker.clips[cue]) * NS // (2 * RATE) + NS // 10

    def _moving_through_band(self, speaker, cue, now, mm):
        """Defer numerical speech on a trend toward a different band.

        This guard only inhibits speech. Never publish a projected measurement.
        """
        if len(self.history) < 3:
            return False
        first, previous = self.history[0]
        elapsed = self.stamp - first
        if elapsed < NS // 2:
            return False
        lo, hi = (500, 1000) if cue == "stereoMid" else (1000, 2000)
        duration = len(speaker.clips[cue]) * NS // (2 * RATE)
        change = mm - previous
        # At a threshold, require a second interval of uninterrupted support
        # before speaking. A recent swing larger than the consensus tolerance
        # also needs to settle, even when the endpoint happens to return.
        margin = 0.06 * mm
        depths = [d for _, d in self.history]
        if max(depths) > 1.1 * min(depths):
            return True
        if mm - lo < margin or hi - mm < margin:
            if self.last_uncertain is not None and now - self.last_uncertain < 2 * self.SETTLE_NS:
                return True
        if abs(change) < mm * 0.03:
            return False
        return not lo + margin <= mm + duration * change / elapsed < hi - margin

    def _announce(self, speaker, cue, mm, now, end):
        """Schedule only from current consensus. Do not queue deferred speech."""
        stamp = self.stamp
        self.history.append((stamp, mm))
        while self.history and stamp - self.history[0][0] > NS:
            self.history.popleft()
        previous = self._band(speaker)
        same = previous == cue
        # A transient patch may disappear before a full range phrase.
        # Allow new mid/far evidence to settle after a loss or disagreement.
        # A close match gets a complete short word immediately instead.
        recovering = self.last_uncertain is not None and now - self.last_uncertain < self.SETTLE_NS
        close = cue == "stereoNear"
        escalation = close and previous in ("stereoMid", "stereoFar")
        # A short loss can cause repeated fragments of the same warning.
        # Apply the existing rearm rule to recent close repeats even when
        # an unavailable notice was played in between. Escalations bypass it.
        repeat_close = (
            close and self.last_close is not None and now - self.last_close < 2 * self.REPEAT_NS
        )
        if not close and self._moving_through_band(speaker, cue, now, mm):
            self.uncertain_since = None
            return
        if (recovering and not close) or (
            (self.interrupted or repeat_close)
            and not escalation
            and now - self.stable_since < self.REARM_NS
        ):
            return
        self.uncertain_since = None
        # Allow one early restart after cancellation, based only on
        # fresh stable evidence. Never resume a partial phrase.
        retry = self.interrupted and same and now >= self.retry_after
        elapsed = now / NS - speaker.last_at
        ready = elapsed >= (self.REPEAT_NS / NS if same else 2.5)
        if close and previous in ("stereoTest", "noDepth"):
            # Respond to a confirmed close reading as soon as the notice has ended.
            pause = len(speaker.clips[previous]) / (2 * RATE) + 0.1
            ready = elapsed >= (
                max(pause, self.INTRO_SECONDS) if previous == "stereoTest" else pause
            )
        brief = (
            recovering
            or previous == "stereoTest"
            or escalation
            or (
                self.last_close is not None
                and self.last_uncertain is not None
                and now - self.last_uncertain < 2 * self.SETTLE_NS
            )
        )
        key = "stereoClose" if close and brief else cue
        if retry:
            key = speaker.last
        if (escalation or retry or ready) and self._fits(speaker, key, now, end):
            if retry and not ready:
                self.retry_after = now + self.REPEAT_NS
            if close:
                self.last_close = now
            speaker.say(key, now / NS)
            self.interrupted = False
            self.spoken = stamp, mm

    def update(self, speaker, sequence: int, stamp: int, surface: Surface | None, *, end=0):
        now = stereo.boot_ns()
        if (
            sequence <= self.sequence
            or stamp <= self.stamp
            or not 0 <= now - stamp <= FRAME_LIMIT_NS
            or (self.stamp and stamp - self.stamp > FRAME_LIMIT_NS)
        ):
            if speaker.last != "noDepth":
                speaker.cancel()
            raise SensorError("Stale or out-of-order stereo results")
        self.sequence, self.stamp = sequence, stamp
        try:
            speaker.check()
            # Validate each reading even before there are three samples.
            cue = surface.cue if surface is not None else None
        except (RuntimeError, SensorError):
            speaker.cancel()
            raise
        mm = self._consensus(surface)
        if mm is not None:
            if self.stable_since is None:
                self.stable_since = now
            if self.spoken is not None:
                self.spoken = stamp, mm
                # Reacquiring the spoken band clears the loss timer even
                # while we defer starting another phrase.
                self.uncertain_since = None
            self._announce(speaker, cue, mm, now, end)
            return mm
        self.stable_since = None
        self.history.clear()
        if surface is None or len(self.recent) == 3:
            self.last_uncertain = now
        if self.uncertain_since is None:
            self.uncertain_since = now
        self._check_playback(speaker, surface, now)
        if (
            now - self.uncertain_since >= NS
            and speaker.last != "noDepth"
            and (speaker.last != "stereoTest" or now / NS - speaker.last_at >= self.INTRO_SECONDS)
            and self._fits(speaker, "noDepth", now, end)
        ):
            speaker.say("noDepth", now / NS)
        return None
