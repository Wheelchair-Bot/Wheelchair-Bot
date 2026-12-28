"""Stress the speech scheduler on each version's saved, timestamped observations.

Age delays delivery to the scheduler. Output delay precedes each audible clip
in one interruptible slot. Duration uses actual 48 kHz samples, not measured
speaker latency. Drops remove observations *after* inference. Exposure stops,
the session deadline and the complete reference timeline remain fixed.
Intervals with missing reference cannot count as agreement. The phases reuse
the same footage and are not independent trials or evidence of device timing.
"""

from __future__ import annotations

import csv
import json
import statistics
from bisect import bisect_left, bisect_right
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch

from experiments.indoor_stereo.replay import RANGE_CUES, band
from experiments.stereo_v4 import replay as v4
from experiments.stereo_v6 import replay as v6
from wheelchair.live import stereo
from wheelchair.live.speech import RATE, load_clip
from wheelchair.live.stereo import NS, Surface

from .replay import RESULTS, warnings


class Playback:
    """Emulate a busy audio callback, retaining only timing and cancellation state."""

    stream = SimpleNamespace(active=True)
    alsa = None
    current = b""

    def __init__(self, clips, start, output_ms):
        self.clips = clips
        self.origin = self.now = start
        self.delay = output_ms * RATE // 1000
        self.events = []

    def check(self):
        pass

    def advance(self, now):
        self.now = now
        if self.current and round((now - self.origin) * RATE / NS) >= self.finish:
            self.current = b""

    def cancel(self):
        if self.current and self.last in RANGE_CUES:
            self.events[-1] = None
        self.current = b""

    def say(self, key, now):
        self.cancel()
        self.last, self.last_at = key, now
        self.current = self.clips[key]
        onset = round((self.now - self.origin) * RATE / NS) + self.delay
        self.finish = onset + len(self.current) // 2
        if key in RANGE_CUES:
            self.events.append((onset, self.finish, RANGE_CUES[key]))


def recording(rows):
    stamps = [r["stamp_ns"] for r in rows]
    end = stamps[-1] + int(statistics.median(b - a for a, b in zip(stamps, stamps[1:])))
    cutoff = end
    inputs = []
    for r in rows:
        if r["gate"] == "stop":
            cutoff = r["stamp_ns"] if inputs else stamps[0] + 8 * NS
            break
        if r["gate"] == "warming":
            continue
        surface = None
        if r["gate"] == "live" and r["raw_mm"]:
            surface = Surface(r["raw_mm"], r["x"], r["y"])
        inputs.append((r["index"], r["stamp_ns"], surface))
    samples = [round(r["elapsed_ns"] * RATE / NS) for r in rows]
    reference = [band(r["nearest_mm"]) for r in rows]
    return stamps[0], end, cutoff, inputs, samples, reference


def simulate(scene, scheduler, clips, age_ms, output_ms, skip, phase):
    start, end, cutoff, inputs, samples, reference = scene
    audio = Playback(clips, start, output_ms)
    alerts = scheduler()
    audio.say(alerts.OPENING, start / NS)
    with patch.object(stereo, "boot_ns", lambda: audio.now):
        for index, stamp, surface in inputs:
            if skip and index % skip == phase:
                continue
            now = stamp + age_ms * 1_000_000
            if now >= cutoff:
                audio.advance(cutoff)
                break
            audio.advance(now)
            try:
                alerts.update(audio, index, stamp, surface, end=end)
            except stereo.SensorError:
                break
        else:
            audio.advance(cutoff)
    audio.cancel()

    # Score against every original sample, including observations skipped above.
    matched = 0
    for event in audio.events:
        if event is None:
            continue
        onset, finish, cue = event
        first = bisect_right(samples, onset) - 1
        last = bisect_left(samples, finish)
        matched += first < last and all(b == cue for b in reference[first:last])
    return dict(
        runs=1,
        silent=int(not audio.events),
        starts=len(audio.events),
        cuts=audio.events.count(None),
        throughout=matched,
    )


def study():
    def warned(folder):
        scenes = json.loads((folder / "summary.json").read_text())["scenes"]
        return {s["name"] for s in scenes if warnings(s)}

    gained = warned(RESULTS) - warned(v6.RESULTS)
    for version, folder, scheduler in (
        ("v6", v6.RESULTS, v4.V6Alerts),
        ("v7", RESULTS, stereo.StereoAlerts),
    ):
        clips = {
            key: load_clip(scheduler.CLIP_NAMES.get(key, key))
            for key in (*RANGE_CUES, scheduler.OPENING, "noDepth")
        }
        data = {name: v4.load(name, folder) for name in v4.SCENES}
        v4.restore_sessions(data, folder)
        recordings = {name: recording(rows) for name, rows in data.items()}
        for age, output in ((0, 0), (20, 20), (30, 40), (50, 50), (100, 100)):
            for skip in ((0, 2, 3, 5, 10, 20, 30) if age <= 20 else (0,)):
                totals = Counter()
                for phase in range(skip or 1):
                    for name, scene in recordings.items():
                        row = simulate(scene, scheduler, clips, age, output, skip, phase)
                        totals.update(row)
                        if name in gained:
                            totals.update({"gained_" + k: v for k, v in row.items()})
                yield dict(
                    version=version,
                    age_ms=age,
                    output_ms=output,
                    drop_every=skip,
                    phases=skip or 1,
                    **totals,
                )


if __name__ == "__main__":
    results = list(study())
    with (RESULTS / "stress.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
