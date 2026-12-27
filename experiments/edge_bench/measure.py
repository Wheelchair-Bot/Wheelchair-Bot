"""Run the published stereo matcher on held-out recordings. Score only after inference."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from experiments.indoor_stereo.eth3d import FOCAL, nearest, sequence
from experiments.indoor_stereo.measure import observe, save, score
from wheelchair.live.stereo_depth import StereoDepth

HERE = Path(__file__).resolve().parent
ROOT = Path("dist/edge-bench")
SOURCE = ROOT / "source"
RESULTS = HERE / "results"
SCENES = {
    "plant_2": "Plant 2",
    "plant_3": "Plant 3",
    "plant_4": "Plant 4",
    "foreground_occlusion": "Foreground occlusion",
    "scale_change": "Approach and retreat",
    "desk_ir_light": "Desk under infrared light",
    "plant_scene_3": "Plant crossing the view",
    "mannequin_face_1": "Mannequin face 1",
    "cables_5": "Cable clutter in motion",
    "boxes_dark": "Boxes in darkness",
    "table_local_light_changes": "Tables by flashlight",
    "desk_global_light_changes": "Desk with lights switching",
    "plant_dark": "Plant in darkness",
    "desk_1": "Cluttered desk",
    "mannequin_face_2": "Mannequin face 2",
    "plant_scene_2": "Plant and furniture",
    "einstein_global_light_changes_2": "Room with lights switching",
    "mannequin_5": "Mannequin entering the view",
    "mannequin_face_3": "Mannequin face 3",
    "plant_scene_1": "Plant, sofa and table",
    "mannequin_head": "Mannequin head in motion",
    "desk_2": "Desk in fast motion",
}


def project(z, shared, shift):
    """Forward-project measured samples to camera 2, leaving holes and keeping nearest Z."""
    y, x = np.nonzero(shared & np.isfinite(z) & (z > 0))
    depth = z[y, x]
    other = np.rint(x + shift / depth).astype(np.int32)
    valid = (other >= 0) & (other < z.shape[1])
    out = np.full(z.shape, np.inf, np.float32)
    np.minimum.at(out, (y[valid], other[valid]), depth[valid])
    out[~np.isfinite(out)] = 0
    return out


def edges(row, z, shared, shift):
    # The two camera images stay in their native order. Only the IR reference
    # changes viewpoint. Never fill holes or copy/reflect a camera view.
    second = project(z, shared, shift)
    width = z.shape[1]
    margin = width // 5
    columns = np.arange(width)
    for side, image, mask in (
        ("left", z, shared & (columns < margin)),
        ("right", second, (second > 0) & (columns >= width - margin)),
        ("fixed_right", z, shared & (columns >= width - margin)),
    ):
        mm, x, y = nearest(image, mask)
        row.update({side + "_mm": mm, side + "_x": x, side + "_y": y})
    row["match_x2"] = round(row["x"] + shift / row["raw_mm"], 3) if row["raw_mm"] else None


def evaluate(name):
    cv2.ocl.setUseOpenCL(False)
    cv2.setNumThreads(1)
    with sequence(SOURCE, name) as (times, rig, frames, reference):
        matcher = StereoDepth(rig)
        rows = [
            observe(i, t, times[0], images, matcher, rig.crop)
            for i, (t, images) in enumerate(frames)
        ]
        for row in rows:
            z = rig.reference(reference(row["index"]))
            shared = rig.shared(z)
            score(row, z, shared)
            edges(row, z, shared, -FOCAL * rig.baseline)
    return save(name, rows, RESULTS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", default=list(SCENES))
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not set(args.names).issubset(SCENES):
        parser.error("Unknown recording")
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(evaluate, args.names):
            print(*result, flush=True)
