"""Build the private, offline HTML replay with original still pairs and rendered audio."""

import base64
import csv
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from .eth3d import sequence
from .measure import OUT, SCENES, SOURCE
from .replay import AUDIO, load

HERE = Path(__file__).resolve().parent


def encoded(data):
    return base64.b64encode(data).decode("ascii")


def originals(name, row):
    if name in SCENES:
        with (
            ZipFile(SOURCE / f"{name}_mono.zip") as rgb,
            ZipFile(SOURCE / f"{name}_stereo.zip") as rgb2,
        ):
            path = rgb.read(name + "/rgb.txt").decode().splitlines()[row["index"]].split()[1]
            return [
                encoded(rgb.read(name + "/" + path)),
                encoded(rgb2.read(name + "/" + path.replace("rgb/", "rgb2/"))),
            ]
    folder = SOURCE / name / str(row["stamp_ns"])
    return [encoded((folder / f"im{i}.png").read_bytes()) for i in (0, 1)]


def targets(name, rows):
    with (HERE / "targets.csv").open() as source:
        marks = [mark for mark in csv.DictReader(source) if mark["scene"] == name]
    if not marks:
        return []
    results = []
    with sequence(SOURCE, name) as (_, rig, _, depth):
        for mark in marks:
            i, u, v, w = (int(mark[k]) for k in ("index", "u", "v", "window_px"))
            row = rows[i]
            half = w // 2
            samples = depth(i)[v - half : v + half + 1, u - half : u + half + 1]
            valid = samples[samples > 0]
            point = rig.to_grid @ [u, v, 1]
            x, y = point[:2] / point[2]
            offset = None
            if row["stable_mm"]:
                offset = round(float(np.hypot(row["x"] - x, row["y"] - y)), 1)
            results.append(
                {
                    **mark,
                    "index": i,
                    "valid": len(valid),
                    "native_mm": round(float(np.median(valid)) / 5, 1) if len(valid) else None,
                    "session": row["gate"],
                    "stable_mm": row["stable_mm"],
                    "patch_offset_px": offset,
                }
            )
    return results


def main():
    report = json.loads((OUT / "summary.json").read_text())
    by_name = {s["name"]: s for s in report["scenes"]}
    data = {name: load(name) for name in by_name}
    with (OUT / "session.csv").open() as source:
        for session in csv.DictReader(source):
            row = data[session["name"]][int(session["index"])]
            row["gate"] = session["gate"]
            row["stable_mm"] = int(session["stable_mm"]) if session["stable_mm"] else None
    marks = []
    for name, scene in by_name.items():
        rows = data[name]
        scene["audio"] = encoded((AUDIO / f"{name}.wav").read_bytes())
        scene["kind"] = "Active infrared" if name in SCENES else "Laser scan"
        scene["points"] = targets(name, rows)
        marks.extend(scene["points"])
        # Embed unmodified PNG pairs from the middle of each recording,
        # plus the actual frame at the start of each distance announcement.
        selection = {len(rows) // 2}
        selection.update(e["index"] for e in scene["events"] if "index" in e)
        selection.update(t["index"] for t in scene["points"])
        scene["photos"] = {i: originals(name, rows[i]) for i in sorted(selection)}
        scene["track"] = [
            [round(r["elapsed_ns"] / 1e9, 6), r["nearest_mm"], r["stable_mm"], r["gate"]]
            for r in rows
        ]
    with (OUT / "target_checks.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(marks[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(marks)
    html = (
        (HERE / "template.html")
        .read_text()
        .replace("__REPORT__", json.dumps(report, separators=(",", ":")))
    )
    (SOURCE / "report.html").write_text(html)


if __name__ == "__main__":
    main()
