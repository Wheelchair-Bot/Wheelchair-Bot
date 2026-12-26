"""Negative control for using approximate image registration as calibration.

The measurement scale here is deliberately the synthetic demo fixture. Count
trigger events only. The real streams have no validated metric calibration.
No values from this test can be used for obstacle ranges.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from controls import replay
from correspondence import FIT_END, warp


def runs(valid):
    ends = np.flatnonzero(np.diff(np.r_[False, valid, False])).reshape(-1, 2)
    return [(lo, hi) for lo, hi in ends if hi - lo >= 3]


def run(folder):
    cv2.setNumThreads(1)
    views = np.load(folder / "views.npy", mmap_mode="r")
    transform = np.load(folder / "registration.npy")
    meta = np.load(folder / "timing.npz")
    exposed = meta["exposed"].copy()
    exposed[:FIT_END] = False
    result = {}
    for reverse in (False, True):
        # Both optical orders, no inserted targets. Reset after each exposure
        # loss to test independent clips. Real bench sessions stop on loss.
        stats = dict(evaluated=0, stable=0, range_started=0, range_complete=0, unknown_complete=0)
        for lo, hi in runs(exposed):

            def pairs():
                for i in range(lo, hi):
                    a, b = views[0, i], warp(views[1, i], transform)
                    yield (a[:, ::-1], b[:, ::-1]) if reverse else (a, b)

            stamps = meta["stamps"][lo:hi]
            row = replay("background", pairs(), stamps, None)
            stats["evaluated"] += len(stamps)
            stats["stable"] += row["stable"]
            stats["range_started"] += sum(cue != "noDepth" for _, cue in row["started"])
            stats["range_complete"] += sum(cue != "noDepth" for cue in row["complete"])
            stats["unknown_complete"] += row["complete"].count("noDepth")
        result["flipped" if reverse else "original"] = stats
    print(folder.name, result, flush=True)
    (folder / "stress.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    run(parser.parse_args().folder)
