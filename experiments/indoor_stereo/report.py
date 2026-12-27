"""Build self-contained or hosted results with original still pairs and rendered audio."""

import argparse
import base64
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from .compare import group
from .eth3d import sequence
from .measure import OUT, SCENES, SOURCE
from .replay import AUDIO, band, load

HERE = Path(__file__).resolve().parent


def asset(folder, name, data):
    if folder is None:
        mime = "image/png" if name.endswith(".png") else "audio/wav"
        return f"data:{mime};base64," + base64.b64encode(data).decode("ascii")
    (folder / name).write_bytes(data)
    return name


def originals(name, row):
    if name in SCENES:
        with (
            ZipFile(SOURCE / f"{name}_mono.zip") as rgb,
            ZipFile(SOURCE / f"{name}_stereo.zip") as rgb2,
        ):
            path = rgb.read(name + "/rgb.txt").decode().splitlines()[row["index"]].split()[1]
            return [
                rgb.read(name + "/" + path),
                rgb2.read(name + "/" + path.replace("rgb/", "rgb2/")),
            ]
    folder = SOURCE / name / str(row["stamp_ns"])
    return [(folder / f"im{i}.png").read_bytes() for i in (0, 1)]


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


def examples(scenes, data):
    """Pick real frame pairs to illustrate both coverage and failures."""
    choices = {}
    for name, scene in scenes.items():
        starts = {e["index"] for e in scene["events"] if "index" in e}
        for i, row in enumerate(data[name]):
            kinds = set(group(row))
            correct = band(row["stable_mm"]) == band(row["nearest_mm"])
            if "dim" in kinds and correct and i in starts:
                choices.setdefault("Dim view · warning", (name, i))
            if "dim_edge_under_50cm" in kinds and correct:
                choices.setdefault("Dim close edge · matching band", (name, i))
            if "dim_edge_under_50cm" in kinds and not row["stable_mm"]:
                choices.setdefault("Dim close edge · no estimate", (name, i))
            if "edge_under_50cm" in kinds:
                if i in starts and correct and (row["x"] < 80 or row["x"] >= 320):
                    choices.setdefault("Close edge · warning", (name, i))
                if row["stable_mm"] and not correct:
                    choices.setdefault("Close edge · too far", (name, i))
            if i in starts and not correct:
                choices.setdefault("Warning across a threshold", (name, i))
    return choices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true", help="Write separate media files for Pages")
    folder = SOURCE / "pages" if parser.parse_args().pages else None
    preview = ""
    if folder:
        folder.mkdir(parents=True, exist_ok=True)
        for ext in ("mp3", "wav"):
            if not (folder / f"Indoor-stereo-preview.{ext}").is_file():
                parser.error("First run python -m experiments.indoor_stereo.preview")
        preview = (HERE / "preview.html").read_text()
    report = json.loads((OUT / "summary.json").read_text())
    report["comparison"] = json.loads((OUT / "comparison.json").read_text())
    by_name = {s["name"]: s for s in report["scenes"]}
    data = {name: load(name) for name in by_name}
    with (OUT / "session.csv").open() as source:
        for session in csv.DictReader(source):
            row = data[session["name"]][int(session["index"])]
            row["gate"] = session["gate"]
            row["stable_mm"] = int(session["stable_mm"]) if session["stable_mm"] else None
    report["examples"] = examples(by_name, data)
    marks = []
    for name, scene in by_name.items():
        rows = data[name]
        scene["audio"] = asset(folder, f"{name}.wav", (AUDIO / f"{name}.wav").read_bytes())
        scene["kind"] = "Active infrared" if name in SCENES else "Laser scan"
        scene["points"] = targets(name, rows)
        marks.extend(scene["points"])
        # Embed unmodified PNG pairs from the middle of each recording,
        # plus the actual frame at the start of each distance announcement.
        selection = {len(rows) // 2}
        selection.update(e["index"] for e in scene["events"] if "index" in e)
        selection.update(t["index"] for t in scene["points"])
        selection.update(i for n, i in report["examples"].values() if n == name)
        scene["photos"] = {
            i: [
                asset(folder, f"{name}-{i}-{cam}.png", png)
                for cam, png in enumerate(originals(name, rows[i]))
            ]
            for i in sorted(selection)
        }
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
        .replace("<!--PREVIEW-->", preview)
        .replace("__REPORT__", json.dumps(report, separators=(",", ":")))
    )
    if folder is None:
        (SOURCE / "report.html").write_text(html)
        return
    (folder / "index.html").write_text(html)
    files = {"index.html", "Indoor-stereo-preview.mp3", "Indoor-stereo-preview.wav"}
    for scene in report["scenes"]:
        files.add(scene["audio"])
        files.update(filename for pair in scene["photos"].values() for filename in pair)
    checksums = [
        f"{hashlib.sha256((folder / name).read_bytes()).hexdigest()}  {name}\n"
        for name in sorted(files)
    ]
    (folder / "checksums.sha256").write_text("".join(checksums))


if __name__ == "__main__":
    main()
