"""Measure the original 36 indoor sessions. Read depth only after stereo inference."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2

from experiments.edge_bench import measure as additional
from experiments.indoor_stereo import measure as first
from experiments.indoor_stereo import videos
from experiments.indoor_stereo.eth3d import FOCAL, sequence
from wheelchair.live.stereo_depth import StereoDepth
from wheelchair.live.stereo_input import _exposed

HERE = Path(__file__).resolve().parent
ROOT = Path("dist/stereo-v4")
RESULTS = HERE / "results"
FIRST = first.SCENES + videos.VIDEOS
ADDITIONAL = tuple(additional.SCENES)
SCENES = {
    **{name: name.replace("_", " ").capitalize() for name in FIRST},
    **additional.SCENES,
}


def observe(index, stamp, start, images, tracker, rig):
    """Keep original luma for exposure decisions and reset tracking on rejected frames."""
    a, b = images
    exposed = _exposed(a, 10) and _exposed(b, 4)
    if exposed:
        surface = tracker.observe(rig.crop(a), rig.crop(b), stamp=stamp)
    else:
        tracker.reset()
        surface = None
    return dict(
        index=index,
        stamp_ns=stamp,
        elapsed_ns=stamp - start,
        exposed=int(exposed),
        rgb_mean=round(float(a.mean()), 1),
        rgb2_mean=round(float(b.mean()), 1),
        support=tracker.support if surface else None,
        x=surface.x if surface else None,
        y=surface.y if surface else None,
        raw_mm=surface.depth_mm if surface else None,
    )


def evaluate(name, out=RESULTS):
    cv2.ocl.setUseOpenCL(False)
    cv2.setNumThreads(1)
    if name in videos.VIDEOS:
        # The four laser streams have a new rectification per timestamp.
        # Fit a fresh matcher each time. Do not transfer tracks across calibrations.
        videos.measure(name, out=out)
        return name, "laser"

    from wheelchair.live.stereo_track import StereoTracker

    source = additional.SOURCE if name in ADDITIONAL else first.SOURCE
    with sequence(source, name) as (times, rig, frames, reference):
        tracker = StereoTracker(StereoDepth(rig))
        rows = [
            observe(i, t, times[0], images, tracker, rig) for i, (t, images) in enumerate(frames)
        ]
        for row in rows:
            z = rig.reference(reference(row["index"]))
            shared = rig.shared(z)
            first.score(row, z, shared)
            # Keep the calibration scale so we can score the v3 narrow-view
            # patch in the other camera without running new inference on v3.
            row["shift_px_mm"] = -FOCAL * rig.baseline
            additional.edges(row, z, shared, row["shift_px_mm"])
    return first.save(name, rows, out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", default=list(SCENES))
    parser.add_argument("--out", type=Path, default=RESULTS)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not set(args.names).issubset(SCENES) or len(set(args.names)) != len(args.names):
        parser.error("Unknown or repeated recording")
    if args.workers < 1:
        parser.error("Expected at least one worker")
    with ProcessPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(evaluate, name, args.out) for name in args.names]
        for job in jobs:
            print(*job.result(), flush=True)


if __name__ == "__main__":
    main()
