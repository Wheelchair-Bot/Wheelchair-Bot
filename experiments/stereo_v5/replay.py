"""Replay both versions and account for every decision, including silence."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from experiments.edge_bench import replay as edge
from experiments.indoor_stereo.replay import band
from experiments.stereo_v4 import replay as v4
from experiments.stereo_v4.measure import ADDITIONAL, FIRST, SCENES
from wheelchair.live.stereo import NS, StereoAlerts

HERE = Path(__file__).resolve().parent
ROOT = Path("dist/stereo-v5")
RESULTS = HERE / "results"
ARCHIVE = HERE.parents[1] / "media/stereo-v4/audio"
REASONS = {
    "warming": "Waiting for usable camera exposures",
    "missing": "Exposure rejected",
    "stop": "Exposure timeout",
    "stopped": "Session already stopped",
    "no_match": "No valid stereo match",
    "consensus": "Fewer than three consistent distances",
    "settling": "Waiting for one second of consistent readings",
    "reacquiring": "Waiting for two seconds after a gap or patch change",
    "patch_jump": "Patch moved near a distance threshold",
    "swing": "Distance varied too much",
    "boundary": "Too close to a distance threshold after a gap",
    "trend": "Distance trending toward a different band",
    "tentative": "Close match still tentative",
    "rearm": "Waiting to confirm a repeat",
    "opening": "Startup audio still playing or settling",
    "loss_notice": "Distance unavailable audio still playing or settling",
    "cooldown": "Minimum time between messages",
    "end": "Too little time to finish the phrase",
    "spoken": "Distance warning started",
}


def trace(name, rows, audio, scheduler=StereoAlerts):
    """Log the first reason for deferral without reimplementing scheduling rules."""

    class TracedAlerts(scheduler):
        def _announce(self, *args):
            reason = super()._announce(*args)
            rows[self.sequence]["decision"] = reason
            return reason

    result = v4.scene(name, rows, audio, alerts_factory=TracedAlerts)
    for r in rows:
        if r["stable_mm"] is None:
            r["decision"] = r["gate"]
            if r["gate"] == "live":
                r["decision"] = "consensus" if r["raw_mm"] else "no_match"
        if r["decision"] not in REASONS:
            raise ValueError(f"Unknown decision at {name} pair {r['index']}")
    return result


def explain(scene, rows):
    stable = [r for r in rows if r["stable_mm"] is not None]
    near = [r for r in stable if edge.close(r["stable_mm"])]
    decisions = Counter(r["decision"] for r in rows)
    holds = Counter(r["decision"] for r in stable if r["decision"] != "spoken")
    close_holds = Counter(r["decision"] for r in near if r["decision"] != "spoken")
    relevant = close_holds or holds
    if decisions["spoken"]:
        outcome = "warned"
    elif not scene["exposed"]:
        outcome = "dark"
    elif near:
        outcome = "close_held"
    elif stable:
        outcome = "other_held"
    else:
        outcome = "no_consensus"
    longest = 0
    start = None
    for row in rows:
        if not row["stable_mm"]:
            start = None
        elif start is None:
            start = row["elapsed_ns"]
        else:
            longest = max(longest, row["elapsed_ns"] - start)
    measured = [r for r in rows if edge.close(r["nearest_mm"])]
    return dict(
        name=scene["name"],
        outcome=outcome,
        warnings=decisions["spoken"],
        seconds=scene["seconds"],
        stop_s=scene["stop_s"],
        pairs=len(rows),
        exposed=scene["exposed"],
        live=sum(r["gate"] == "live" for r in rows),
        raw=sum(r["gate"] == "live" and bool(r["raw_mm"]) for r in rows),
        stable=len(stable),
        longest_s=round(longest / NS, 4),
        close=len(near),
        middle=sum(band(r["stable_mm"]) == "stereoMid" for r in stable),
        far=sum(band(r["stable_mm"]) == "stereoFar" for r in stable),
        first_close_s=round(near[0]["elapsed_ns"] / NS, 4) if near else None,
        last_close_s=round(near[-1]["elapsed_ns"] / NS, 4) if near else None,
        measured_close=len(measured),
        close_inactive=sum(r["gate"] != "live" for r in measured),
        close_no_match=sum(r["gate"] == "live" and not r["raw_mm"] for r in measured),
        close_unstable=sum(
            r["gate"] == "live" and bool(r["raw_mm"]) and not r["stable_mm"] for r in measured
        ),
        close_farther=sum((r["stable_mm"] or 0) >= 500 for r in measured),
        close_correct=sum(edge.close(r["stable_mm"]) for r in measured),
        main_hold=relevant.most_common(1)[0][0] if relevant else None,
        **{k: decisions[k] for k in REASONS if k != "spoken"},
        **{
            "near_" + k: close_holds[k]
            for k in REASONS
            if k not in ("spoken", "warming", "stop", "stopped", "missing", "no_match", "consensus")
        },
    )


def baseline(root=ROOT, *, folder=v4.RESULTS, archive=ARCHIVE, scheduler=v4.V4Alerts):
    """Reject drift in the earlier summary or any sample of its published audio."""
    expected = json.loads((folder / "summary.json").read_text())
    data = {name: v4.load(name, folder) for name in SCENES}
    audio = root / "baseline"
    scenes = [trace(name, rows, audio, scheduler) for name, rows in data.items()]
    if v4.summarize(scenes, data) != expected:
        raise ValueError(f"Replay differs from the published summary in {folder}")
    for name in SCENES:
        wav = f"{name}.wav"
        if (audio / wav).read_bytes() != (archive / wav).read_bytes():
            raise ValueError(f"Replay differs from published audio for {name}")
    return scenes, data


def compare(previous, current):
    for name, old in previous.items():
        fields = v4.SHARED + v4.EDGE_FIELDS
        if name not in v4.VIDEOS:
            fields += ("shift_px_mm",)
        for a, b in zip(old, current[name], strict=True):
            if any(a[k] != b[k] for k in fields):
                raise ValueError(f"Inputs or references changed for {name} pair {a['index']}")


def edge_outcomes(observations):
    """Partition dim, close pairs, retaining inactive frames in the denominator."""
    totals = {side: Counter() for side in ("left", "right", "either")}
    for rows in observations.values():
        for r in rows:
            if not r["dim"]:
                continue
            sides = [side for side in ("left", "right") if edge.eligible(r, side)]
            if not sides:
                continue
            for key in (*sides, "either"):
                selected = sides if key == "either" else [key]
                if r["gate"] != "live":
                    reason = "blackout" if max(r["rgb_mean"], r["rgb2_mean"]) <= 2 else "inactive"
                elif not r["raw_mm"]:
                    reason = "no_match"
                elif not r["stable_mm"]:
                    reason = "consensus"
                elif not edge.close(r["stable_mm"]):
                    reason = "farther"
                elif not any(edge.located(r, side) for side in selected):
                    reason = "elsewhere"
                elif not any(edge.supported(r, side) for side in selected):
                    reason = "located_only"
                else:
                    reason = "supported"
                totals[key][reason] += 1
    return totals


def run(folder=RESULTS, root=ROOT):
    old, previous = baseline(root)
    data = {name: v4.load(name, folder) for name in SCENES}
    compare(previous, data)
    scenes = [trace(name, rows, root / "audio") for name, rows in data.items()]
    return save_comparison(folder, ("v4", old, previous), ("v5", scenes, data))


def save_comparison(folder, before, after):
    prior, _, previous = before
    current, scenes, data = after
    groups = {}
    diagnoses = []
    for version, results, observations in (before, after):
        for label, names in (
            ("first14", FIRST),
            ("additional22", ADDITIONAL),
            ("all", tuple(SCENES)),
        ):
            selected = [s for s in results if s["name"] in names]
            subset = {n: observations[n] for n in names}
            report = v4.summarize(selected, subset)
            report["edge_outcomes"] = edge_outcomes(subset)
            del report["scenes"], report["words"]
            groups.setdefault(label, {})[version] = report
        for scene in results:
            diagnoses.append(dict(version=version, **explain(scene, observations[scene["name"]])))
    with (folder / "diagnosis.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=diagnoses[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(diagnoses)
    with (folder / "decisions.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("name", "index", prior, current))
        for name in SCENES:
            writer.writerows(
                (name, a["index"], a["decision"], b["decision"])
                for a, b in zip(previous[name], data[name])
            )
    v4.save(scenes, data, folder, groups=groups)
    return groups, diagnoses


if __name__ == "__main__":
    groups, diagnoses = run()
    for version, report in groups["all"].items():
        print(version, report["speech"])
        print(Counter(row["outcome"] for row in diagnoses if row["version"] == version))
