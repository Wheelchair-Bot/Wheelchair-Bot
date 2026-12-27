"""Build a portable local report with the actual speaker WAV and unedited ETH3D stills."""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import shutil
import subprocess
from zipfile import ZipFile

from .measure import HERE, RESULTS, ROOT, SOURCE
from .replay import AUDIO, eligible, load, supported


def asset(folder, name, kind, content):
    if folder:
        (folder / name).write_bytes(content)
        return name
    return "data:" + kind + ";base64," + base64.b64encode(content).decode("ascii")


def examples(data):
    """Illustrations pinned to recorded times. They have no effect on measurements."""
    assert supported(data["plant_3"][19], "left")
    assert supported(data["foreground_occlusion"][116], "right")
    dark = next(
        row for row in data["boxes_dark"] if eligible(row, "left") or eligible(row, "right")
    )
    return [
        dict(name="foreground_occlusion", index=116, label="Dim right · complete warning"),
        dict(name="plant_3", index=19, label="Dim left · reading without speech"),
        dict(name="foreground_occlusion", index=405, label="Warning cut short after 37 ms"),
        dict(name="foreground_occlusion", index=406, label="Next pair · range jumps"),
        dict(name="plant_2", index=57, label="Close on the right · different patch"),
        dict(name="boxes_dark", index=dark["index"], label="Darkness · no usable exposure"),
    ]


def photos(folder, name, indices):
    with ZipFile(SOURCE / f"{name}_mono.zip") as a, ZipFile(SOURCE / f"{name}_stereo.zip") as b:
        paths = [
            line.split()[1]
            for line in a.read(f"{name}/rgb.txt").decode().splitlines()
            if line.strip() and not line.startswith("#")
        ]
        return {
            i: [
                asset(folder, f"{name}-{i}-1.png", "image/png", a.read(name + "/" + paths[i])),
                asset(
                    folder,
                    f"{name}-{i}-2.png",
                    "image/png",
                    b.read(name + "/" + paths[i].replace("rgb/", "rgb2/")),
                ),
            ]
            for i in sorted(indices)
        }


def publish(folder, report, doc):
    """Ship only reviewed excerpts, unaltered stills, speaker outputs and replay."""
    video = "foreground-occlusion.mp4"
    shutil.copyfile(ROOT / video, folder / video)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-ss",
            "4.27",
            "-i",
            str(folder / video),
            "-frames:v",
            "1",
            "-q:v",
            "3",
            str(folder / "poster.jpg"),
        ],
        check=True,
    )
    (folder / "index.html").write_text(doc)
    files = {
        "index.html",
        video,
        "poster.jpg",
        "foreground-occlusion.vtt",
        "warnings-preview.txt",
        "warnings-preview.mp3",
        "warnings-preview.wav",
        "preview-close.wav",
        "preview-range.wav",
        "preview-cutoff.wav",
    }
    for scene in report["scenes"]:
        files.add(scene["audio"])
        files.update(filename for pair in scene["photos"].values() for filename in pair)
    if {p.name for p in folder.iterdir()} - {"checksums.sha256"} != files:
        raise ValueError("Review missing or unexpected files in the web folder before publication")
    with (folder / "checksums.sha256").open("w") as stream:
        for name in sorted(files):
            digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
            print(f"{digest}  {name}", file=stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true", help="Export media for GitHub Pages")
    folder = ROOT / "web" if parser.parse_args().pages else None
    if folder and not (folder / "warnings-preview.wav").is_file():
        parser.error("Run the video and preview builders first")
    report = json.loads((RESULTS / "summary.json").read_text())
    data = {s["name"]: load(s["name"]) for s in report["scenes"]}
    with (RESULTS / "session.csv").open() as stream:
        for r in csv.DictReader(stream):
            row = data[r["name"]][int(r["index"])]
            row["stable_mm"] = int(r["stable_mm"]) if r["stable_mm"] else None
            row["gate"] = r["gate"]
    report["examples"] = examples(data)
    for s in report["scenes"]:
        name = s["name"]
        rows = data[name]
        s["track"] = [
            [
                round(r["elapsed_ns"] / 1e9, 6),
                r["nearest_mm"],
                r["stable_mm"],
                r["gate"],
                r["left_mm"],
                r["right_mm"],
                r["dim"],
                r["raw_mm"] if r["gate"] == "live" else None,
            ]
            for r in rows
        ]
        selection = {e["index"] for e in s["events"] if "index" in e}
        selection.update(e["index"] for e in report["examples"] if e["name"] == name)
        if not selection:
            candidates = [
                r["index"]
                for r in rows
                if r["dim"] and (eligible(r, "left") or eligible(r, "right"))
            ]
            selection.add(candidates[len(candidates) // 2] if candidates else len(rows) // 2)
        s["photos"] = photos(folder, name, selection)
        s["audio"] = asset(
            folder, name + ".wav", "audio/wav", (AUDIO / (name + ".wav")).read_bytes()
        )
    doc = (HERE / "template.html").read_text()
    assert doc.count("__REPORT__") == 1
    doc = doc.replace("__REPORT__", json.dumps(report, separators=(",", ":")))
    if folder:
        doc = doc.replace("<!--NAVIGATION-->", (HERE / "navigation.html").read_text())
        doc = doc.replace("<!--FONT-->", '<link rel="stylesheet" href="../assets/type.css">')
        publish(folder, report, doc)
    else:
        nav = (
            "<b>Wheelchair Bot</b><small>Stereo v3 · Indoor tests</small>"
            '<a href="#listen">Go to audio ↓</a>'
        )
        (ROOT / "report.html").write_text(doc.replace("<!--NAVIGATION-->", nav))


if __name__ == "__main__":
    main()
