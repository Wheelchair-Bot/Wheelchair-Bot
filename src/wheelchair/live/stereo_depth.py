"""Conservative axial range to a textured patch in the common forward view."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from .depth import SensorError

MIN_MM = 250
MAX_MM = 2000
MIN_DISPARITY = 5
TILE = 16


@dataclass(frozen=True)
class Surface:
    depth_mm: int  # From the rectified camera origin, never from the footrests.
    x: int  # Narrow-image tile center after rectification
    y: int

    @property
    def cue(self):
        if not MIN_MM <= self.depth_mm <= MAX_MM:
            raise SensorError("Range outside the stereo test window")
        if self.depth_mm < 500:
            return "stereoNear"
        return "stereoMid" if self.depth_mm < 1000 else "stereoFar"


def _matcher(minimum: int, count: int):
    return cv2.StereoSGBM_create(
        minDisparity=minimum,
        numDisparities=count,
        blockSize=5,
        P1=8 * 25,
        P2=32 * 25,
        disp12MaxDiff=1,
        preFilterCap=31,
        uniquenessRatio=15,
        speckleWindowSize=60,
        speckleRange=1,
        mode=cv2.STEREO_SGBM_MODE_SGBM,
    )


def _mean(image):
    return cv2.boxFilter(image, cv2.CV_32F, (9, 9))


def _similar(first, second):
    """Test actual local contrast and correlation after aligning correspondences."""
    a, b = first.astype(np.float32), second.astype(np.float32)
    ma, mb = _mean(a), _mean(b)
    va, vb = _mean(a * a) - ma * ma, _mean(b * b) - mb * mb
    covariance = _mean(a * b) - ma * mb
    return (va >= 64) & (vb >= 64) & (covariance > 0.8 * np.sqrt(np.maximum(0, va * vb)))


def _surface(disparity, valid, scale) -> Surface | None:
    """Select a supported range plateau. Do not report a single extreme pixel."""
    h, w = disparity.shape
    rows, cols = h // TILE, w // TILE
    tiles = np.where(valid, disparity, 0)[: rows * TILE, : cols * TILE]
    tiles = tiles.reshape(rows, TILE, cols, TILE).transpose(0, 2, 1, 3).reshape(rows, cols, -1)
    # A strict majority must agree in a 16x16 window. Ignore isolated matches.
    good = np.count_nonzero(tiles, axis=2) >= 0.65 * TILE**2
    if not good.any():
        return None
    y, x = np.nonzero(good)
    values = tiles[y, x]
    medians = np.median(values, axis=1)
    close = np.abs(values - medians[:, None]) <= np.maximum(1, 0.06 * medians[:, None])
    supported = close.sum(axis=1) >= 0.60 * TILE**2
    if not supported.any():
        return None
    # Prefer central tiles for ties on a flat board.
    nearest = medians[supported].max()
    candidates = supported & (medians >= nearest - 0.25)
    indices = np.flatnonzero(candidates)
    i = indices[np.argmin((x[indices] - cols // 2) ** 2 + (y[indices] - rows // 2) ** 2)]
    mm = round(scale / float(np.median(values[i, close[i]])))
    return Surface(mm, int(x[i] * TILE + TILE // 2), int(y[i] * TILE + TILE // 2))


def _unique(a, b, x, y, disparity, radius):
    """Check the winning patch for competing alignments, even on the wrong side.

    A repeating pattern can fool both SGBM passes into preferring the same
    period. Include negative shifts and a few adjacent rows in this last check.
    """
    x0, y0 = x - TILE // 2, y - TILE // 2
    patch = a[y0 : y0 + TILE, x0 : x0 + TILE]
    left, top = max(0, x0 - radius), max(0, y0 - 3)
    window = b[top : y0 + TILE + 3, left : x0 + TILE + radius]
    scores = cv2.matchTemplate(window, patch, cv2.TM_CCOEFF_NORMED)
    _, best, _, (u, v) = cv2.minMaxLoc(scores)
    if best < 0.75 or abs(top + v - y0) > 1 or abs(x0 - left - u - disparity) > 1.5:
        return False
    scores[max(0, v - 1) : v + 2, max(0, u - 2) : u + 3] = -1
    return scores.max() < best - 0.08


class StereoDepth:
    """Rectify unequal lenses to one grid, then verify matches in both directions."""

    def __init__(self, calibration):
        self.size = calibration.size
        narrow, wide, focal, baseline = calibration.rectification()
        self.scale = focal * abs(baseline)
        if not math.isfinite(self.scale) or self.scale <= MIN_DISPARITY * MIN_MM:
            raise SensorError("Unusable stereo scale")
        # OpenCV looks to the left for positive disparity. Mirroring both
        # images accommodates either physical order without swapping intrinsics.
        self.flip = baseline < 0
        self.maps = []
        self.masks = []
        width, height = self.size
        for mx, my in (narrow, wide):
            if self.flip:
                mx, my = cv2.flip(mx, 1), cv2.flip(my, 1)
            valid = (0 <= mx) & (mx < width - 1) & (0 <= my) & (my < height - 1)
            self.masks.append(cv2.erode(valid.astype(np.uint8), np.ones((11, 11), np.uint8)))
            self.maps.append(cv2.convertMaps(mx, my, cv2.CV_16SC2))
        # SGBM search is in 16-pixel increments. Cut off extreme disparities
        # rather than treating a search-limit match as a real surface.
        self.count = min(128, 16 * math.ceil((self.scale / MIN_MM + 3) / 16))
        self.forward = _matcher(0, self.count)
        self.reverse = _matcher(1 - self.count, self.count)
        self.y, self.x = np.indices(self.masks[0].shape, dtype=np.float32)

    def observe(self, narrow: np.ndarray, wide: np.ndarray) -> Surface | None:
        images = []
        for image, maps in zip((narrow, wide), self.maps):
            if image.shape != self.size[::-1] or image.dtype != np.uint8:
                raise SensorError("Frame does not match calibrated camera resolution")
            mapped = cv2.remap(image, *maps, cv2.INTER_LINEAR)
            images.append(cv2.GaussianBlur(mapped, (3, 3), 0.8))
        a, b = images
        # SGBM's signed disparity values have four fractional bits.
        disparity = self.forward.compute(a, b).astype(np.float32) / 16
        reverse = self.reverse.compute(b, a).astype(np.float32) / 16
        target = self.x - disparity
        back = cv2.remap(reverse, target, self.y, cv2.INTER_NEAREST)
        mask = cv2.remap(self.masks[1], target, self.y, cv2.INTER_NEAREST)
        valid = (
            (self.masks[0] != 0)
            & (mask != 0)
            & (disparity >= max(MIN_DISPARITY, self.scale / MAX_MM))
            & (disparity <= min(self.count - 3, self.scale / MIN_MM))
            & (np.abs(back + disparity) <= 1.0)
        )
        if not valid.any():
            return None
        aligned = cv2.remap(b, target, self.y, cv2.INTER_LINEAR)
        valid &= _similar(a, aligned)
        if self.flip:
            disparity, valid = disparity[:, ::-1], valid[:, ::-1]
        result = _surface(disparity, valid, self.scale)
        if result is None:
            return None
        x = a.shape[1] - result.x if self.flip else result.x
        if _unique(a, b, x, result.y, self.scale / result.depth_mm, self.count):
            return result
        return None
