"""Compare the same measured frames before and after the reliability changes."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from .measure import OUT
from .replay import RANGES, band

BASE_COMMIT = "7f9fa317b43b20356053fdb64e4c7e5805ced4a6"


def frames(folder):
    sessions = {}
    with (folder / "session.csv").open() as stream:
        for entry in csv.DictReader(stream):
            key = (entry["name"], int(entry["index"]))
            if key in sessions:
                raise ValueError(f"Duplicate session entry {key}")
            sessions[key] = entry
    records = {}
    for name in sorted({n for n, _ in sessions}):
        with (folder / f"{name}.csv").open() as stream:
            for row in csv.DictReader(stream):
                key = name, int(row["index"])
                records[key] = {**row, **sessions.pop(key)}
    if sessions:
        raise ValueError("Missing observations")
    return records


def group(row):
    z = int(row["nearest_mm"] or 0)
    if not 250 <= z <= 2000:
        return
    yield "all"
    if z < 500:
        yield "near"
    # The same full-frame native luma definition and axial range limits on both runs.
    dim = max(float(row["rgb_mean"]), float(row["rgb2_mean"])) < 38
    if dim:
        yield "dim"
    x = int(row["nearest_x"])
    if x < 80 or x >= 320:
        yield "edge"
        if dim:
            yield "dim_edge"
        if z < 1000:
            yield "edge_under_1m"
            yield "left_under_1m" if x < 80 else "right_under_1m"
            if z < 500:
                yield "edge_under_50cm"
                if dim:
                    yield "dim_edge_under_50cm"
                yield "left_under_50cm" if x < 80 else "right_under_50cm"


def count(rows):
    comparable = [r for r in rows if r["stable_mm"]]
    diffs = [
        RANGES.index(band(int(r["stable_mm"]))) - RANGES.index(band(int(r["nearest_mm"])))
        for r in comparable
    ]
    return dict(
        measured=len(rows),
        exposure_pass=sum(int(r["exposed"]) for r in rows),
        active=sum(r["gate"] == "live" for r in rows),
        stable=len(comparable),
        same=diffs.count(0),
        same_band_and_edge=sum(
            d == 0
            and (
                max(int(r["nearest_x"]), int(r["x"])) < 80
                or min(int(r["nearest_x"]), int(r["x"])) >= 320
            )
            for d, r in zip(diffs, comparable)
        ),
        farther=sum(d > 0 for d in diffs),
        closer=sum(d < 0 for d in diffs),
    )


def compare(before, after):
    first, second = frames(before), frames(after)
    if first.keys() != second.keys():
        raise ValueError("Input pair counts or recording IDs changed")
    groups = {}
    fields = (
        "stamp_ns",
        "elapsed_ns",
        "nearest_mm",
        "nearest_x",
        "nearest_y",
        "shared_px",
        "rgb_mean",
        "rgb2_mean",
    )
    for key, row in first.items():
        if any(row[k] != second[key][k] for k in fields):
            raise ValueError(f"Timing, luma or measured surface changed at {key}")
        for name in group(row):
            groups.setdefault(name, []).append(key)
    report = {"baseline_commit": BASE_COMMIT, "pairs": len(first), "groups": {}}
    # Include empty strata so that an untested side is visible in the report.
    for side in ("left", "right"):
        for distance in ("1m", "50cm"):
            groups.setdefault(f"{side}_under_{distance}", [])
    for name, keys in groups.items():
        report["groups"][name] = {
            label: count([observations[k] for k in keys])
            for label, observations in (("before", first), ("after", second))
        }
    for label, folder in (("before", before), ("after", after)):
        summary = json.loads((folder / "summary.json").read_text())
        cues = [e for s in summary["scenes"] for e in s["events"] if "index" in e]
        starts = {
            (scene["name"], e["index"])
            for scene in summary["scenes"]
            for e in scene["events"]
            if "index" in e
        }
        report[label] = dict(
            starts_by_group={k: len(starts.intersection(v)) for k, v in groups.items()},
            speech=summary["speech"],
            numerical_finished=sum(e["complete"] and e["cue"] in RANGES for e in cues),
            compact_finished=sum(e["complete"] and e["cue"] == "stereoClose" for e in cues),
            local={
                name: {k: summary[name][k] for k in ("scored", "abs_mm")}
                for name in ("ir", "laser")
            },
        )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("--after", type=Path, default=OUT)
    args = parser.parse_args()
    report = compare(args.before, args.after)
    (args.after / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    for key, stats in report["groups"].items():
        print(key, stats["before"], stats["after"])
