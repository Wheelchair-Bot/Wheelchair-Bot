"""Replay both lens pairs of the two indoor laser-scanned video datasets."""

from __future__ import annotations

import re

import cv2
import numpy as np

from wheelchair.live.native import FRAME_LIMIT_NS
from wheelchair.live.stereo_depth import StereoDepth

from .laser import RectifiedPair
from .measure import OUT, SOURCE, observe, save, score

ROOMS = ("terrains", "delivery_area")
VIDEOS = tuple(f"{room}_{lens}" for room in ROOMS for lens in ("45", "67"))


def unpack(source, room):
    import libarchive

    pattern = re.compile(
        rf"{room}/stereo_pairs/images_rig_cam([46])-(\d+)\.png-images_rig_cam([57])-(\d+)\.png/"
        r"(calib\.txt|im[01]\.png|disp0GT\.pfm|mask0nocc\.png)"
    )
    with libarchive.file_reader(str(source / f"{room}_rig_stereo_pairs_gt.7z")) as archive:
        for entry in archive:
            match = pattern.fullmatch(entry.pathname)
            if not match:
                continue
            left, t0, right, t1, filename = match.groups()
            if (
                t0 != t1
                or int(right) != int(left) + 1
                or not entry.isfile
                or entry.size > 8_000_000
            ):
                raise ValueError(entry.pathname)
            folder = source / f"{room}_{left}{right}" / t0
            folder.mkdir(parents=True, exist_ok=True)
            (folder / filename).write_bytes(b"".join(entry.get_blocks()))


def measure(name, source=SOURCE, out=OUT):
    folders = sorted((source / name).iterdir(), key=lambda path: int(path.name))
    stamps = [int(folder.name) for folder in folders]
    if not stamps or not all(0 < delta <= FRAME_LIMIT_NS for delta in np.diff(stamps)):
        raise ValueError("Missing frames or gap")
    previous = None
    rows = []
    for i, folder in enumerate(folders):
        # The published rectification and baseline vary slightly by timestamp.
        rig = RectifiedPair(folder / "calib.txt")
        matcher = StereoDepth(rig)
        images = [cv2.imread(str(folder / f"im{k}.png"), cv2.IMREAD_GRAYSCALE) for k in range(2)]
        if np.array_equal(*images) or (
            previous and any(np.array_equal(a, b) for a, b in zip(images, previous))
        ):
            raise ValueError("Duplicate image")
        previous = images
        rows.append(observe(i, stamps[i], stamps[0], images, matcher))
    for row, folder in zip(rows, folders):
        z = RectifiedPair(folder / "calib.txt").reference(folder)
        score(row, z, z > 0)
    save(name, rows, out)


if __name__ == "__main__":
    cv2.setNumThreads(1)
    for room in ROOMS:
        unpack(SOURCE, room)
        for lens in ("45", "67"):
            measure(f"{room}_{lens}")
