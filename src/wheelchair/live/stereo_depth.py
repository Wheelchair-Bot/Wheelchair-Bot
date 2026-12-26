"""Conservative axial range to a textured patch in the common forward view."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from .depth import SensorError
from .stereo_luma import matching_pair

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


def _match(a, b, x0, y0, width, radius, minimum, margin):
    """Find an unambiguous match in either direction, including adjacent rows."""
    patch = a[y0 : y0 + TILE, x0 : x0 + width]
    left, top = max(0, x0 - radius), max(0, y0 - 3)
    window = b[top : y0 + TILE + 3, left : x0 + width + radius]
    scores = cv2.matchTemplate(window, patch, cv2.TM_CCOEFF_NORMED)
    _, best, _, (u, v) = cv2.minMaxLoc(scores)
    if best < minimum:
        return None
    scores[max(0, v - 1) : v + 2, max(0, u - 2) : u + 3] = -1
    if scores.max() >= best - margin:
        return None
    return left + u, top + v


def _unique(a, b, x, y, disparity, radius):
    """A repeated pattern can fool SGBM into choosing the same period both ways."""
    x0, y0 = x - TILE // 2, y - TILE // 2
    match = _match(a, b, x0, y0, TILE, radius, 0.75, 0.08)
    return match is not None and abs(match[1] - y0) <= 1 and abs(x0 - match[0] - disparity) <= 1.5


def _vertical_surface(a, b, disparity, valid, masks, scale, radius, nearer_than):
    """Require three independent, reciprocal matches along a textured upright strip."""
    width, height = 4, 3 * TILE
    min_seeds, step = 24, 4
    # SGBM tends to smooth narrow regions into the background. Let reciprocal
    # pixels propose a strip, but never infer depth from those seeds alone.
    valid = valid & (disparity > nearer_than)
    if not valid.any():
        return None
    rows = len(a) - height + 1
    support = cv2.boxFilter(
        valid.astype(np.uint8),
        cv2.CV_16S,
        (width, height),
        normalize=False,
        anchor=(0, 0),
        borderType=cv2.BORDER_CONSTANT,
    )[:rows]
    if support.max() < min_seeds:
        return None
    # Each column of each segment needs vertical texture. A plain edge or
    # one bright horizontal line cannot provide an entire strip's evidence.
    change = cv2.absdiff(a[1:], a[:-1])
    edges = cv2.boxFilter(
        (change >= 8).astype(np.uint8),
        -1,
        (1, TILE - 1),
        normalize=False,
        anchor=(0, 0),
        borderType=cv2.BORDER_CONSTANT,
    )
    texture = np.minimum.reduce([edges[i : i + rows] for i in range(0, height, TILE)])
    texture = cv2.erode(
        texture,
        np.ones((1, width), np.uint8),
        anchor=(0, 0),
        borderType=cv2.BORDER_CONSTANT,
        borderValue=0,
    )
    # Bound CPU use in dense detail. Sample every four rows, at every column.
    score = np.where((texture >= 5) & (support >= min_seeds), support + 6 * texture, 0)[::step]
    ys, xs = np.nonzero(score)
    result = None
    for index in np.argsort(-score[ys, xs])[:32]:
        x, y = int(xs[index]), step * int(ys[index])
        section = np.s_[y : y + height, x : x + width]
        values = disparity[section][valid[section]]
        values = values[values > nearer_than]
        if len(values) < min_seeds or not masks[0][section].all():
            continue
        match = _match(a, b, x, y, width, radius, 0.88, 0.1)
        if match is None or match[1] != y:
            continue
        other = match[0]
        shift = x - other
        if not max(MIN_DISPARITY, scale / MAX_MM) <= shift <= min(radius - 3, scale / MIN_MM):
            continue
        if not masks[1][y : y + height, other : other + width].all():
            continue
        agreeing = values[np.abs(values - shift) <= 1]
        if len(agreeing) < min_seeds:
            continue
        if not all(
            _match(b, a, other, row, width, radius, 0.88, 0.1) == (x, row)
            and (row == y or _match(a, b, x, row, width, radius, 0.88, 0.1) == (other, row))
            for row in range(y, y + height, TILE)
        ):
            continue
        median = float(np.median(agreeing))
        result = Surface(round(scale / median), x + width // 2, y + height // 2)
        nearer_than = median + 1
    return result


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
            images.append(cv2.remap(image, *maps, cv2.INTER_LINEAR))
        # A Gaussian kernel spans most of a narrow pole and mixes its texture
        # with the background. Denoise for SGBM and broad tiles, but verify
        # upright strips on the rectified samples before that blur.
        rectified = matching_pair(*images, self.masks)
        a, b = (cv2.GaussianBlur(im, (3, 3), 0.8) for im in rectified)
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
        broad = valid & _similar(a, aligned)
        if self.flip:
            result = _surface(disparity[:, ::-1], broad[:, ::-1], self.scale)
        else:
            result = _surface(disparity, broad, self.scale)
        if result is not None:
            x = a.shape[1] - result.x if self.flip else result.x
            if not _unique(a, b, x, result.y, self.scale / result.depth_mm, self.count):
                result = None
        # Preserve a supported broad result unless a distinctly closer strip wins.
        limit = self.scale / result.depth_mm + 1 if result else 0
        strip = _vertical_surface(
            *rectified, disparity, valid, self.masks, self.scale, self.count, limit
        )
        if strip is not None and self.flip:
            strip = Surface(strip.depth_mm, a.shape[1] - strip.x, strip.y)
        return strip or result
