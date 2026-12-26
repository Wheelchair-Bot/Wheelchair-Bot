"""Compute raw observations from unmodified ETH3D frames, then score against IR."""

from __future__ import annotations

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch as spy

import cv2
import numpy as np

from wheelchair.live import stereo_depth
from wheelchair.live.stereo_depth import StereoDepth
from wheelchair.live.stereo_input import _exposed

from .eth3d import nearest, patch, sequence

SCENES = (
    "trashbin",
    "boxes",
    "desk_3",
    "mannequin_1",
    "mannequin_4",
    "sofa_3",
    "cables_3",
    "plant_1",
    "plant_5",
    "sofa_dark_2",
)
SOURCE = Path("dist/indoor-stereo")
OUT = Path(__file__).resolve().parent / "results"


def observe(i, t, start, images, matcher, crop=lambda x: x):
    a, b = images
    exposed = _exposed(a, 10) and _exposed(b, 4)
    # Record which of the production support checks won, without changing its result.
    original = stereo_depth._vertical_surface
    strip = None

    def track(*params):
        nonlocal strip
        strip = original(*params)
        return strip

    # Keep diagnostics even for rejected pairs. Replay enforces the gate.
    with spy.object(stereo_depth, "_vertical_surface", track):
        s = matcher.observe(crop(a), crop(b))
    return dict(
        index=i,
        stamp_ns=t,
        elapsed_ns=t - start,
        exposed=int(exposed),
        rgb_mean=round(float(a.mean()), 1),
        rgb2_mean=round(float(b.mean()), 1),
        support=("strip" if strip else "tile") if s else None,
        x=s.x if s else None,
        y=s.y if s else None,
        raw_mm=s.depth_mm if s else None,
    )


def score(row, z, shared):
    mm, u, v = nearest(z, shared)
    surface = stereo_depth.Surface(row["raw_mm"], row["x"], row["y"]) if row["raw_mm"] else None
    row.update(
        patch_mm=patch(z, surface),
        nearest_mm=mm,
        nearest_x=u,
        nearest_y=v,
        shared_px=int(np.count_nonzero(shared)),
    )


def evaluate(args):
    name, folder, out = args
    cv2.ocl.setUseOpenCL(False)
    cv2.setNumThreads(1)
    with sequence(folder, name) as (times, rig, frames, reference):
        matcher = StereoDepth(rig)
        rows = [
            observe(i, t, times[0], images, matcher, rig.crop)
            for i, (t, images) in enumerate(frames)
        ]
        # Read IR measurements only after all predictions have been made.
        for row in rows:
            z = rig.reference(reference(row["index"]))
            score(row, z, rig.shared(z))
    return save(name, rows, out)


def save(name, rows, out):
    out.mkdir(exist_ok=True, parents=True)
    with (out / f"{name}.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return (
        name,
        len(rows),
        sum(r["exposed"] for r in rows),
        sum(bool(r["raw_mm"]) for r in rows),
        sum(r["support"] == "strip" for r in rows),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", default=SCENES)
    parser.add_argument("--folder", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    print("Scene · frames · exposure passes · raw estimates · raw strips")
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(evaluate, [(n, args.folder, args.out) for n in args.names]):
            print(*result, flush=True)


if __name__ == "__main__":
    main()
