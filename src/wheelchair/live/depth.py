"""Project rectified depth samples into the chair's forward corridor.

All distances here are millimetres. These are test fixtures for a stationary
bench, not braking distances or claims of coverage.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

import numpy as np

from wheelchair.wheelchairs.profiles import PROFILES

CHAIRS = ("navigator_pro", "pw_999ul")
WIDTH, HEIGHT = 160, 100
LIMIT_S = 0.35
WARN_MM, URGENT_MM = 1500, 550
SIDE_MARGIN_MM = 100


@dataclass(frozen=True)
class Mount:
    chair: str
    width_mm: int
    height_mm: int
    setback_mm: int
    right_mm: int
    pitch_down_deg: float

    def __post_init__(self):
        if self.chair not in CHAIRS:
            raise ValueError("Choose navigator_pro or pw_999ul")
        for field in fields(self)[1:]:
            value = getattr(self, field.name)
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"Enter a measured number for {field.name}")
        if not (
            PROFILES[self.chair].width * 1000 <= self.width_mm <= 1200
            and 300 <= self.height_mm <= 1500
            and 0 <= self.setback_mm <= 1000
            and abs(self.right_mm) <= self.width_mm / 2
            and 0 <= self.pitch_down_deg <= 40
        ):
            raise ValueError("Check mount geometry, units and minimum published chair width")


@dataclass(frozen=True)
class Frame:
    sequence: int
    timestamp: float  # On the source's monotonic clock
    intrinsics: tuple[float, float, float, float]  # fx, fy, cx, cy on the sampled grid
    depth: np.ndarray  # uint16, axial depth in mm, zero when unknown


@dataclass(frozen=True)
class Obstacle:
    side: str
    clearance_mm: int

    @property
    def cue(self) -> str:
        if self.clearance_mm <= URGENT_MM:
            return "blocked"
        return {"left": "nearLeft", "right": "nearRight", "ahead": "ahead"}[self.side]


class SensorError(Exception):
    """No further observations may be used until a fresh session starts."""


def supported_pixels(depth, valid):
    """Require a small contiguous surface at similar depth, ignoring single speckles."""
    padded = np.pad(np.where(valid, depth, 0), 1)
    count = np.zeros(depth.shape, dtype=np.uint8)
    for v in range(3):
        for u in range(3):
            other = padded[v : v + HEIGHT, u : u + WIDTH]
            count += (other > 0) & (np.abs(other - depth) <= 75)
    return valid & (count >= 5)


class Detector:
    def __init__(self, mount: Mount):
        self.mount = mount
        angle = math.radians(mount.pitch_down_deg)
        self.cos, self.sin = math.cos(angle), math.sin(angle)
        self.previous: Frame | None = None
        self.changed = 0.0

    def _check(self, frame: Frame):
        if (
            frame.depth.shape != (HEIGHT, WIDTH)
            or frame.depth.dtype != np.uint16
            or not math.isfinite(frame.timestamp)
            or frame.timestamp < 0
            or frame.sequence < 0
        ):
            raise SensorError("Invalid depth frame")
        fx, fy, cx, cy = frame.intrinsics
        if not (60 <= fx <= 260 and 60 <= fy <= 260 and 48 <= cx <= 112 and 30 <= cy <= 70):
            raise SensorError("Missing or implausible camera calibration")
        prev = self.previous
        if prev is not None:
            if frame.intrinsics != prev.intrinsics:
                raise SensorError("Depth calibration changed during the session")
            if (
                frame.sequence <= prev.sequence
                or not 0 < frame.timestamp - prev.timestamp <= LIMIT_S
            ):
                raise SensorError("Stale, missing or out-of-order camera data")
        if prev is None or not np.array_equal(prev.depth, frame.depth):
            self.changed = frame.timestamp
        elif frame.timestamp - self.changed >= 1:
            raise SensorError("Frozen depth image")
        self.previous = frame

    def detect(self, frame: Frame) -> Obstacle | None:
        self._check(frame)
        m = self.mount
        fx, fy, cx, cy = frame.intrinsics
        u = (np.arange(WIDTH, dtype=np.float32) - cx) / fx
        v = (np.arange(HEIGHT, dtype=np.float32)[:, None] - cy) / fy
        z = frame.depth.astype(np.float32)
        supported = supported_pixels(z, (z >= 200) & (z <= 12000))

        # Check three central viewing sectors separately. Unmeasured pixels never
        # represent free space. This cannot establish coverage of the whole chair.
        for sector in np.split(supported[25:85, 32:128], 3, axis=1):
            if sector.mean() < 0.15:
                raise SensorError("Insufficient stereo returns in a forward sector")

        # Optical +y points down. Pitch rotates both height and forward clearance.
        x = z * u + m.right_mm
        height = m.height_mm - z * (self.sin + self.cos * v)
        forward = z * (self.cos - self.sin * v) - m.setback_mm
        mask = (
            supported
            & (height >= 60)
            & (height <= 1800)
            & (np.abs(x) <= m.width_mm / 2 + SIDE_MARGIN_MM)
            & (forward <= WARN_MM)
        )
        if not mask.any():
            return None  # No warning observed. Never announce that the path is clear.

        # Group the closest surface. A broad wall spanning the centre is "ahead".
        nearest = float(forward[mask].min())
        xs = x[mask & (forward <= nearest + 50)]
        side = "ahead"
        if xs.max() < -m.width_mm / 4:
            side = "left"
        elif xs.min() > m.width_mm / 4:
            side = "right"
        return Obstacle(side, max(0, math.floor(nearest)))
