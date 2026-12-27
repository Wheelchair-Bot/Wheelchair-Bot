"""Compare one unbroken v6 replay per recording against published v5 audio."""

from __future__ import annotations

import csv
import statistics
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from experiments.indoor_stereo.replay import band
from experiments.stereo_v4 import replay as v4
from experiments.stereo_v5 import replay as v5
from wheelchair.live.speech import RATE, load_clip
from wheelchair.live.stereo import NS, StereoAlerts, Surface

HERE = Path(__file__).resolve().parent
ROOT = Path("dist/stereo-v6")
RESULTS = HERE / "results"
ARCHIVE = HERE.parents[1] / "media/stereo-v5/audio"


class PlaybackProbe(StereoAlerts):
    """Check a hypothetical single phrase without calling or modifying a speaker."""

    def _cancel(self, speaker, now):
        self.spoken = None


def observation(row):
    if row["gate"] == "live" and row["raw_mm"]:
        return Surface(row["raw_mm"], row["x"], row["y"])
    return None


def windows(rows, events):
    """Retrospective only. Could a clip started at this pair survive until its end?

    Ignore all start holds except the session deadline. Use the short close word
    even where the longer phrase might have been selected. The result is an
    optimistic bound on complete individual starts, not a schedule to play.
    """
    samples = [round(r["elapsed_ns"] * RATE / NS) for r in rows]
    end = rows[-1]["stamp_ns"] + int(
        statistics.median(b["stamp_ns"] - a["stamp_ns"] for a, b in zip(rows, rows[1:]))
    )
    clips = {k: load_clip(k) for k in ("stereoClose", "stereoMid", "stereoFar")}
    since = None
    for i, start in enumerate(rows):
        mm = start["stable_mm"]
        if mm is None:
            since = None
            continue
        now = start["stamp_ns"]
        if since is None:
            since = now
        category = band(mm)
        cue = "stereoClose" if category == "stereoNear" else category
        player = SimpleNamespace(last=cue, clips=clips)
        if not StereoAlerts._fits(player, cue, now, end):
            continue
        finish = samples[i] + len(clips[cue]) // 2
        probe = PlaybackProbe()
        probe.spoken = now, mm, observation(start)
        probe.recent.extend(observation(r) for r in rows[i - 2 : i + 1])
        for j in range(i + 1, len(rows)):
            if samples[j] >= finish:
                time = start["elapsed_ns"] / NS
                busy = next((e["cue"] for e in events if e["start"] <= time < e["stop"]), None)
                # Reference bands enter only after the playback decision.
                yield dict(
                    index=i,
                    cue=cue,
                    playing=busy,
                    prior_s=(now - since) / NS,
                    matched=all(band(r["nearest_mm"]) == category for r in rows[i:j]),
                )
                break
            row = rows[j]
            if row["gate"] in ("stop", "stopped"):
                break
            stamp = row["stamp_ns"]
            surface = observation(row)
            probe.recent.append(surface)
            if row["stable_mm"] is not None:
                if band(row["stable_mm"]) != category:
                    break
                probe.spoken = stamp, row["stable_mm"], surface
            else:
                probe._check_playback(player, surface, stamp)
                if probe.spoken is None:
                    break


def audit(scene, rows):
    """One row per recording with no actual distance speech."""
    d = v5.explain(scene, rows)
    candidates = list(windows(rows, scene["events"]))
    free = [x for x in candidates if not x["playing"]]
    matched = [x for x in free if x["matched"]]
    return dict(
        name=scene["name"],
        outcome=d["outcome"],
        stop_s=d["stop_s"],
        measured_close=d["measured_close"],
        inactive=d["close_inactive"],
        no_match=d["close_no_match"],
        unconfirmed=d["close_unstable"],
        farther=d["close_farther"],
        correct_close=d["close_correct"],
        stable=d["stable"],
        close=d["close"],
        longest_s=d["longest_s"],
        main_hold=d["main_hold"],
        full_clip_starts=len(candidates),
        during_startup=sum(x["playing"] == "stereoTest" for x in candidates),
        during_unavailable=sum(x["playing"] == "noDepth" for x in candidates),
        unoccupied=len(free),
        matching=len(matched),
        longest_prior_s=round(max(x["prior_s"] for x in matched), 4) if matched else None,
    )


def run(folder=RESULTS, root=ROOT):
    old, previous = v5.baseline(root, folder=v5.RESULTS, archive=ARCHIVE, scheduler=StereoAlerts)
    data = {n: v4.load(n, folder) for n in v5.SCENES}
    v5.compare(previous, data)
    scenes = [v5.trace(n, rows, root / "audio") for n, rows in data.items()]
    groups, diagnoses = v5.save_comparison(folder, ("v5", old, previous), ("v6", scenes, data))
    # Build the hindsight analysis only after actual speech is rendered and scored.
    silent = [
        dict(version=version, **audit(scene, observations[scene["name"]]))
        for version, results, observations in (("v5", old, previous), ("v6", scenes, data))
        for scene in results
        if not any("index" in e for e in scene["events"])
    ]
    with (folder / "silence.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=silent[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(silent)
    return groups, diagnoses, silent


if __name__ == "__main__":
    groups, diagnoses, silent = run()
    for version, report in groups["all"].items():
        print(version, report["speech"], report["close_errors"])
        print(Counter(d["outcome"] for d in diagnoses if d["version"] == version))
        print(report["edge_outcomes"])
