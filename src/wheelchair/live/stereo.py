"""Foreground stereo calibration, timed observation and offline synthetic checks."""

from __future__ import annotations

import multiprocessing
import time
from collections import deque
from contextlib import contextmanager

import cv2
import numpy as np

from wheelchair.wheelchairs.profiles import PROFILES

from .depth import SensorError
from .native import FRAME_LIMIT_NS, boot_ns, camera_session, offroad
from .speech import RATE, Speaker
from .stereo_cal import MIN_VIEWS, Calibration, Calibrator
from .stereo_depth import TILE, StereoDepth, Surface
from .stereo_input import pairs, unit_id
from .stereo_track import StereoTracker

NS = 1_000_000_000
WORDS = {
    "stereoTest": "Stereo test only.",
    "stereoNear": "Under half a meter.",
    "stereoClose": "Close.",
    "stereoMid": "Half a meter to one meter.",
    "stereoFar": "One to two meters.",
    "noDepth": "Distance unavailable.",
    "stereoEnd": "Stereo test finished.",
}


def _worker(pipe, setup, unit, service="camerad"):
    """All blocking VisionIPC and OpenCV operations run apart from the watchdog."""
    try:
        cv2.setNumThreads(2)
        cv2.ocl.setUseOpenCL(False)
        if isinstance(setup, Calibrator):
            for _, _, narrow, wide in pairs(service):
                accepted = setup.add(narrow, wide)
                pipe.send((setup.count, accepted))
                if setup.count == MIN_VIEWS:
                    pipe.send(setup.solve(unit))
                    return
                time.sleep(2)  # Give the tester time to move and hold the next pose.
        else:
            matcher = StereoTracker(StereoDepth(setup))
            for sequence, stamp, narrow, wide in pairs(service, monitor=True):
                if narrow is None:
                    matcher.reset()
                    surface = None
                else:
                    surface = matcher.observe(narrow, wide, stamp=stamp)
                pipe.send((sequence, stamp, surface))
    except Exception as error:
        pipe.send(str(error) or type(error).__name__)
    finally:
        pipe.close()


@contextmanager
def _session(params, start_camera, setup, unit):
    ctx = multiprocessing.get_context("spawn")
    with camera_session(params, "stereo", start_camera):
        reader, writer = ctx.Pipe(duplex=False)
        worker = ctx.Process(target=_worker, args=(writer, setup, unit))
        with reader, writer:
            worker.start()
            writer.close()
            try:
                yield reader
            finally:
                if worker.is_alive():
                    worker.terminate()
                worker.join(timeout=1)
                if worker.is_alive():
                    worker.kill()
                    worker.join()


def _read(reader, params, deadline, end=0):
    while True:
        offroad(params)
        now = boot_ns()
        if end and now >= end and end <= deadline:
            return None
        remaining = (min(deadline, end or deadline) - now) / NS
        if remaining <= 0:
            raise SensorError("Stereo capture or processing timed out")
        if reader.poll(min(0.1, remaining)):
            try:
                message = reader.recv()
            except EOFError as error:
                raise SensorError("Stereo worker disconnected") from error
            offroad(params)
            if boot_ns() >= deadline:
                raise SensorError("Stereo capture or processing timed out")
            if isinstance(message, str):
                raise SensorError(message)
            return message


def _calibrate(args, params, unit):
    if args.calibration.exists():
        raise SensorError("Choose a new --calibration filename to keep the previous fit")
    setup = Calibrator(args.square_mm)
    print(f"Hold the entire checkerboard still. Need {MIN_VIEWS} distinct poses.", flush=True)
    with _session(params, args.start_camera, setup, unit) as reader:
        end = boot_ns() + args.seconds * NS
        while True:
            message = _read(reader, params, min(end, boot_ns() + 20 * NS))
            if isinstance(message, Calibration):
                break
            count, accepted = message
            detail = "Captured" if accepted else "Missing or similar pose"
            print(f"{detail} · {count}/{MIN_VIEWS} · vary position and tilt", flush=True)
    offroad(params)
    message.save(args.calibration)
    print(f"Saved {args.calibration} · fitted separation {abs(message.baseline_mm):.1f} mm")
    print("Verify against independently measured targets before interpreting any range.")


def announce_failure(speaker, now):
    """Keep a playing loss notice intact. A past notice cannot cover a new fault."""
    if speaker.last == "noDepth" and speaker.current:
        # The callback consumes current. ALSA retains the buffer after playback.
        if not speaker.alsa or now / NS - speaker.last_at < len(speaker.current) / (2 * RATE):
            return
    speaker.say("noDepth", now / NS)


class StereoAlerts:
    """Require three fresh matches. Brief dropouts may spare an in-flight phrase only."""

    MISSING_NS = NS // 5
    RECHECK_NS = NS // 10
    REARM_NS = NS // 2
    SETTLE_NS = NS
    REPEAT_NS = 5 * NS
    PAUSE_SECONDS = 0.1
    BOUNDARY_MM = 15  # 3% either side of 500 mm, for the word "Close" only.
    PATCH_RADIUS = 2 * TILE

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
        stamp, mm, previous = self.spoken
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
        elif speaker.last == "stereoClose" and age < self.MISSING_NS:
            # An isolated jump to another patch or jitter at the boundary
            # does not establish that the close surface disappeared.
            jitter = mm >= 500 - self.BOUNDARY_MM and surface.depth_mm <= 500 + self.BOUNDARY_MM
            if jitter or self._spread((previous, surface)) > self.PATCH_RADIUS:
                return
        elif age < self.MISSING_NS + self.RECHECK_NS and None in self.recent:
            depths = [mm] + [s.depth_mm for s in self.recent if s is not None]
            if surface.cue == self._band(speaker) and max(depths) <= 1.1 * min(depths):
                return
        self._cancel(speaker, now)

    def _cancel(self, speaker, now):
        # ALSA retains the original PCM in current even after playback.
        duration = len(speaker.clips[speaker.last]) / (2 * RATE)
        self.interrupted = bool(speaker.current) and now / NS - speaker.last_at < duration
        speaker.cancel()
        self.spoken = None

    @staticmethod
    def _band(speaker):
        return "stereoNear" if speaker.last == "stereoClose" else speaker.last

    @staticmethod
    def _spread(patches):
        xs = [p.x for p in patches]
        ys = [p.y for p in patches]
        return max(max(xs) - min(xs), max(ys) - min(ys))

    @classmethod
    def _finished(cls, speaker, now, *, immediate=False):
        # Never replace the tail of a startup or loss notice on a slow output.
        if speaker.stream is not None and speaker.current:
            return False
        if speaker.alsa and speaker.alsa.process and speaker.alsa.process.poll() is None:
            return False
        duration = len(speaker.clips[speaker.last]) / (2 * RATE)
        return now / NS - speaker.last_at >= duration + (0 if immediate else cls.PAUSE_SECONDS)

    @staticmethod
    def _fits(speaker, cue, now, end):
        # Leave headroom for callback scheduling before the end announcement.
        return not end or end - now >= len(speaker.clips[cue]) * NS // (2 * RATE) + NS // 10

    def _moving_through_band(self, speaker, cue, now, mm):
        """Defer numerical speech on a trend toward a different band.

        This guard only inhibits speech. Never publish a projected measurement.
        """
        if speaker.last == "stereoTest" and now - self.stable_since < self.SETTLE_NS:
            return True
        if len(self.history) < 3:
            return False
        first, previous, _ = self.history[0]
        elapsed = self.stamp - first
        if elapsed < NS // 2:
            return False
        lo, hi = (500, 1000) if cue == "stereoMid" else (1000, 2000)
        duration = len(speaker.clips[cue]) * NS // (2 * RATE)
        # After a gap, use two seconds of evidence for distant readings
        # or jumps between widely separated patches, even in the same band.
        shifted = self._spread([p for _, _, p in self.history]) >= 2 * self.PATCH_RADIUS
        if self.last_uncertain is not None and now - self.stable_since < 2 * self.SETTLE_NS:
            if cue == "stereoFar" or shifted:
                return True
        # Changes of patch within one consensus tolerance of a band edge
        # can flip the phrase even when the median looks stationary.
        if shifted and min(mm - lo, hi - mm) < 0.10 * mm:
            return True
        # Repeating a distant number is low priority. Wait out swings
        # larger than the trend deadband even if their net change is zero.
        if cue == speaker.last == "stereoFar":
            recent = [d for t, d, _ in self.history if self.stamp - t <= self.REARM_NS]
            if max(recent) > 1.03 * min(recent):
                return True
        change = mm - previous
        # At a threshold, require a second interval of uninterrupted support
        # before speaking. A recent swing larger than the consensus tolerance
        # also needs to settle, even when the endpoint happens to return.
        margin = 0.06 * mm
        depths = [d for _, d, _ in self.history]
        if max(depths) > 1.1 * min(depths):
            return True
        if mm - lo < margin or hi - mm < margin:
            if self.last_uncertain is not None and now - self.last_uncertain < 2 * self.SETTLE_NS:
                return True
        if abs(change) < mm * 0.03:
            return False
        return not lo + margin <= mm + duration * change / elapsed < hi - margin

    def _tentative_close(self, previous, mm, escalation):
        # Near the cutoff, avoid starting a word on a boundary flicker
        # or a receding patch. Strong escalations bypass repeat/spatial checks.
        depths = [s.depth_mm for s in self.recent]
        if min(depths) >= 500 - self.BOUNDARY_MM or (mm >= 450 and depths[-1] > 1.02 * depths[0]):
            return True
        # After a loss notice, a coherent return well inside the close
        # band (under 400 mm) gets the first available playback slot.
        return not escalation and (
            self._spread(self.recent) >= self.PATCH_RADIUS
            or (previous == "noDepth" and self.last_close is not None and mm >= 400)
        )

    def _announce(self, speaker, cue, mm, now, end):
        """Schedule only from current consensus. Do not queue deferred speech."""
        stamp = self.stamp
        self.history.append((stamp, mm, self.recent[-1]))
        while self.history and stamp - self.history[0][0] > NS:
            self.history.popleft()
        previous = self._band(speaker)
        same = previous == cue
        # A transient patch may disappear before a full range phrase.
        # Allow new mid/far evidence to settle after a loss or disagreement.
        # Strong close matches qualify immediately for a short word.
        recovering = self.last_uncertain is not None and now - self.last_uncertain < self.SETTLE_NS
        close = cue == "stereoNear"
        escalation = close and previous in ("stereoMid", "stereoFar")
        # A short loss can cause repeated fragments of the same warning.
        # Recent repeats keep their rearm time. After a loss notice only
        # a brief confirmation is needed. No range is held in either case.
        repeat_close = (
            close and self.last_close is not None and now - self.last_close < 2 * self.REPEAT_NS
        )
        if (
            close
            and now - self.stable_since < self.MISSING_NS
            and self._tentative_close(previous, mm, escalation)
        ):
            return
        if not close and self._moving_through_band(speaker, cue, now, mm):
            self.uncertain_since = None
            return
        if (recovering and not close) or (
            (self.interrupted or (repeat_close and same))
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
        if previous in ("stereoTest", "noDepth"):
            early = close or (previous == "stereoTest" and cue == "stereoMid")
            ready = (early or ready) and self._finished(speaker, now, immediate=close)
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
            self.spoken = stamp, mm, self.recent[-1]

    def update(self, speaker, sequence: int, stamp: int, surface: Surface | None, *, end=0):
        now = boot_ns()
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
            if self.spoken is not None and cue != self._band(speaker):
                self._cancel(speaker, now)
            if self.spoken is not None:
                self.spoken = stamp, mm, surface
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
            and (speaker.last != "stereoTest" or self._finished(speaker, now))
            and self._fits(speaker, "noDepth", now, end)
        ):
            speaker.say("noDepth", now / NS)
        return None


def _monitor(reader, params, speaker, seconds, reference_mm):
    alerts = StereoAlerts()
    deadline = boot_ns() + 20 * NS
    end = report_at = count = stable = max_age = 0
    errors = []
    while not end or boot_ns() < end:
        message = _read(reader, params, deadline, end)
        now = boot_ns()
        if message is None or (end and now >= end):
            break
        if not end:
            end = now + seconds * NS
        mm = alerts.update(speaker, *message, end=end)
        deadline = alerts.stamp + FRAME_LIMIT_NS
        age = (now - alerts.stamp) / 1e6
        max_age = max(max_age, age)
        count += 1
        if mm is not None:
            stable += 1
            if reference_mm is not None:
                errors.append(abs(mm - reference_mm))
        if now >= report_at:
            detail = f"camera depth ~{mm} mm" if mm else "distance unavailable"
            print(f"Pair {alerts.sequence} · {detail} · age {age:.0f} ms", flush=True)
            report_at = now + NS
    print(f"{stable}/{count} stable samples · oldest result {max_age:.0f} ms")
    if errors:
        median, p95 = np.percentile(errors, [50, 95])
        print(f"Absolute error vs {reference_mm} mm · median {median:.0f} mm · p95 {p95:.0f} mm")


def run_stereo(args, device):
    from openpilot.common.params import Params

    params = Params()
    offroad(params)
    unit = unit_id()
    cv2.setNumThreads(2)
    print(f"{device} · stationary stereo bench only · no clearance information", flush=True)
    if args.action == "calibrate":
        _calibrate(args, params, unit)
        return
    setup = Calibration.load(args.calibration, unit)
    offroad(params)
    print(f"{PROFILES[args.chair].name} · axial distance from the camera", flush=True)
    with Speaker(words=WORDS) as speaker:
        offroad(params)
        speaker.say("stereoTest", boot_ns() / NS)
        try:
            with _session(params, args.start_camera, setup, unit) as reader:
                try:
                    _monitor(reader, params, speaker, args.seconds, args.reference_mm)
                except (Exception, KeyboardInterrupt):
                    # Cancel any old range before waiting for camera cleanup.
                    if speaker.last != "noDepth":
                        speaker.cancel()
                    raise
        except (Exception, KeyboardInterrupt):
            offroad(params)
            announce_failure(speaker, boot_ns())
            speaker.finish()
            raise
        offroad(params)
        speaker.say("stereoEnd", boot_ns() / NS)
        speaker.finish()


class _SyntheticRig:
    """Identity rectification solely for the closed synthetic demo."""

    size = (400, 240)

    def rectification(self):
        y, x = np.indices(self.size[::-1], dtype=np.float32)
        return (x, y), (x, y), 400.0, 30.0


def demo(text_only):
    """Run the real matcher on deterministic planes without touching hardware."""
    print("Synthetic stereo test. No cameras or chair. Simulated scale only.", flush=True)
    cv2.setNumThreads(2)
    matcher = StereoDepth(_SyntheticRig())
    rng = np.random.default_rng(112)
    with Speaker(text_only, WORDS) as speaker:

        def play(cue):
            speaker.say(cue, boot_ns() / NS)
            if not text_only:
                time.sleep(len(speaker.clips[cue]) / (2 * RATE) + 0.25)
                speaker.check()

        play("stereoTest")
        for target, shift in [(400, 30), (750, 16), (1500, 8), (None, 0)]:
            texture = rng.integers(30, 225, (240, 440), dtype=np.uint8)
            result = matcher.observe(texture[:, :400], texture[:, shift : shift + 400])
            value = result.depth_mm if result else None
            if value != target:
                raise SensorError("Synthetic stereo check failed")
            print(
                f"Expected {target} mm · found {value} mm" if result else "No valid disparity",
                flush=True,
            )
            play(result.cue if result else "noDepth")
            if result and result.cue == "stereoNear":
                play("stereoClose")
        speaker.say("stereoEnd", boot_ns() / NS)
        speaker.finish()
