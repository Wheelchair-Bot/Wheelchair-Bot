"""Conservative axial range to a textured patch in the common forward view."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from .depth import SensorError
from .stereo_luma import lift_shadows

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


def _textured(image, mask, x, y):
    """Require real detail across multiple rows and columns in each view."""
    if not mask[y : y + TILE, x : x + TILE].all():
        return False
    tile = image[y : y + TILE, x : x + TILE]
    # A thin bar with a single horizontal break can pass patch correlation
    # even though its apparent support is mostly the surrounding flat field.
    for direction in (tile, tile.T):
        changes = cv2.absdiff(direction[1:], direction[:-1]) >= 6
        if np.count_nonzero(changes.sum(axis=1) >= 2) < 3:
            return False
    return True


def _surface(a, b, disparity, valid, masks, scale, radius, *, dim=False) -> Surface | None:
    """Find a coherent, uniquely matched 16x16 plateau within the common view."""
    # An edge crossing the fixed grid can otherwise split its valid support
    # across two tiles. Sample at half-tile intervals without wrapping borders.
    step = TILE // 2
    support = cv2.boxFilter(
        valid.astype(np.uint8),
        cv2.CV_16S,
        (TILE, TILE),
        normalize=False,
        anchor=(0, 0),
        borderType=cv2.BORDER_CONSTANT,
    )
    rows, cols = np.subtract(valid.shape, TILE - 1)
    y, x = np.nonzero(support[:rows:step, :cols:step] >= 0.65 * TILE**2)
    if not len(x):
        return None
    x, y = x * step, y * step
    values = np.lib.stride_tricks.sliding_window_view(np.where(valid, disparity, 0), (TILE, TILE))[
        y, x
    ].reshape(len(x), -1)
    medians = np.median(values, axis=1)
    close = np.abs(values - medians[:, None]) <= np.maximum(1, 0.06 * medians[:, None])
    # Maintain valid support at the location we report, away from discontinuities.
    middle = slice(TILE // 2 - 2, TILE // 2 + 2)
    center = close.reshape(-1, TILE, TILE)[:, middle, middle]
    supported = (close.sum(axis=1) >= 0.60 * TILE**2) & (center.sum(axis=(1, 2)) >= 12)
    if not supported.any():
        return None
    # Check multiple candidates within the closest supported layer only.
    nearest = medians[supported].max()
    indices = np.flatnonzero(supported & (medians >= nearest - max(0.5, nearest * 0.06)))
    distance = (x[indices] + TILE // 2 - a.shape[1] // 2) ** 2 + (
        y[indices] + TILE // 2 - a.shape[0] // 2
    ) ** 2
    # Break quarter-pixel disparity ties by stronger support, then center proximity.
    order = np.lexsort((distance, -close[indices].sum(axis=1), -np.rint(4 * medians[indices])))
    candidates = []
    for i in indices[order[:8]]:
        u, v = int(x[i]), int(y[i])
        if _textured(a, masks[0], u, v):
            candidates.append((u, v, float(np.median(values[i, close[i]]))))
    result = _verify_tiles(a, b, candidates, masks[1], scale, radius)
    if result is not None:
        return result

    # A dim close surface with little vertical detail can have almost equal
    # scores a few rows apart at the same horizontal displacement. Require a
    # strong, reciprocal match on the exact rectified row in this case.
    if dim:
        near = [(u, v, d) for u, v, d in candidates if round(scale / d) < 500]
        result = _verify_tiles(a, b, near, masks[1], scale, radius, same_row=True)
        if result is not None:
            return result

    # A half-pixel shift can decorrelate fine detail at both adjacent integer
    # positions. Resample the narrow view at pixel midpoints only for such
    # disparities. Require the extra source column and the same reciprocal test.
    fractional = [
        (u, v, d)
        for u, v, d in candidates
        if 0.25 <= d % 1 <= 0.75
        and u + TILE < a.shape[1]
        and masks[0][v : v + TILE, u + TILE].all()
    ]
    if not fractional:
        return None
    halfway = cv2.addWeighted(a[:, :-1], 0.5, a[:, 1:], 0.5, 0)
    return _verify_tiles(halfway, b, fractional, masks[1], scale, radius, offset=0.5)


def _edge_surface(a, b, disparity, valid, masks, scale, radius, current):
    """Recover close edge texture split across patches or lost in local shadows.

    A broad tile normally needs contrast in most small overlapping windows.
    On an edge we can instead require contrast and reciprocal correlation
    across the entire tile, with dense two-way disparity support at its core.
    """
    # In positive-disparity coordinates the accessible edges are the right
    # of the first view and the left of the second. Check both at the actual
    # displacement. Neither a shifted search border nor a padded pixel counts.
    half, step = TILE // 2, TILE // 4
    width = a.shape[1]
    region = np.s_[half : 1 - half : step, half : 1 - half : step]
    cols = np.arange(half, width - half + 1, step)
    centers = disparity[region]
    margin = width // 5
    peripheral = (cols > width - margin) | (cols - centers < margin)
    # Keep the current verified patch unless the new layer is distinctly closer.
    minimum = max(scale / 500, scale / current.depth_mm + 1 if current else 0)
    y, x = np.nonzero(valid[region] & peripheral & (centers > minimum))
    if not len(x):
        return None

    # The center itself must be a reciprocal pixel. Limit the cost in scenes
    # densely covered by near texture, then favor coherent close surfaces.
    seed = centers[y, x]
    if len(seed) > 512:
        keep = np.argsort(-seed)[:512]
        y, x, seed = y[keep], x[keep], seed[keep]
    x, y = x * step, y * step
    samples = np.lib.stride_tricks.sliding_window_view(np.where(valid, disparity, 0), (TILE, TILE))[
        y, x
    ]
    d = seed[:, None, None]
    agree = np.abs(samples - d) <= np.maximum(1.5, 0.04 * d)
    counts = agree.sum(axis=(1, 2))
    core = agree[:, half - 2 : half + 2, half - 2 : half + 2]
    indices = np.flatnonzero((counts >= 0.60 * TILE**2) & (core.sum(axis=(1, 2)) >= 12))
    # Stronger support can break a tie within a couple of disparity pixels.
    order = np.argsort(-(seed[indices] + counts[indices] / 50))
    candidates = []
    for i in indices[order[:18]]:
        u, v = int(x[i]), int(y[i])
        if not _textured(a, masks[0], u, v):
            continue
        median = float(np.median(samples[i][agree[i]]))
        if median > minimum and round(scale / median) < 500:
            candidates.append((u, v, median))
    return _verify_tiles(
        a, b, candidates, masks[1], scale, radius, same_row=True, require_contrast=True
    )


def _verify_tiles(
    a, b, candidates, mask, scale, radius, offset=0.0, *, same_row=False, require_contrast=False
):
    minimum = 0.85 if same_row else 0.75
    for u, v, d in candidates:
        match = _match(a, b, u, v, TILE, radius, minimum, 0.08, same_row=same_row)
        if match is None or abs(match[1] - v) > 1 or abs(u + offset - match[0] - d) > 1.5:
            continue
        other, row = match
        if not _textured(b, mask, other, row):
            continue
        if require_contrast:
            # Reject weak correlated noise even if SGBM found a plateau.
            patches = a[v : v + TILE, u : u + TILE], b[row : row + TILE, other : other + TILE]
            if any(cv2.meanStdDev(p)[1][0, 0] < 8 for p in patches):
                continue
        reverse = _match(b, a, other, row, TILE, radius, minimum, 0.08, same_row=same_row)
        if reverse is None or abs(reverse[0] - u) > 1 or abs(reverse[1] - v) > 1:
            continue
        if same_row and abs(reverse[0] - other - d) > 1.5:
            continue
        return Surface(round(scale / d), u + TILE // 2, v + TILE // 2)
    return None


def _match(a, b, x0, y0, width, radius, minimum, margin, *, same_row=False):
    """Find an unambiguous match in either direction, including adjacent rows."""
    patch = a[y0 : y0 + TILE, x0 : x0 + width]
    left, top = max(0, x0 - radius), max(0, y0 - 3)
    window = b[top : y0 + TILE + 3, left : x0 + width + radius]
    scores = cv2.matchTemplate(window, patch, cv2.TM_CCOEFF_NORMED)
    if same_row:
        # Compare distinct disparities across every allowed epipolar row (±1).
        # A distinctly better off-row match suggests bad vertical alignment.
        center = y0 - top
        _, best, _, (u, _) = cv2.minMaxLoc(scores[center : center + 1])
        if scores.max() > best + 0.025:
            return None
        scores = scores[max(0, center - 1) : center + 2]
        v = min(center, 1)
        top = y0 - v
    else:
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

    def observe(self, narrow: np.ndarray, wide: np.ndarray, *, tracker=None) -> Surface | None:
        images = []
        for image, maps in zip((narrow, wide), self.maps):
            if image.shape != self.size[::-1] or image.dtype != np.uint8:
                raise SensorError("Frame does not match calibrated camera resolution")
            images.append(cv2.remap(image, *maps, cv2.INTER_LINEAR))
        # A Gaussian kernel spans most of a narrow pole and mixes its texture
        # with the background. Denoise for SGBM and broad tiles, but verify
        # upright strips on the rectified samples before that blur.
        lifted = lift_shadows(*images, self.masks)
        rectified = lifted or images
        a, b = (cv2.GaussianBlur(im, (3, 3), 0.8) for im in rectified)
        # SGBM leaves a full search-width margin even when a smaller disparity
        # has valid coverage. Shift that margin outside the grid. Padding is
        # discarded before verification, which only samples the original pair.
        left = [cv2.copyMakeBorder(im, 0, 0, self.count, 0, cv2.BORDER_CONSTANT) for im in (a, b)]
        right = [cv2.copyMakeBorder(im, 0, 0, 0, self.count, cv2.BORDER_CONSTANT) for im in (b, a)]
        # SGBM's signed disparity values have four fractional bits.
        disparity = self.forward.compute(*left)[:, self.count :].astype(np.float32) / 16
        reverse = self.reverse.compute(*right)[:, : -self.count].astype(np.float32) / 16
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
        # Fine texture can disappear in the blur. Require the same contrast
        # and correlation thresholds, and verify on the unblurred pair.
        raw = cv2.remap(rectified[1], target, self.y, cv2.INTER_LINEAR)
        broad = valid & (_similar(a, aligned) | _similar(rectified[0], raw))
        result = _surface(
            *rectified, disparity, broad, self.masks, self.scale, self.count, dim=lifted is not None
        )
        # Preserve a supported broad result unless a distinctly closer strip wins.
        limit = self.scale / result.depth_mm + 1 if result else 0
        strip = _vertical_surface(
            *rectified, disparity, valid, self.masks, self.scale, self.count, limit
        )
        result = strip or result
        edge = _edge_surface(
            *rectified, disparity, valid, self.masks, self.scale, self.count, result
        )
        result = edge or result
        if tracker is not None:
            support = "edge" if edge else "strip" if strip else "tile"
            result = tracker.select(
                result,
                *rectified,
                disparity,
                valid,
                self.masks,
                self.scale,
                self.count,
                support=support if result else None,
            )
        if result is not None and self.flip:
            result = Surface(result.depth_mm, a.shape[1] - result.x, result.y)
        return result
