"""Build a portable local report with the actual speaker WAV and unedited ETH3D stills."""

from __future__ import annotations

import base64
import csv
import json
from zipfile import ZipFile

from .measure import HERE, RESULTS, ROOT, SOURCE
from .replay import AUDIO, eligible, load, supported


def asset(kind, content):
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


def photos(name, indices):
    with ZipFile(SOURCE / f"{name}_mono.zip") as a, ZipFile(SOURCE / f"{name}_stereo.zip") as b:
        paths = [
            line.split()[1]
            for line in a.read(f"{name}/rgb.txt").decode().splitlines()
            if line.strip() and not line.startswith("#")
        ]
        return {
            i: [
                asset("image/png", a.read(name + "/" + paths[i])),
                asset("image/png", b.read(name + "/" + paths[i].replace("rgb/", "rgb2/"))),
            ]
            for i in sorted(indices)
        }


def main():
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
        s["photos"] = photos(name, selection)
        s["audio"] = asset("audio/wav", (AUDIO / (name + ".wav")).read_bytes())
    doc = (HERE / "template.html").read_text()
    assert doc.count("__REPORT__") == 1
    (ROOT / "report.html").write_text(
        doc.replace("__REPORT__", json.dumps(report, separators=(",", ":")))
    )


if __name__ == "__main__":
    main()
