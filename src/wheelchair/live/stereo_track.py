"""Reacquire a nearby patch on the current pair before switching to the background."""

from __future__ import annotations

import cv2
import numpy as np

from .depth import SensorError
from .stereo_depth import TILE, StereoDepth, Surface, _textured, _verify_tiles

# This is a limit on associating patches, never a grace period for a measurement.
MAX_STEP_NS = 120_000_000
SEARCH = 24
HALF = TILE // 2


def _follow(template, image, x, y):
    """Local template search. Reject repeated texture and ambiguous motion."""
    left, top = max(0, x - SEARCH), max(0, y - SEARCH)
    window = image[top : y + TILE + SEARCH, left : x + TILE + SEARCH]
    scores = cv2.matchTemplate(window, template, cv2.TM_CCOEFF_NORMED)
    _, best, _, (u, v) = cv2.minMaxLoc(scores)
    if best < 0.78:
        return None
    scores[max(0, v - 2) : v + 3, max(0, u - 2) : u + 3] = -1
    if scores.max() > best - 0.04:
        return None
    return left + u, top + v


class StereoTracker:
    """Track a single verified foreground surface in internal rectified coordinates.

    Only a small appearance template survives a frame. Every range, including
    a reacquired one, comes from the current stereo pair. No depth extrapolation.
    """

    def __init__(self, matcher: StereoDepth):
        self.matcher = matcher
        self.reset()

    def reset(self):
        self.previous = None
        self.support = None
        self.stamp = None

    def observe(self, a, b, *, stamp):
        if self.stamp is not None:
            if stamp <= self.stamp:
                self.reset()
                raise SensorError("Out-of-order stereo tracking input")
            if stamp - self.stamp > MAX_STEP_NS:
                self.reset()
        self.stamp = stamp
        self.support = None
        try:
            result = self.matcher.observe(a, b, tracker=self)
        except Exception:
            self.reset()
            raise
        if result is None:
            self.previous = None
        return result

    def select(self, result, a, b, disparity, valid, masks, scale, count, *, support):
        # A previous background patch can remain visible behind a missed
        # foreground surface. Never let it refill a gap in the normal search.
        # A rechecked range may still shorten a verified current reading.
        if self.previous is not None:
            template, old = self.previous
            if (result is None and old.depth_mm < 500) or (
                result is not None and result.depth_mm > old.depth_mm
            ):
                candidate = _reacquire(template, old, a, b, disparity, valid, masks, scale, count)
                if candidate and candidate.depth_mm < (result.depth_mm if result else 500):
                    result, support = candidate, "track"
        self.previous = None
        self.support = support
        if result is not None and support != "strip":
            x, y = result.x - HALF, result.y - HALF
            h, w = a.shape
            if 0 <= x <= w - TILE and 0 <= y <= h - TILE and _textured(a, masks[0], x, y):
                self.previous = a[y : y + TILE, x : x + TILE].copy(), result
        return result


def _reacquire(template, old: Surface, a, b, disparity, valid, masks, scale, count):
    location = _follow(template, a, old.x - HALF, old.y - HALF)
    if location is None:
        return None
    x, y = location
    if not _textured(a, masks[0], x, y):
        return None
    region = np.s_[y : y + TILE, x : x + TILE]
    values = disparity[region]
    usable = valid[region]
    if np.count_nonzero(usable) < 0.60 * TILE**2:
        return None
    median = float(np.median(values[usable]))
    consistent = usable & (np.abs(values - median) <= max(1.0, 0.06 * median))
    center = slice(HALF - 2, HALF + 2)
    if np.count_nonzero(consistent) < 0.55 * TILE**2 or consistent[center, center].sum() < 12:
        return None
    d = float(np.median(values[consistent]))
    if abs(scale / d - old.depth_mm) > old.depth_mm * 0.15:
        return None
    # The temporal association proposes only a location. Re-search the full
    # disparity interval in both directions, including competing off-row peaks.
    return _verify_tiles(
        a, b, [(x, y, d)], masks[1], scale, count, same_row=True, require_contrast=True
    )
