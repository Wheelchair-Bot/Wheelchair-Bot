"""Offline pixel diagnostics only. No distance scale, device profile or speech."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from wheelchair.live import stereo_depth as depth
from wheelchair.live.stereo_cal import OUTPUT

FIT_END = 200  # First ten seconds reserved for coarse registration.
CV_SIZE = OUTPUT[::-1]
Y, X = np.indices(CV_SIZE, dtype=np.float32)


def keypoints(a, b):
    sift = cv2.SIFT_create(contrastThreshold=0.018)
    ka, da = sift.detectAndCompute(a, None)
    kb, db = sift.detectAndCompute(b, None)
    if da is None or db is None or len(db) < 2:
        return np.empty((0, 4))
    pairs = []
    for m, n in cv2.BFMatcher().knnMatch(da, db, k=2):
        p, q = ka[m.queryIdx].pt, kb[m.trainIdx].pt
        if m.distance < 0.72 * n.distance and max(abs(p[i] - q[i]) for i in (0, 1)) < 40:
            pairs.append((*p, *q))
    return np.array(pairs).reshape(-1, 4)


def register(views):
    """Fit one fixed background warp per segment, never one warp per frame.

    This absorbs some real parallax. It cannot define zero disparity at infinity.
    """
    points = np.concatenate([keypoints(*views[:, i]) for i in range(0, FIT_END, 5)])
    h, mask = cv2.findHomography(points[:, :2], points[:, 2:], cv2.RANSAC, 2, maxIters=3000)
    if h is None or mask.sum() < 100:
        raise ValueError("Not enough common features for the pixel diagnostic")
    return np.linalg.inv(h)


def warp(b, transform):
    return cv2.warpPerspective(b, transform, OUTPUT, flags=cv2.INTER_LINEAR)


class Pixels:
    """Use Wheelchair-Bot's SGBM, correlation and uniqueness tests without an optical baseline."""

    def __init__(self, transform):
        # Search both signs since the physical camera order is not assumed.
        self.matcher = depth._matcher(-32, 64)
        self.transform = transform
        mask = warp(np.ones(CV_SIZE, np.uint8), transform)
        self.mask = cv2.erode(mask, np.ones((11, 11), np.uint8))

    def test(self, narrow, wide):
        a = cv2.GaussianBlur(narrow, (3, 3), 0.8)
        b = cv2.GaussianBlur(warp(wide, self.transform), (3, 3), 0.8)
        d = self.matcher.compute(a, b).astype(np.float32) / 16
        other = self.matcher.compute(b, a).astype(np.float32) / 16
        back = cv2.remap(other, X - d, Y, cv2.INTER_NEAREST)
        visible = cv2.remap(self.mask, X - d, Y, cv2.INTER_NEAREST)
        good = (visible != 0) & (np.abs(d) <= 29) & (np.abs(back + d) <= 1)
        good &= depth._similar(a, cv2.remap(b, X - d, Y, cv2.INTER_LINEAR))
        # Compare the relative horizontal shift with the bench's minimum
        # disparity. Keep the sign to avoid combining opposite shifts.
        candidate = good & (np.abs(d) >= depth.MIN_DISPARITY)
        supported = False
        if candidate.any():
            side = depth.TILE
            count = candidate.reshape(15, side, 25, side).sum(axis=(1, 3))
            for i, j in zip(*np.where(count >= 0.65 * side**2)):
                y, x = i * side, j * side
                section = np.s_[y : y + side, x : x + side]
                vals = d[section][candidate[section]]
                median = np.median(vals)
                coherent = np.abs(vals - median) <= max(1, 0.06 * abs(median))
                if coherent.sum() >= 0.6 * side**2 and depth._unique(
                    a, b, x + side // 2, y + side // 2, median, 64
                ):
                    supported = True
                    break
        return int(good.sum()), int(candidate.sum()), supported


def run(folder):
    cv2.setNumThreads(1)
    cv2.setRNGSeed(0)
    views = np.load(folder / "views.npy", mmap_mode="r")
    meta = np.load(folder / "timing.npz")
    transform = register(views)
    np.save(folder / "registration.npy", transform)
    match = Pixels(transform)
    details = []
    # Every held-out pair is processed, even if it fails exposure. Only
    # exposure-eligible rows are counted in the primary results.
    for i in range(FIT_END, views.shape[1]):
        good, big, supported = match.test(*views[:, i])
        details.append((i, meta["exposed"][i], meta["still"][i], good, big, supported))
    table = np.array(details, dtype=int)
    np.savetxt(
        folder / "pixels.csv",
        table,
        fmt="%d",
        delimiter=",",
        header="index,exposed,standstill,correspondences,over_threshold,supported",
    )
    eligible = table[table[:, 1] > 0]
    still = eligible[eligible[:, 2] > 0]
    result = dict(
        evaluated=len(table),
        exposed=len(eligible),
        supported=int(eligible[:, 5].sum()),
        still=len(still),
        still_supported=int(still[:, 5].sum()),
        median_correspondences=float(np.median(eligible[:, 3])),
        median_over_threshold=float(np.median(eligible[:, 4])),
        supported_all=int(table[:, 5].sum()),
    )
    print(folder.name, result, flush=True)
    (folder / "pixels.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    run(parser.parse_args().folder)
