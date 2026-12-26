"""Per-unit checkerboard calibration of the *shared central view* only."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .depth import SensorError

BOARD = (9, 6)  # internal corners, not squares
MIN_VIEWS = 16
HOLDOUT = np.arange(MIN_VIEWS) % 4 == 3
OUTPUT = (400, 240)
# Starting estimates only, from openpilot/common/transformations/camera.py.
# The actual stream dimensions select the profile, never the product name.
FOCALS = {(1928, 1208): (2648.0, 567.0), (1344, 760): (1141.5, 425.25)}
POINTS = BOARD[0] * BOARD[1]


def _matrix(size, focal):
    return np.array([[focal, 0, size[0] / 2], [0, focal, size[1] / 2], [0, 0, 1]])


def _corners(image, wide):
    """Search at reduced cost, then locate each corner on original luma."""
    h, w = image.shape
    if wide:
        # The narrow camera cannot see the highly curved periphery of the fisheye.
        dx, dy = w // 4, h // 4
        search = image[dy:-dy, dx:-dx]
        scale = 1
    else:
        dx = dy = 0
        search = cv2.resize(image, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        scale = 2
    flags = cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_FAST_CHECK
    found, points = cv2.findChessboardCorners(search, BOARD, flags)
    if not found:
        return None
    points = points.reshape(-1, 2) * scale + np.float32([dx, dy])
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 25, 0.01)
    return cv2.cornerSubPix(image, points, (3, 3) if wide else (7, 7), (-1, -1), criteria)


def _maps(size, lens, rotation, projection, observations):
    """Use only the convex hull covered by actual calibration observations."""
    pts = cv2.undistortPoints(observations.reshape(-1, 2), *lens, R=rotation, P=projection)
    if not np.isfinite(pts).all() or np.max(np.abs(pts)) > 2 * OUTPUT[0]:
        raise SensorError("Unstable rectification")
    mask = np.zeros(OUTPUT[::-1], np.uint8)
    cv2.fillConvexPoly(mask, np.int32(cv2.convexHull(pts)), 1)
    x, y = cv2.initUndistortRectifyMap(*lens, rotation, projection, OUTPUT, cv2.CV_32FC1)
    valid = (mask > 0) & (x >= 0) & (x < size[0] - 1) & (y >= 0) & (y < size[1] - 1)
    x[~valid] = y[~valid] = -1
    return x, y


def _checksum(payload):
    # Detect accidental edits, especially to the target scale.
    return hashlib.sha256(json.dumps(payload, allow_nan=False, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class Calibration:
    unit: str
    square_mm: float
    size: tuple[int, int]
    views: np.ndarray
    lenses: tuple
    rotations: tuple
    fx_px: float
    baseline_mm: float

    def rectification(self):
        projection = _matrix(OUTPUT, self.fx_px)
        maps = [
            _maps(self.size, lens, rotation, projection, self.views[~HOLDOUT, i])
            for i, (lens, rotation) in enumerate(zip(self.lenses, self.rotations))
        ]
        common = (maps[0][0] >= 0) & (maps[1][0] >= 0)
        if common.mean() < 0.25 or not common[OUTPUT[1] // 2, OUTPUT[0] // 2]:
            raise SensorError("Too little calibrated overlap. Cover more of the narrow view")
        return maps[0], maps[1], self.fx_px, self.baseline_mm

    def save(self, path: Path):
        # Persist observations, never frames or editable distance coefficients.
        payload = {
            "version": 1,
            "unit": self.unit,
            "square_mm": self.square_mm,
            "size": self.size,
            "views": self.views.tolist(),
        }
        payload["sha256"] = _checksum(payload)
        with path.open("x", encoding="utf-8") as out:
            json.dump(payload, out, allow_nan=False)

    @classmethod
    def load(cls, path: Path, unit: str) -> Calibration:
        """Re-fit and repeat the quality checks, including the withheld views."""
        try:
            with path.open("rb") as source:
                raw = source.read(200_001)
            if len(raw) > 200_000:
                raise SensorError("Oversized calibration file")
            saved = json.loads(raw)
            if not isinstance(saved, dict) or saved.pop("sha256") != _checksum(saved):
                raise SensorError("Calibration file damaged")
            if saved["version"] != 1 or saved["unit"] != unit:
                raise SensorError("Expected a current calibration for this unit")
            fit = Calibrator(saved["square_mm"])
            fit.size = tuple(saved["size"])
            views = np.asarray(saved["views"])
            if (
                any(type(dim) is not int for dim in fit.size)
                or fit.size not in FOCALS
                or views.shape != (MIN_VIEWS, 2, POINTS, 2)
                or views.dtype.kind not in "fiu"
                or not ((views >= 0) & (views < fit.size)).all()
            ):
                raise SensorError("Invalid calibration measurements")
            fit.views = list(views.astype(np.float32))
            return fit.solve(unit)
        except (TypeError, ValueError, KeyError, OverflowError, RecursionError) as exc:
            raise SensorError("Invalid calibration file") from exc


class Calibrator:
    def __init__(self, square_mm: float):
        if type(square_mm) not in (float, int) or not 10 <= square_mm <= 100:
            raise SensorError("Measure a checkerboard square in mm (10 to 100)")
        self.square_mm = float(square_mm)
        self.size = None
        self.views = []

    @property
    def count(self):
        return len(self.views)

    def add(self, narrow, wide) -> bool:
        size = narrow.shape[::-1]
        if (
            size not in FOCALS
            or wide.shape != narrow.shape
            or self.size not in (None, size)
            or narrow.dtype != np.uint8
            or wide.dtype != np.uint8
        ):
            raise SensorError("Expected matching, supported full-size luma streams")
        self.size = size
        if self.count >= MIN_VIEWS:
            return False
        a = _corners(narrow, False)
        if a is None:
            return False
        b = _corners(wide, True)
        if b is None:
            return False
        if np.dot(a[-1] - a[0], b[-1] - b[0]) < 0:
            b = b[::-1]
        for corners, minimum in [(a, 16), (b, 7)]:
            grid = corners.reshape(*BOARD[::-1], 2)
            for axis in (0, 1):
                if np.linalg.norm(np.diff(grid, axis=axis), axis=2).min() < minimum:
                    return False
        for old in self.views:
            if (
                min(np.mean((a - prev) ** 2) for prev in (old[0], old[0, ::-1]))
                < (0.024 * size[0]) ** 2
            ):
                return False
        self.views.append(np.stack((a, b)))
        return True

    def solve(self, unit: str) -> Calibration:
        if not isinstance(unit, str) or not unit.strip() or self.count != MIN_VIEWS:
            raise SensorError(f"Need a unit ID and {MIN_VIEWS} distinct checkerboard poses")
        try:
            result = self._fit(unit)
            result.rectification()  # Verify usable overlap before saving.
            return result
        except cv2.error as exc:
            raise SensorError("Stereo fit failed. Retake the checkerboard views") from exc

    def _fit(self, unit):
        views = np.stack(self.views)
        board = np.zeros((POINTS, 3), np.float32)
        board[:, :2] = np.mgrid[: BOARD[0], : BOARD[1]].T.reshape(-1, 2) * self.square_mm
        train = views[~HOLDOUT]
        fn, fw = FOCALS[self.size]
        # Fit central radial distortion separately for each lens. A full-frame
        # pinhole approximation of the fisheye would be invalid near the edges.
        flags = (
            cv2.CALIB_USE_INTRINSIC_GUESS
            | cv2.CALIB_FIX_ASPECT_RATIO
            | cv2.CALIB_ZERO_TANGENT_DIST
            | cv2.CALIB_FIX_K3
            | cv2.CALIB_USE_QR
        )
        objects = [board] * len(train)
        narrow, wide = list(train[:, 0]), list(train[:, 1])

        # Seed the joint solve with single-camera fits. Starting the two-lens
        # optimization at zero distortion can bias the baseline badly.
        def intrinsics(points, focal):
            _, k, d, _, _ = cv2.calibrateCamera(
                objects, points, self.size, _matrix(self.size, focal), None, flags=flags
            )
            return k, d

        rms, kn, dn, kw, dw, rotation, t, _, _ = cv2.stereoCalibrate(
            objects,
            narrow,
            wide,
            *intrinsics(narrow, fn),
            *intrinsics(wide, fw),
            self.size,
            flags=flags,
        )
        if not 0 <= rms <= 1.0 or not np.trace(rotation) > 2.95:
            raise SensorError("Poor stereo fit. Check lighting, alignment and board flatness")
        lenses = ((kn, dn), (kw, dw))
        for (k, d), f in zip(lenses, (fn, fw)):
            if (
                not 0.7 * f < k[0, 0] < 1.3 * f
                or not (np.abs(k[:2, 2] / self.size - 0.5) < 0.08).all()
                or not np.max(np.abs(d)) < 2
            ):
                raise SensorError("Implausible camera intrinsics")
        # OpenCV transforms narrow-frame points to wide via R @ X + t.
        # Align output +x with the baseline, preserving image left/right even
        # when the wide camera is physically on the left of the narrow one.
        center = -rotation.T @ t.ravel()
        baseline = float(np.copysign(np.linalg.norm(center), center[0]))
        if not 10 <= abs(baseline) <= 150 or abs(center[0]) < 0.97 * abs(baseline):
            raise SensorError("Expected a near-horizontal camera baseline in mm")
        x = center / baseline
        y = np.cross([0, 0, 1], x)
        y /= np.linalg.norm(y)
        rect = np.stack([x, y, np.cross(x, y)])
        rotations = (rect, rect @ rotation.T)
        focal = float(kn[0, 0] * OUTPUT[0] / self.size[0])
        result = Calibration(
            unit, self.square_mm, self.size, views, lenses, rotations, focal, baseline
        )
        _check_poses(result, board)
        return result


def _check_poses(calibration, board):
    """Cross-check stereo disparities against a single-camera known-size board."""
    normals = []
    projection = _matrix(OUTPUT, calibration.fx_px)
    for index, (a, b) in enumerate(calibration.views):
        ok, r, t = cv2.solvePnP(board, a, *calibration.lenses[0])
        if not ok:
            raise SensorError("Unresolved checkerboard pose")
        rotation = cv2.Rodrigues(r)[0]
        if not HOLDOUT[index]:
            normals.append(rotation[:2, 2])
            continue
        depth = (calibration.rotations[0] @ (rotation @ board.T + t))[2]
        if not (depth > 0).all():
            raise SensorError("Expected a board in front of the cameras")
        pa, pb = [
            cv2.undistortPoints(points, *lens, R=rect, P=projection).reshape(-1, 2)
            for points, lens, rect in zip((a, b), calibration.lenses, calibration.rotations)
        ]
        disparity = pa[:, 0] - pb[:, 0]
        expected = calibration.fx_px * calibration.baseline_mm / depth
        if (
            not np.percentile(np.abs(pa[:, 1] - pb[:, 1]), 95) < 1
            or not np.percentile(np.abs(disparity - expected), 95) < 1.5
            or not abs(np.median(disparity / expected) - 1) < 0.06
        ):
            raise SensorError("Held-out checkerboard validation failed. Retake the views")
    if not (np.ptp(normals, axis=0) > 0.25).all():
        raise SensorError("Use a wider variety of checkerboard tilts about both axes")
