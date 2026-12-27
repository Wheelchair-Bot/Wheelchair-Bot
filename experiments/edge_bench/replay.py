"""Replay new ETH3D captures through the unmodified v3 speech scheduler and compare edges."""

from __future__ import annotations

import csv
import json
from collections import Counter

from experiments.indoor_stereo.replay import RANGE_CUES, WORDS, band, metrics, run
from wheelchair.live.speech import RATE, load_clip

from .measure import RESULTS, ROOT, SCENES

AUDIO = ROOT / "audio"
GROUPS = ("left", "right", "dim_left", "dim_right")


def _parse(key, value):
    if not value:
        return None
    if key == "support":
        return value
    if key.endswith("_mean") or key == "match_x2":
        return float(value)
    return int(value)


def load(name):
    with (RESULTS / f"{name}.csv").open() as stream:
        rows = [{k: _parse(k, v) for k, v in row.items()} for row in csv.DictReader(stream)]
    for index, row in enumerate(rows):
        assert row["index"] == index and row["elapsed_ns"] == row["stamp_ns"] - rows[0]["stamp_ns"]
        row["dim"] = max(row["rgb_mean"], row["rgb2_mean"]) < 38
    return rows


def close(z):
    return z is not None and 250 <= z < 500


def eligible(row, side):
    return close(row[side + "_mm"])


def located(row, side):
    """Require a stable close band and a selected patch in that camera's edge."""
    if not close(row["stable_mm"]):
        return False
    return row["x"] < 80 if side == "left" else 320 <= row["match_x2"] < 400


def supported(row, side):
    """Also check a 3x3 local reference at the selected patch and proximity to the tile."""
    if not located(row, side) or not close(row["patch_mm"]):
        return False
    u = row["x"] if side == "left" else row["match_x2"]
    return (
        abs(u - row[side + "_x"]) <= 8
        and abs(row["y"] - row[side + "_y"]) <= 8
        and abs(row["stable_mm"] - row["patch_mm"]) <= 0.1 * row["patch_mm"]
    )


def edge_stats(rows, events):
    """Score each side independently. Both can be present at once."""
    starts = {e["index"] for e in events if e.get("band") == "stereoNear"}
    result = {}
    for group in GROUPS:
        side = group.removeprefix("dim_")
        subset = [r for r in rows if eligible(r, side) and (group == side or r["dim"])]
        result[group] = dict(
            pairs=len(subset),
            exposed=sum(r["exposed"] for r in subset),
            active=sum(r["gate"] == "live" for r in subset),
            stopped=sum(r["gate"] in ("stop", "stopped") for r in subset),
            stable=sum(r["stable_mm"] is not None for r in subset),
            near=sum(close(r["stable_mm"]) for r in subset),
            located=sum(located(r, side) for r in subset),
            supported=sum(supported(r, side) for r in subset),
            warning_starts=sum(r["index"] in starts for r in subset),
            located_starts=sum(r["index"] in starts and located(r, side) for r in subset),
        )
    return result


def interrupted(event, rows):
    """Describe the evidence at cancellation. Never use a rejected raw observation."""
    row = rows[event["cut_index"]]
    current = row["raw_mm"] if row["gate"] == "live" else None
    if row["gate"] == "stop":
        reason = "Exposure failure ended the session."
    elif row["gate"] == "missing":
        reason = "No usable reading during a poor exposure."
    elif current is None:
        reason = "No valid depth match at the cutoff."
    elif band(current) != event["band"]:
        reason = "A new reading crossed into another distance band."
    else:
        reason = "Readings no longer met the agreement rule."
    event.update(
        reason=reason,
        cut_gate=row["gate"],
        cut_usable_mm=current,
        cut_nearest_mm=row["nearest_mm"],
        full_samples=len(load_clip(event["cue"])) // 2,
        omitted_ms=round(1000 * (len(load_clip(event["cue"])) // 2 - event["samples"]) / RATE, 1),
    )


def scene(name, rows, folder=AUDIO):
    # Only raw observations, exposure decisions and recorded time can affect speech.
    result = run(name, rows, folder)
    for event in result["events"]:
        if "index" not in event:
            continue
        if event["complete"]:
            continue
        interrupted(event, rows)
    result.update(title=SCENES[name], edges=edge_stats(rows, result["events"]))
    return result


def dim_overlap(scenes, rows, rule):
    """Count each dim pair once and distinguish new warnings from ongoing audio."""
    counts = Counter()
    for recording in scenes:
        frames = rows[recording["name"]]
        selected = set()
        for r in frames:
            sides = [k for k in ("left", "right") if eligible(r, k)]
            if not r["dim"] or not rule(len(sides)):
                continue
            selected.add(r["index"])
            counts["pairs"] += 1
            counts["active"] += r["gate"] == "live"
            counts["stopped"] += r["gate"] in ("stop", "stopped")
            counts["near"] += close(r["stable_mm"])
            counts["located"] += any(located(r, k) for k in sides)
        counts["recordings"] += bool(selected)
        for e in recording["events"]:
            if "index" not in e:
                continue
            counts["starts"] += e["index"] in selected
            start = round(frames[e["index"]]["elapsed_ns"] * RATE / 1e9)
            overlaps = any(
                start <= round(frames[i]["elapsed_ns"] * RATE / 1e9) < start + e["samples"]
                for i in selected
            )
            counts["playing"] += overlaps
            counts["finished"] += overlaps and e["complete"]
    return dict(counts)


def aggregate(scenes, rows):
    events = [e for s in scenes for e in s["events"] if e["cue"] in RANGE_CUES]
    completed = [e for e in events if e["complete"]]
    all_frames = [r for subset in rows.values() for r in subset]
    edge_totals = {
        k: {field: sum(s["edges"][k][field] for s in scenes) for field in scenes[0]["edges"][k]}
        for k in GROUPS
    }
    usable_light = [s for s in scenes if s["exposed"] > 0]
    return dict(
        words=WORDS,
        scenes=scenes,
        all=metrics(all_frames),
        dim=metrics([r for r in all_frames if r["dim"]]),
        edges=edge_totals,
        dim_either=dim_overlap(scenes, rows, lambda n: n >= 1),
        dim_both=dim_overlap(scenes, rows, lambda n: n == 2),
        no_exposure=[s["name"] for s in scenes if not s["exposed"]],
        edges_excluding_blackouts={
            k: {
                field: sum(s["edges"][k][field] for s in usable_light)
                for field in scenes[0]["edges"][k]
            }
            for k in GROUPS
        },
        fixed_right_close=sum(close(r["fixed_right_mm"]) for r in all_frames),
        both_close=sum(eligible(r, "left") and eligible(r, "right") for r in all_frames),
        speech=dict(
            starts=len(events),
            finished=len(completed),
            interruptions=dict(Counter(e["reason"] for e in events if not e["complete"])),
            matching_onset=sum(e["band"] == band(e["nearest_mm"]) for e in events),
            close_finished=sum(e["band"] == "stereoNear" for e in completed),
            dim_finished=sum(
                rows[s["name"]][e["index"]]["dim"]
                for s in scenes
                for e in s["events"]
                if "index" in e and e["complete"]
            ),
            matched=sum(e["same_band_throughout"] for e in completed),
            ended_matching=sum(band(e["final_nearest_mm"]) == e["band"] for e in completed),
            sessions=sum(any("index" in e for e in s["events"]) for s in scenes),
            close_starts=sum(e["band"] == "stereoNear" for e in events),
            dim_starts=sum(
                rows[s["name"]][e["index"]]["dim"]
                for s in scenes
                for e in s["events"]
                if "index" in e
            ),
        ),
    )


def main():
    data = {n: load(n) for n in SCENES}
    scenes = [scene(n, rows) for n, rows in data.items()]
    report = aggregate(scenes, data)
    with (RESULTS / "session.csv").open("w") as stream:
        out = csv.writer(stream, lineterminator="\n")
        out.writerow(("name", "index", "gate", "stable_mm"))
        for n, rows in data.items():
            out.writerows((n, r["index"], r["gate"], r["stable_mm"]) for r in rows)
    with (RESULTS / "warnings.csv").open("w") as stream:
        fields = (
            "name",
            "cue",
            "index",
            "start",
            "stop",
            "complete",
            "samples",
            "stable_mm",
            "nearest_mm",
            "patch_mm",
            "same_band_throughout",
            "dim",
            "left_mm",
            "right_mm",
            "x",
            "match_x2",
            "reason",
            "cut_index",
            "cut_gate",
            "cut_usable_mm",
            "cut_nearest_mm",
            "omitted_ms",
        )
        writer = csv.DictWriter(
            stream, fieldnames=fields, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        for s in scenes:
            for e in s["events"]:
                if "index" in e:
                    writer.writerow({**data[s["name"]][e["index"]], **e, "name": s["name"]})
    (RESULTS / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    for key in ("all", "dim", "speech", "edges"):
        print(key, report[key])


if __name__ == "__main__":
    main()
