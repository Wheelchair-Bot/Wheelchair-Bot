"""Clock the actual alert state and speaker PCM at the recorded frame times."""

from __future__ import annotations

import csv
import json
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np

from wheelchair.live import stereo
from wheelchair.live.speech import RATE, Speaker
from wheelchair.live.stereo import NS
from wheelchair.live.stereo_depth import MAX_MM, MIN_MM, Surface
from wheelchair.live.stereo_input import ExposureWindow
from wheelchair.live.vision import ExposureError

from .alerts_v3 import StereoAlerts as V3Alerts
from .measure import OUT, SCENES
from .videos import VIDEOS

# Historical reports retain the original, longer startup announcement.
WORDS = {
    "stereoTest": "Stereo test only.",
    **{k: v for k, v in stereo.WORDS.items() if k != stereo.OPENING},
}
AUDIO = Path("dist/indoor-stereo/audio")
RANGES = ("stereoNear", "stereoMid", "stereoFar")
RANGE_CUES = {**{key: key for key in RANGES}, "stereoClose": "stereoNear"}


def band(mm):
    if mm is None:
        return None
    if mm < MIN_MM:
        return "below"
    if mm > MAX_MM:
        return "above"
    return Surface(mm, 0, 0).cue


def load(name):
    with (OUT / f"{name}.csv").open() as stream:
        return [
            {
                k: (v if k == "support" or k.endswith("_mean") else int(v)) if v else None
                for k, v in row.items()
            }
            for row in csv.DictReader(stream)
        ]


class Recorder(Speaker):
    """Capture the callback output including cancellations, silence and dropouts."""

    def __init__(self, clip_names=None):
        super().__init__(text_only=True, words={**WORDS, **stereo.WORDS}, clip_names=clip_names)
        self.pcm = bytearray()
        self.starts = []

    def advance(self, elapsed):
        count = round(elapsed * RATE / NS) - len(self.pcm) // 2
        if count < 0:
            raise ValueError("Clock moved backwards")
        output = bytearray(2 * count)
        self.render(output, count, None, None)
        self.pcm.extend(output)

    def cancel(self):
        if self.current:
            self.starts[-1]["cut"] = len(self.pcm) // 2
        super().cancel()

    def say(self, key, now):
        if self.current:
            self.starts[-1]["cut"] = len(self.pcm) // 2
        self.starts.append({"sample": len(self.pcm) // 2, "cue": key})
        super().say(key, now)

    def save(self, path, rows):
        with wave.open(str(path), "wb") as stream:
            stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            stream.writeframes(self.pcm)
        with wave.open(str(path), "rb") as stream:
            replay = stream.readframes(stream.getnframes())
        if replay != self.pcm:
            raise ValueError("Audio write mismatch")
        events = []
        samples = [round(r["elapsed_ns"] * RATE / NS) for r in rows]
        for event in self.starts:
            key, start = event["cue"], event["sample"]
            data = self.clips[key]
            end = event.get("cut", start + len(data) // 2)
            length = end - start
            if replay[2 * start : 2 * end] != data[: 2 * length]:
                raise ValueError("Rendered PCM differs from the source clip")
            item = dict(
                cue=key,
                start=round(start / RATE, 4),
                stop=round(end / RATE, 4),
                complete=length * 2 == len(data),
                samples=length,
            )
            if key in RANGE_CUES:
                index = samples.index(start)
                last = int(np.searchsorted(samples, end, side="left")) - 1
                item.update(
                    index=index,
                    band=RANGE_CUES[key],
                    stable_mm=rows[index]["stable_mm"],
                    patch_mm=rows[index]["patch_mm"],
                    nearest_mm=rows[index]["nearest_mm"],
                    final_nearest_mm=rows[last]["nearest_mm"],
                    same_band_throughout=all(
                        band(r["nearest_mm"]) == RANGE_CUES[key] for r in rows[index : last + 1]
                    ),
                )
                if not item["complete"]:
                    current = rows[samples.index(end)]
                    item["cut_index"] = current["index"]
                    item["cut_raw_mm"] = current["raw_mm"]
            events.append(item)
        return events


def run(name, rows, folder=AUDIO, *, alerts_factory=V3Alerts):
    """One uninterrupted attempt per recording, with no restart after exposure failure."""
    alerts = alerts_factory()
    speaker = Recorder(getattr(alerts, "CLIP_NAMES", None))
    exposure = ExposureWindow(monitor=True)
    start = rows[0]["stamp_ns"]
    span = rows[-1]["elapsed_ns"] + int(np.median(np.diff([r["elapsed_ns"] for r in rows])))
    speaker.say(getattr(alerts, "OPENING", "stereoTest"), start / NS)
    state = "warming"
    failure = None
    now = start
    with patch.object(stereo, "boot_ns", lambda: now):
        for r in rows:
            now = r["stamp_ns"]
            t = r["elapsed_ns"]
            r["stable_mm"] = None
            if state == "stopped":
                r["gate"] = "stopped"
                continue
            if state == "warming" and t >= 8 * NS:
                failure = 8 * NS
            else:
                try:
                    usable = exposure.accept(bool(r["exposed"]), now)
                except ExposureError:
                    failure = t
            if failure is not None:
                state = "stopped"
                r["gate"] = "stop"
                speaker.advance(failure)
                stereo.announce_failure(speaker, start + failure)
                continue
            if not usable and state == "warming":
                r["gate"] = "warming"
                continue
            state = "live"
            r["gate"] = "live" if usable else "missing"
            speaker.advance(t)
            s = Surface(r["raw_mm"], r["x"], r["y"]) if usable and r["raw_mm"] else None
            r["stable_mm"] = alerts.update(speaker, r["index"], now, s, end=start + span)
    if state == "live":
        speaker.advance(span)
        speaker.say("stereoEnd", (start + span) / NS)
    elif state == "warming":
        speaker.advance(span)
    if speaker.current:
        speaker.advance(round((len(speaker.pcm) + len(speaker.current)) * NS / (2 * RATE)))
    folder.mkdir(parents=True, exist_ok=True)
    events = speaker.save(folder / f"{name}.wav", rows)
    return dict(
        name=name,
        seconds=round(span / NS, 4),
        status=state,
        stop_s=round(failure / NS, 4) if failure is not None else None,
        events=events,
        **metrics(rows),
    )


def by_distance(rows, reference):
    eligible = [r for r in rows if band(r["nearest_mm"]) == reference]
    stable = [r for r in eligible if r["stable_mm"]]
    return {
        "measured": len(eligible),
        "active": sum(r["gate"] == "live" for r in eligible),
        "stable": len(stable),
        "same": sum(band(r["stable_mm"]) == reference for r in stable),
    }


def metrics(rows):
    live = [r for r in rows if r["gate"] == "live"]
    stable = [r for r in live if r["stable_mm"]]
    eligible = [r for r in rows if band(r["nearest_mm"]) in RANGES]
    active = [r for r in eligible if r["gate"] == "live"]
    compared = [r for r in active if r["stable_mm"]]
    local = [r for r in stable if r["patch_mm"]]
    errors = [abs(r["stable_mm"] - r["patch_mm"]) for r in local]

    def compare(r):
        return RANGES.index(band(r["stable_mm"])) - RANGES.index(band(r["nearest_mm"]))

    return dict(
        by_band={key: by_distance(rows, key) for key in RANGES},
        pairs=len(rows),
        exposed=sum(r["exposed"] for r in rows),
        live=len(live),
        exposure_gaps=sum(r["gate"] == "missing" for r in rows),
        matches=sum(bool(r["raw_mm"]) for r in live),
        stable=len(stable),
        strips=sum(r["support"] == "strip" for r in stable),
        measured=len(eligible),
        active=len(active),
        compared=len(compared),
        farther=sum(compare(r) > 0 for r in compared),
        closer=sum(compare(r) < 0 for r in compared),
        same=sum(compare(r) == 0 for r in compared),
        missing_ref=sum(r["nearest_mm"] is None for r in rows),
        below=sum(band(r["nearest_mm"]) == "below" for r in rows),
        above=sum(band(r["nearest_mm"]) == "above" for r in rows),
        scored=len(local),
        abs_mm=[round(float(q), 1) for q in np.percentile(errors, [50, 95])] if errors else [],
        patch_agree=sum(band(r["stable_mm"]) == band(r["patch_mm"]) for r in local),
    )


def main():
    scenes = []
    data = {}
    for name in SCENES + VIDEOS:
        rows = data[name] = load(name)
        result = run(name, rows)
        scenes.append(result)
        print(
            name,
            result["pairs"],
            result["live"],
            result["stable"],
            result["abs_mm"],
            [(e["cue"], e["complete"]) for e in result["events"] if e["cue"] in RANGE_CUES],
        )

    def totals(names):
        return metrics([r for n in names for r in data[n]])

    warnings = [e for s in scenes for e in s["events"] if e["cue"] in RANGE_CUES]
    complete = [e for e in warnings if e["complete"]]
    speech = dict(
        starts=len(warnings),
        finished=len(complete),
        finished_matching_throughout=sum(e["same_band_throughout"] for e in complete),
        finished_matching_onset=sum(band(e["nearest_mm"]) == e["band"] for e in complete),
        finished_matching_end=sum(band(e["final_nearest_mm"]) == e["band"] for e in complete),
    )
    result = dict(
        words=WORDS,
        speech=speech,
        ir=totals(SCENES),
        laser=totals(VIDEOS),
        all=totals(SCENES + VIDEOS),
        scenes=scenes,
    )
    (OUT / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    with (OUT / "session.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["name", "index", "gate", "stable_mm"])
        for name, rows in data.items():
            writer.writerows((name, r["index"], r["gate"], r["stable_mm"]) for r in rows)


if __name__ == "__main__":
    main()
