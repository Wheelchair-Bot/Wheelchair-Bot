"""Verify small foreground surfaces in the dim fringes of a rectified stereo pair."""

from __future__ import annotations

import cv2
import numpy as np

SIZE = 14
HALF = SIZE // 2


def edge_candidates(disparity, valid, minimum, *, size, maximum=None):
    """Propose supported, close patches in either view on the rectified grid.

    In positive-disparity coordinates the accessible edges are the right
    of the first view and the left of the second. Neither a shifted search
    border nor a padded pixel counts. The small, lower-contrast tiles need
    denser support, tighter disparity agreement and a stronger central core.
    """
    small = size == SIZE
    half, step = size // 2, size // 4
    width = disparity.shape[1]
    margin = width // 5
    region = np.s_[half : 1 - half : step, half : 1 - half : step]
    cols = np.arange(half, width - half + 1, step)
    centers = disparity[region]
    side = (cols > width - margin) | (cols - centers < margin)
    eligible = valid[region] & side & (centers > minimum)
    if maximum is not None:
        eligible &= centers <= maximum
    y, x = np.nonzero(eligible)
    if not len(x):
        return

    # Bound work even for a scene densely covered by near texture.
    seed = centers[y, x]
    limit = 384 if small else 512
    if small or len(seed) > limit:
        keep = np.argsort(-seed)[:limit]
        y, x, seed = y[keep], x[keep], seed[keep]
    x, y = x * step, y * step
    samples = np.lib.stride_tricks.sliding_window_view(np.where(valid, disparity, 0), (size, size))[
        y, x
    ]
    d = seed[:, None, None]
    tol = np.maximum(1, 0.035 * d) if small else np.maximum(1.5, 0.04 * d)
    agree = np.abs(samples - d) <= tol
    counts = agree.sum(axis=(1, 2))
    core = agree[:, half - 2 : half + 2, half - 2 : half + 2]
    min_fraction, min_core = (0.80, 13) if small else (0.60, 12)
    indices = np.flatnonzero(
        (counts >= min_fraction * size**2) & (core.sum(axis=(1, 2)) >= min_core)
    )
    order = np.argsort(-(seed[indices] + counts[indices] / (25 if small else 50)))
    for i in indices[order[: 24 if small else 18]]:
        median = float(np.median(samples[i][agree[i]]))
        if median > minimum and (maximum is None or median <= maximum):
            yield int(x[i]), int(y[i]), median


def _patch(image, mask, x, y):
    region = np.s_[y : y + SIZE, x : x + SIZE]
    if not mask[region].all():
        return None
    tile = image[region]
    # Low-contrast texture is usable if it is distributed across the tile.
    if cv2.meanStdDev(tile)[1][0, 0] < 5:
        return None
    for view in (tile, tile.T):
        gradients = cv2.absdiff(view[:-1], view[1:]) >= 4
        if np.count_nonzero(gradients.sum(axis=1) >= 2) < 3:
            return None
    return tile


def _locate(patch, image, x, y, radius):
    left, top = max(0, x - radius), max(0, y - 2)
    window = image[top : y + SIZE + 2, left : x + SIZE + radius]
    scores = cv2.matchTemplate(window, patch, cv2.TM_CCOEFF_NORMED)
    row = y - top
    _, best, _, (dx, _) = cv2.minMaxLoc(scores[row : row + 1])
    if best < 0.87 or scores.max() > best + 0.02:
        return None
    # Ignore neighboring samples of the same peak. A competing horizontal
    # displacement anywhere in the search makes the depth ambiguous.
    scores[:, max(0, dx - 2) : dx + 3] = -1
    if scores.max() >= best - 0.08:
        return None
    return left + dx


def recover(a, b, disparity, valid, masks, scale, radius, current):
    """Propose from dense stereo, then require reciprocal same-row evidence."""
    from .stereo_depth import MIN_DISPARITY, MIN_MM, Surface

    if max(cv2.mean(im, mask=mask)[0] for im, mask in zip((a, b), masks)) > 90:
        return None
    min_shift = max(MIN_DISPARITY, scale / 500, scale / current.depth_mm + 1 if current else 0)
    max_shift = min(radius - 3, scale / MIN_MM)
    for u, v, median in edge_candidates(disparity, valid, min_shift, size=SIZE, maximum=max_shift):
        first = _patch(a, masks[0], u, v)
        if first is None:
            continue
        other = _locate(first, b, u, v, radius)
        if other is None:
            continue
        if abs(u - other - median) > 1.25:
            continue
        second = _patch(b, masks[1], other, v)
        if second is None or _locate(second, a, other, v, radius) != u:
            continue
        depth = round(scale / median)
        if MIN_MM <= depth < 500:
            return Surface(depth, u + HALF, v + HALF)
    return None
