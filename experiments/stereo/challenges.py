"""Additional offline synthetic controls on different parts of each real clip.

Score the matcher and the rendered speech independently of the native exposure
gate. The raw gate is evaluated separately so the same inputs can be compared
even when the earlier implementation rejected the scene at startup.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from controls import replay
from correspondence import warp

# Use neither the registration frames nor the main 891:951 control window.
# start, left pixel, top pixel, width, disparity in the 400 x 240 test grid
TRIALS = ((240, 123, 65, 4, 28), (540, 273, 107, 6, 15), (1020, 184, 85, 9, 9))


def insert(pairs, trial, kind):
    start, x, y, width, disparity = trial
    rng = np.random.default_rng(9000 + start)
    low, high = (24, 72) if kind.startswith("dim") else (42, 194)
    if kind == "dim_square":
        width = 64
    target = rng.integers(low, high, (64, width), dtype=np.uint8)
    for a, b in pairs:
        # Keep the texture fixed but vary the imaging noise in each camera.
        a, b = a.copy(), b.copy()
        for side, image in enumerate((a, b)):
            if side and kind == "one_view":
                continue
            left = x - side * disparity
            noise = rng.integers(-2, 3, target.shape)
            image[y : y + len(target), left : left + width] = target + noise
        yield a, b


def run(folder):
    cv2.setNumThreads(1)
    views = np.load(folder / "views.npy", mmap_mode="r")
    transform = np.load(folder / "registration.npy")
    stamps = np.load(folder / "timing.npz")["stamps"]
    rows = []
    for trial in TRIALS:
        start, x, y, width, shift = trial
        section = slice(start, start + 60)
        images = [(a, warp(b, transform)) for a, b in views[:, section].transpose(1, 0, 2, 3)]
        kinds = ["stripe", "one_view"]
        if folder.name == "four":
            kinds.extend(("dim_square", "dim_stripe"))
        for kind in kinds:
            out = folder / f"{kind}_{start}.wav"
            row = replay("background", insert(images, trial, kind), stamps[section], out)
            expected = {28: "stereoNear", 15: "stereoMid", 9: "stereoFar"}[shift]
            if kind == "one_view":
                expected = "noDepth"
            rows.append(dict(kind=kind, start=start, expected=expected, **row))
            print(
                folder.name,
                start,
                kind,
                expected,
                row["stable"],
                row["started"],
                row["complete"],
                flush=True,
            )
    (folder / "challenges.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    run(parser.parse_args().folder)
