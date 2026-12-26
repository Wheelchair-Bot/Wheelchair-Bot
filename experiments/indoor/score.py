"""Compare goal-conditioned path bearings with short-window odometry proxies."""

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from indoor_models import direction


def key(row):
    return int(row["segment"]), int(row["frame"])


def files(root, name):
    for s in range(3):
        with (root / f"{name}-{s}.csv").open() as f:
            rows = list(csv.DictReader(f))
        if len(rows) != {"edge": 240, "medium": 60, "reference": 60, "vint": 446}[name]:
            raise ValueError(f"Incomplete {name} segment {s}")
        yield from rows


def odometry(samples):
    """Integrate recorded speed and gyro, rejecting reverse, pivot and short runs."""
    if not np.isfinite(samples).all():
        return None
    times, heading, velocity = samples.T
    if velocity.min() < -0.05:
        return None
    radians = np.radians(heading - heading[0])
    x = np.trapezoid(velocity * np.cos(radians), times)
    y = np.trapezoid(velocity * np.sin(radians), times)
    if x < 0.1:
        return None
    return math.degrees(math.atan2(y, x))


def summarize(rows):
    labels = ["left", "straight", "right"]

    def counts(col):
        return [
            [sum(r["recorded"] == i and r[col] == j for r in rows) for j in labels] for i in labels
        ]

    return dict(
        n=len(rows),
        order=labels,
        predicted=counts("predicted"),
        control=counts("control"),
        matches=sum(r["recorded"] == r["predicted"] for r in rows),
        control_matches=sum(r["recorded"] == r["control"] for r in rows),
        always_straight=sum(r["recorded"] == "straight" for r in rows),
        goal_changed=sum(r["predicted"] != r["control"] for r in rows),
    )


def navigation(root, log, horizon=15):
    with log.open() as f:
        track = list(csv.DictReader(f))
    if [key(row) for row in track] != [divmod(i, 1200) for i in range(3600)]:
        raise ValueError("Frames must match the three video segments")
    samples = np.array(
        [
            (
                [float(row[c]) for c in ("time_s", "heading_left_deg", "forward_m_s")]
                if int(row["valid"])
                else [np.nan] * 3
            )
            for row in track
        ]
    )
    data = list(files(root, "vint"))
    controls = {key(r): r for r in data if int(r["control"])}
    rows = []
    for r in data:
        if int(r["control"]):
            continue
        s, i = key(r)
        alt = controls[s, i]
        if not int(r["exposed"]) or not int(alt["exposed"]):
            continue
        start = 1200 * s + i
        angle = odometry(samples[start : start + horizon + 1])
        if angle is None:
            continue
        rows.append(
            dict(
                segment=s,
                frame=i,
                recorded=direction(angle),
                predicted=r["prediction"],
                control=alt["prediction"],
                bearing=angle,
                model=float(r["angle"]),
            )
        )
    return rows


def depths(root, size="edge"):
    edge = {key(r): r for r in files(root, size) if int(r["exposed"])}
    ref = {key(r): r for r in files(root, "reference") if int(r["exposed"])}
    rows = []
    for s, i in sorted(edge.keys() & ref.keys()):
        a, b = edge[s, i], ref[s, i]
        rows.append(
            dict(
                segment=s,
                frame=i,
                edge=float(a["meters"]),
                reference=float(b["meters"]),
                edge_band=a["band"],
                reference_band=b["band"],
            )
        )
    err = np.array([abs(r["edge"] - r["reference"]) for r in rows])
    summary = dict(
        input_size=size,
        input_usable=len(edge),
        reference_usable=len(ref),
        paired=len(rows),
        median_abs_gap=float(np.median(err)),
        p95_abs_gap=float(np.percentile(err, 95)),
        bands_changed=sum(r["edge_band"] != r["reference_band"] for r in rows),
    )
    for threshold in (1, 2):
        summary[str(threshold)] = {
            "both": sum(r["edge"] < threshold and r["reference"] < threshold for r in rows),
            "smaller_only": sum(r["edge"] < threshold <= r["reference"] for r in rows),
            "reference_only": sum(r["reference"] < threshold <= r["edge"] for r in rows),
        }
    return rows, summary


def write(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    p.add_argument("frames", type=Path)
    args = p.parse_args()
    nav = navigation(args.results, args.frames)
    print("ViNT", summarize(nav), flush=True)
    write(args.results / "bearings.csv", nav)
    paired, summary = depths(args.results)
    write(args.results / "depths.csv", paired)
    medium, medium_stats = depths(args.results, "medium")
    write(args.results / "medium_vs_reference.csv", medium)
    results = {
        "vint": summarize(nav),
        "sensitivity_1.5s": summarize(navigation(args.results, args.frames, 30)),
        "depth": summary,
        "medium": medium_stats,
    }
    print(results)
    (args.results / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
