"""Build a standalone comparison page with measured outputs and an audio preview."""

import argparse
import base64
import csv
import json
from pathlib import Path


def encode(path):
    return base64.b64encode(path.read_bytes()).decode("ascii")


def load(results, name):
    with (results / name).open() as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("audio", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    import cv2
    import numpy as np

    angles = [[float(r["model"]), r["recorded"]] for r in load(args.results, "bearings.csv")]
    depth = load(args.results, "depths.csv")
    medium = load(args.results, "medium_vs_reference.csv")

    def stamps(rows):
        return [(r["segment"], r["frame"]) for r in rows]

    if stamps(depth) != stamps(medium):
        raise ValueError("Unaligned depth inputs")
    values = [
        [
            int(r["segment"]) * 60 + int(r["frame"]) // 20,
            float(r["edge"]),
            float(m["edge"]),
            float(r["reference"]),
        ]
        for r, m in zip(depth, medium)
    ]
    # Three unmodified scenes from the resized model inputs. No camera API.
    shots = {}
    for s, i in [(2, 1020), (0, 560), (1, 220)]:
        rgb = np.load(args.cache / str(s) / f"reference{i}.npy", allow_pickle=False)
        bgr = np.clip(rgb[:, :, ::-1] * 255, 0, 255).astype("uint8")
        ok, jpg = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 88])
        if not ok:
            raise ValueError("JPEG encoding failed")
        shots[s * 60 + i // 20] = base64.b64encode(jpg).decode("ascii")
    template = Path(__file__).with_name("report.template.html").read_text()
    template = template.replace(
        "@LICENSE@", Path(__file__).with_name("LICENSE-commabody").read_text()
    )
    for marker, value in {"ANGLES": angles, "DEPTH": values, "STILLS": shots}.items():
        template = template.replace("@" + marker + "@", json.dumps(value, separators=(",", ":")))
    args.output.write_text(template.replace("@AUDIO@", encode(args.audio)), encoding="utf8")


if __name__ == "__main__":
    main()
