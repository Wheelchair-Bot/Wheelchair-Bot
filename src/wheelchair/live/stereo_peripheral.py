"""Verify small foreground surfaces in the dim fringes of a rectified stereo pair."""

from __future__ import annotations

import cv2
import numpy as np

SIZE = 14


def edge_candidates(disparity, valid, minimum, *, size, maximum=None, dense=False, height=None):
    """Propose supported, close patches in either view on the rectified grid.

    In positive-disparity coordinates the accessible edges are the right
    of the first view and the left of the second. Neither a shifted search
    border nor a padded pixel counts. The small, lower-contrast tiles need
    denser support, tighter disparity agreement and a stronger central core.
    """
    small = dense or size == SIZE
    half, step = size // 2, 1 if dense else size // 4
    height = height or size
    mid = height // 2
    width = disparity.shape[1]
    margin = width // 5
    region = np.s_[mid : 1 - mid : step, half : 1 - half : step]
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
    samples = np.lib.stride_tricks.sliding_window_view(
        np.where(valid, disparity, 0), (height, size)
    )[y, x]
    d = seed[:, None, None]
    tol = np.maximum(1, 0.035 * d) if small else np.maximum(1.5, 0.04 * d)
    agree = np.abs(samples - d) <= tol
    counts = agree.sum(axis=(1, 2))
    core = agree[:, mid - 2 : mid + 2, half - 2 : half + 2]
    min_fraction, min_core = (0.80, 13) if small else (0.60, 12)
    if dense:
        # A shifted window must not pass mainly on the strength of an
        # adjacent, ambiguous patch. Require almost the entire center.
        min_fraction, min_core = (0.95 if min(height, size) == 8 else 0.90), 15
    indices = np.flatnonzero(
        (counts >= min_fraction * size * height) & (core.sum(axis=(1, 2)) >= min_core)
    )
    order = np.argsort(-(seed[indices] + counts[indices] / (25 if small else 50)))
    budget = 24 if small else 18
    if height != size:
        budget = 20
    for i in indices[order[:budget]]:
        median = float(np.median(samples[i][agree[i]]))
        if median > minimum and (maximum is None or median <= maximum):
            yield int(x[i]), int(y[i]), median


def _patch(image, mask, x, y, width, height, *, shadow=False):
    region = np.s_[y : y + height, x : x + width]
    if not mask[region].all():
        return None
    tile = image[region]
    # Low-contrast texture is usable if it is distributed across the tile.
    if shadow:
        # A shadow patch must retain its contrast after spatial averaging.
        if cv2.meanStdDev(cv2.GaussianBlur(tile, (3, 3), 0.8))[1][0, 0] < 2.5:
            return None
    if cv2.meanStdDev(tile)[1][0, 0] < (3 if shadow else 5):
        return None
    for view in (tile, tile.T):
        gradients = cv2.absdiff(view[:-1], view[1:]) >= (2 if shadow else 4)
        if np.count_nonzero(gradients.sum(axis=1) >= 2) < 3:
            return None
    return tile


def _locate(patch, image, x, y, radius, *, shadow=False):
    left, top = max(0, x - radius), max(0, y - 2)
    height, width = patch.shape
    window = image[top : y + height + 2, left : x + width + radius]
    scores = cv2.matchTemplate(window, patch, cv2.TM_CCOEFF_NORMED)
    row = y - top
    _, best, _, (dx, _) = cv2.minMaxLoc(scores[row : row + 1])
    if best < (0.90 if shadow else 0.87) or scores.max() > best + 0.02:
        return None
    # Ignore neighboring samples of the same peak. A competing horizontal
    # displacement anywhere in the search makes the depth ambiguous.
    scores[:, max(0, dx - 2) : dx + 3] = -1
    if scores.max() >= best - 0.08:
        return None
    return left + dx


def _verified(
    a, b, masks, radius, scale, candidates, *, offset=0.0, shadow=False, width=SIZE, height=SIZE
):
    from .stereo_depth import MIN_MM, Surface

    for u, v, median in candidates:
        if offset and not masks[0][v : v + height, u + width].all():
            continue
        first = _patch(a, masks[0], u, v, width, height, shadow=shadow)
        if first is None:
            continue
        other = _locate(first, b, u, v, radius, shadow=shadow)
        if other is None or abs(u + offset - other - median) > 1.25:
            continue
        second = _patch(b, masks[1], other, v, width, height, shadow=shadow)
        if second is None or _locate(second, a, other, v, radius, shadow=shadow) != u:
            continue
        depth = round(scale / median)
        if MIN_MM <= depth < 500:
            return Surface(depth, u + width // 2, v + height // 2)
    return None


def _unambiguous(tile, other, x, y, match, radius):
    """Check same-row correlation and reject competing peaks before sharpening."""
    left = max(x - radius, 0)
    window = other[y : y + SIZE, left : x + SIZE + radius]
    scores = cv2.matchTemplate(window, tile, cv2.TM_CCOEFF_NORMED)
    dx = match - left
    peak = scores[0, dx]
    scores[:, max(0, dx - 2) : dx + 3] = -1
    return peak >= 0.90 and peak > scores.max() + 0.02


def _sharpened(a, b, masks, radius, scale, candidates):
    """Remove a gradual illumination change only after a shadow patch qualifies."""
    from .stereo_depth import MIN_MM, Surface

    if not candidates:
        return None
    aa, bb = (cv2.addWeighted(im, 2, cv2.GaussianBlur(im, (7, 7), 1), -1, 12) for im in (a, b))
    for u, v, d in candidates:
        tile = _patch(aa, masks[0], u, v, SIZE, SIZE)
        if tile is None:
            continue
        other = _locate(tile, bb, u, v, radius)
        if other is None or abs(u - other - d) > 1.25:
            continue
        second = _patch(bb, masks[1], other, v, SIZE, SIZE)
        if second is None or _locate(second, aa, other, v, radius) != u:
            continue
        # A 7x7 filter may only draw from real, calibrated samples.
        if any(
            ix < 3
            or v < 3
            or ix + SIZE + 3 > a.shape[1]
            or v + SIZE + 3 > a.shape[0]
            or not mask[v - 3 : v + SIZE + 3, ix - 3 : ix + SIZE + 3].all()
            for ix, mask in zip((u, other), masks)
        ):
            continue
        p = _patch(a, masks[0], u, v, SIZE, SIZE, shadow=True)
        q = _patch(b, masks[1], other, v, SIZE, SIZE, shadow=True)
        if p is None or q is None:
            continue
        if not (
            _unambiguous(p, b, u, v, other, radius) and _unambiguous(q, a, other, v, u, radius)
        ):
            continue
        depth = round(scale / d)
        if MIN_MM <= depth < 500:
            return Surface(depth, u + SIZE // 2, v + SIZE // 2)
    return None


def recover(a, b, disparity, valid, masks, scale, radius, current):
    """Propose from dense stereo, then require reciprocal same-row evidence."""
    from .stereo_depth import MIN_DISPARITY, MIN_MM

    if max(cv2.mean(im, mask=mask)[0] for im, mask in zip((a, b), masks)) > 90:
        return None
    min_shift = max(MIN_DISPARITY, scale / 500, scale / current.depth_mm + 1 if current else 0)
    max_shift = min(radius - 3, scale / MIN_MM)
    if min_shift >= max_shift or not np.any(valid & (disparity > min_shift)):
        return None
    coarse = list(edge_candidates(disparity, valid, min_shift, size=SIZE, maximum=max_shift))
    result = _verified(a, b, masks, radius, scale, coarse)
    # The extra search must not jump away from an already confirmed close
    # patch. A change of location can break reacquisition on the next pair.
    if result is not None or (current is not None and current.depth_mm < 500):
        return result
    # A thin or slanted surface may support a patch between grid positions.
    # Recheck at one-pixel intervals under the same bounded candidate budget.
    dense = list(
        edge_candidates(disparity, valid, min_shift, size=SIZE, maximum=max_shift, dense=True)
    )
    result = _verified(a, b, masks, radius, scale, dense)
    if result is None:
        result = _verified(a, b, masks, radius, scale, dense, shadow=True)
    if result is not None:
        return result
    # At fractional disparities both adjacent integer samples can decorrelate.
    # Verify a midpoint of the first image, including the extra source column.
    fractional = [
        (u, v, d) for u, v, d in coarse if 0.25 <= d % 1 <= 0.75 and u + SIZE < a.shape[1]
    ]
    if fractional:
        halfway = cv2.addWeighted(a[:, :-1], 0.5, a[:, 1:], 0.5, 0)
        result = _verified(halfway, b, masks, radius, scale, fractional, offset=0.5)
        if result is not None:
            return result

    # A thin vertical or horizontal surface can be narrower than the
    # square patch. Keep a similar total support area and verify both views.
    for width, height in ((24, 8), (8, 24), (18, 10), (10, 18)):
        candidates = edge_candidates(
            disparity, valid, min_shift, size=width, height=height, maximum=max_shift, dense=True
        )
        result = _verified(
            a, b, masks, radius, scale, candidates, shadow=True, width=width, height=height
        )
        if result is not None:
            return result
    return _sharpened(a, b, masks, radius, scale, coarse + dense)
