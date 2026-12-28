"""Render all 36 v4 sessions on the recorded clock and compare to archived v3 outputs."""

from __future__ import annotations

import csv
import json
from collections import Counter

from experiments.edge_bench import replay as edge
from experiments.indoor_stereo import replay as indoor
from experiments.indoor_stereo.videos import VIDEOS
from wheelchair.live import stereo

from .measure import ADDITIONAL, FIRST, RESULTS, ROOT, SCENES

AUDIO = ROOT / "audio"
EDGE_FIELDS = tuple(
    f"{side}_{field}" for side in ("left", "right", "fixed_right") for field in ("mm", "x", "y")
)
SHARED = (
    "index",
    "stamp_ns",
    "elapsed_ns",
    "rgb_mean",
    "rgb2_mean",
    "nearest_mm",
    "nearest_x",
    "nearest_y",
    "shared_px",
)


def load(name, folder=RESULTS):
    with (folder / f"{name}.csv").open() as stream:
        rows = [
            {k: float(v) if k == "shift_px_mm" else edge._parse(k, v) for k, v in row.items()}
            for row in csv.DictReader(stream)
        ]
    for index, row in enumerate(rows):
        if row["index"] != index or row["elapsed_ns"] != row["stamp_ns"] - rows[0]["stamp_ns"]:
            raise ValueError(f"Invalid timing in {name} at {index}")
        row["dim"] = max(row["rgb_mean"], row["rgb2_mean"]) < 38
        if name in VIDEOS:
            # Laser recordings have different camera geometry. They contribute to
            # the ordinary metrics but have no two-edge reference measurements.
            row.update(dict.fromkeys((*EDGE_FIELDS, "match_x2")))
    return rows


def annotate(result, rows):
    name = result["name"]
    result["title"] = SCENES[name]
    result["reference"] = "laser" if name in VIDEOS else "infrared"
    result["edges"] = edge.edge_stats(rows, result["events"])
    return result


class V6Alerts(stereo.StereoAlerts):
    """Preserve v5 and v6 startup, close confirmation and numerical holds."""

    OPENING = "stereoTest"
    CLIP_NAMES = {}

    def _near_boundary(self, depths, mm):
        return min(depths) >= 500 - self.BOUNDARY_MM

    def _early_range(self, speaker, cue, now, mm):
        return False


class V4Alerts(V6Alerts):
    """Preserve the published v4 schedule when replaying archived observations."""

    def _sustained_far(self, mm, now):
        return False

    def _steady_approach(self, speaker, mm, now):
        return False

    def _receding_repeat(self, mm, now):
        return False


def scene(name, rows, folder=AUDIO, *, alerts_factory=V4Alerts):
    """Use the original sample clock and one session without restarts."""
    result = indoor.run(name, rows, folder, alerts_factory=alerts_factory)
    for event in result["events"]:
        if "index" in event and not event["complete"]:
            edge.interrupted(event, rows)
    if alerts_factory.CLIP_NAMES:
        result["clip_names"] = alerts_factory.CLIP_NAMES
    return annotate(result, rows)


def restore_sessions(data, folder):
    """Join a saved set of decisions to raw observations without rescheduling speech."""
    lengths = Counter()
    with (folder / "session.csv").open() as stream:
        for row in csv.DictReader(stream):
            name = row["name"]
            index = int(row["index"])
            if index != lengths[name]:
                raise ValueError(f"Unexpected {name} session entry at {index}")
            data[name][index].update(gate=row["gate"], stable_mm=int(row["stable_mm"] or 0) or None)
            lengths[name] += 1
    if lengths != {name: len(rows) for name, rows in data.items()}:
        raise ValueError(f"Missing session entries in {folder}")


def archive(current):
    """Rescore saved predictions with identical reference tiles, never v4 observations."""
    data = {}
    scenes = []
    for names, folder in ((FIRST, indoor.OUT), (ADDITIONAL, edge.RESULTS)):
        part = {name: load(name, folder) for name in names}
        restore_sessions(part, folder)
        saved = json.loads((folder / "summary.json").read_text())
        for result in saved["scenes"]:
            name = result["name"]
            if len(part[name]) != len(current[name]):
                raise ValueError(f"Pair count changed for {name}")
            fields = SHARED + EDGE_FIELDS if name in ADDITIONAL else SHARED
            for old, new in zip(part[name], current[name]):
                if any(old[k] != new[k] for k in fields):
                    raise ValueError(f"Reference or input changed in {name} at {old['index']}")
                if name in FIRST and name not in VIDEOS:
                    # The first study recorded the chosen patch in camera 1 only.
                    # Use the measured rig geometry to project that v3 patch to
                    # camera 2. Only the independent references are shared.
                    old.update((key, new[key]) for key in EDGE_FIELDS)
                    old["match_x2"] = (
                        round(old["x"] + new["shift_px_mm"] / old["raw_mm"], 3)
                        if old["raw_mm"]
                        else None
                    )
            scenes.append(annotate(result, part[name]))
        data.update(part)
    return scenes, data


def continuity(data):
    """Count adjacent pairs that have a close reference in both frames.

    This is temporal coverage of the close band. The nearest physical object
    can change, even when the two nearest reference ranges agree.
    """
    counts = Counter()
    for rows in data.values():
        for a, b in zip(rows, rows[1:]):
            if edge.close(a["nearest_mm"]) and edge.close(b["nearest_mm"]):
                first = edge.close(a["stable_mm"])
                second = edge.close(b["stable_mm"])
                counts["adjacent_close"] += 1
                counts["active_both"] += a["gate"] == b["gate"] == "live"
                counts["close_first"] += first
                counts["close_both"] += first and second
                counts["close_then_missing"] += first and b["stable_mm"] is None
                counts["close_then_farther"] += first and not second and bool(b["stable_mm"])
    return dict(counts)


def summarize(scenes, data):
    report = edge.aggregate(scenes, data)
    if any(s["events"][0]["cue"] == stereo.OPENING for s in scenes):
        report["words"] = {**report["words"], **stereo.WORDS}
    report["recordings"] = len(scenes)
    report["stopped"] = sum(s["stop_s"] is not None for s in scenes)
    report["seconds"] = round(sum(s["seconds"] for s in scenes), 4)
    report["continuity"] = continuity(data)
    report["support"] = dict(
        Counter(r["support"] for rows in data.values() for r in rows if r["stable_mm"] is not None)
    )
    for kind in ("infrared", "laser"):
        report[kind] = indoor.metrics(
            [r for s in scenes if s["reference"] == kind for r in data[s["name"]]]
        )
    # Report disagreements in both directions, including close claims against
    # measured surfaces beyond the regular 2 m comparison window.
    stable = [r for rows in data.values() for r in rows if r["stable_mm"] is not None]
    report["close_errors"] = {
        "too_far": sum(edge.close(r["nearest_mm"]) and r["stable_mm"] >= 500 for r in stable),
        "too_close": sum(
            edge.close(r["stable_mm"]) and (r["nearest_mm"] or 0) >= 500 for r in stable
        ),
    }
    return report


def comparison(current, data):
    previous, baseline = archive(data)
    groups = {}
    for label, names in (("first14", FIRST), ("additional22", ADDITIONAL), ("all", tuple(SCENES))):
        groups[label] = {}
        for version, results, rows in (("v3", previous, baseline), ("v4", current, data)):
            scenes = [s for s in results if s["name"] in names]
            report = summarize(scenes, {name: rows[name] for name in names})
            del report["scenes"], report["words"]
            groups[label][version] = report
    return groups


def save(scenes, data, folder=RESULTS, *, groups=None):
    summary = summarize(scenes, data)
    if groups is None:
        groups = comparison(scenes, data)
    (folder / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    (folder / "comparison.json").write_text(json.dumps(groups, indent=2, allow_nan=False) + "\n")
    with (folder / "session.csv").open("w", newline="") as stream:
        out = csv.writer(stream, lineterminator="\n")
        out.writerow(("name", "index", "gate", "stable_mm"))
        for name, rows in data.items():
            out.writerows((name, r["index"], r["gate"], r["stable_mm"]) for r in rows)
    with (folder / "warnings.csv").open("w", newline="") as stream:
        out = csv.DictWriter(
            stream,
            fieldnames=(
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
                "y",
                "match_x2",
                "support",
                "reason",
                "cut_index",
                "cut_gate",
                "cut_usable_mm",
                "cut_nearest_mm",
                "omitted_ms",
            ),
            extrasaction="ignore",
            lineterminator="\n",
        )
        out.writeheader()
        for result in scenes:
            name = result["name"]
            for event in result["events"]:
                if "index" in event:
                    out.writerow({**data[name][event["index"]], **event, "name": name})
    return groups


def main():
    data = {name: load(name) for name in SCENES}
    scenes = [scene(name, rows) for name, rows in data.items()]
    groups = save(scenes, data)
    for label, versions in groups.items():
        for version, report in versions.items():
            print(label, version, report["all"]["pairs"], report["speech"])
            for key in ("dim_left", "dim_right"):
                print(key, report["edges"][key])


if __name__ == "__main__":
    main()
