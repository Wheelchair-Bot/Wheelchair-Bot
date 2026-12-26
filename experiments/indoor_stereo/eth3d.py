"""Read ETH3D stereo PNGs and register independent depth for offline scoring only."""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from decimal import Decimal
from zipfile import ZipFile

import cv2
import numpy as np

from wheelchair.live.native import FRAME_LIMIT_NS
from wheelchair.live.stereo import NS
from wheelchair.live.stereo_cal import OUTPUT
from wheelchair.live.stereo_depth import TILE

# Same projection for all scenes. 340 * 90 mm / 250 mm < 125 usable disparities.
FOCAL = 340.0


def _intrinsics(data):
    fx, fy, cx, cy = np.fromstring(data, sep=" ")
    return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1]])


class Rig:
    def __init__(self, first, second, transform, shapes):
        # ETH3D provides camera 2 -> 1. OpenCV expects the inverse.
        rotation = transform[:, :3].T
        translation = -rotation @ transform[:, 3]
        self.size = tuple(map(min, *[s[::-1] for s in shapes]))
        r1, r2, _, p2, *_ = cv2.stereoRectify(
            first,
            None,
            second,
            None,
            self.size,
            rotation,
            translation,
            flags=cv2.CALIB_ZERO_DISPARITY,
        )
        self.baseline = -1000 * float(p2[0, 3] / p2[0, 0])
        if not -91 < self.baseline < -88:
            raise ValueError("Unexpected ETH3D rig or camera order")
        width, height = OUTPUT
        k = np.array([[FOCAL, 0, (width - 1) / 2], [0, FOCAL, (height - 1) / 2], [0, 0, 1]])
        self.maps = [
            cv2.initUndistortRectifyMap(a, None, b, k, OUTPUT, cv2.CV_32FC1)
            for a, b in ((first, r1), (second, r2))
        ]
        self.y, self.x = np.indices(OUTPUT[::-1], dtype=np.float32)
        # At each rectified ray with axial Z=1, find the unrectified axial Z.
        z = (r1.T @ np.linalg.inv(k))[2]
        self.z_factor = 1 / (z[0] * self.x + z[1] * self.y + z[2])
        self.to_grid = k @ r1 @ np.linalg.inv(first)
        self.valid = [
            (x >= 0) & (x < self.size[0] - 1) & (y >= 0) & (y < self.size[1] - 1)
            for x, y in self.maps
        ]

    def rectification(self):
        return self.maps[0], self.maps[1], FOCAL, self.baseline

    def crop(self, image):
        return image[: self.size[1], : self.size[0]]

    def reference(self, depth):
        """Axial mm for the first rectified view, with zero denoting missing IR."""
        if depth.dtype != np.uint16:
            raise ValueError("Expected uint16 IR depth")
        raw = cv2.remap(self.crop(depth), *self.maps[0], cv2.INTER_NEAREST)
        return np.where(self.valid[0], raw * 0.2 * self.z_factor, 0).astype(np.float32)

    def shared(self, z):
        """Geometric overlap at measured depth. Does not assume matchability."""
        other = self.x - FOCAL * self.baseline / np.maximum(z, 1)
        return (z > 0) & (
            cv2.remap(self.valid[1].astype(np.uint8), other, self.y, cv2.INTER_NEAREST) != 0
        )


def nearest(z, shared):
    """Nearest coherent tile in geometric overlap, including out-of-range surfaces."""
    h, w = z.shape
    values = np.where(shared, z, 0).reshape(h // TILE, TILE, w // TILE, TILE)
    values = values.transpose(0, 2, 1, 3).reshape(-1, TILE**2)
    # Missing samples sort first. Use a median of valid samples only.
    counts = np.count_nonzero(values, axis=1)
    indices = np.flatnonzero(counts >= 0.75 * TILE**2)
    if not len(indices):
        return None, None, None
    samples = values[indices]
    sorted_values = np.sort(samples, axis=1)
    n = TILE**2 - counts[indices] // 2 - 1
    rows = np.arange(len(indices))
    medians = (sorted_values[rows, n] + sorted_values[rows, n + 1 - counts[indices] % 2]) / 2
    agree = np.abs(samples - medians[:, None]) <= 0.06 * medians[:, None]
    eligible = np.flatnonzero(agree.sum(axis=1) >= 0.75 * TILE**2)
    if not len(eligible):
        return None, None, None
    i = eligible[np.argmin(medians[eligible])]
    y, x = divmod(int(indices[i]), w // TILE)
    return round(float(medians[i])), x * TILE + TILE // 2, y * TILE + TILE // 2


def patch(z, surface):
    if surface is None:
        return None
    x, y = surface.x, surface.y
    window = z[y - 1 : y + 2, x - 1 : x + 2]
    values = window[window > 0]
    if len(values) < 7:
        return None
    m = float(np.median(values))
    return round(m) if np.count_nonzero(np.abs(values - m) <= 0.06 * m) >= 7 else None


def _image(source, path, color=False):
    data = np.frombuffer(source.read(path), np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR if color else cv2.IMREAD_UNCHANGED)
    if image is None:
        raise ValueError(path)
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if color else image


@contextmanager
def sequence(folder, name):
    with ExitStack() as stack:
        rgb, rgb2, ir = [
            stack.enter_context(ZipFile(folder / f"{name}_{suffix}.zip"))
            for suffix in ("mono", "stereo", "rgbd")
        ]

        def listing(source, kind):
            lines = source.read(f"{name}/{kind}.txt").decode().splitlines()
            return [
                (int(Decimal(t) * NS), p)
                for t, p in (
                    line.split() for line in lines if line.strip() and not line.startswith("#")
                )
            ]

        rows = listing(rgb, "rgb")
        depths = listing(ir, "depth")
        if [(t, p.replace("rgb/", "depth/")) for t, p in rows] != depths:
            raise ValueError("Depth timestamps do not exactly match")
        times = [t for t, _ in rows]
        if not all(0 < dt <= FRAME_LIMIT_NS for dt in np.diff(times)):
            raise ValueError("Non-monotonic timestamps or gap")

        def pair(i):
            path = name + "/" + rows[i][1]
            return _image(rgb, path, True), _image(rgb2, path.replace("/rgb/", "/rgb2/"), True)

        shapes = [image.shape for image in pair(0)]
        rig = Rig(
            _intrinsics(rgb.read(name + "/calibration.txt")),
            _intrinsics(rgb2.read(name + "/calibration2.txt")),
            np.fromstring(rgb2.read(name + "/extrinsics_1_2.txt"), sep=" ").reshape(3, 4),
            shapes,
        )

        def frames():
            previous = None
            for i, (stamp, _) in enumerate(rows):
                images = pair(i)
                if [x.shape for x in images] != shapes:
                    raise ValueError("Image dimensions changed")
                if previous and any(np.array_equal(a, b) for a, b in zip(images, previous)):
                    raise ValueError("Frozen frame")
                if np.array_equal(*map(rig.crop, images)):
                    raise ValueError("Duplicate cameras")
                previous = images
                yield stamp, images

        def reference(i):
            image = _image(ir, name + "/" + depths[i][1])
            if image.shape != shapes[0]:
                raise ValueError("Depth is not registered")
            return image

        yield times, rig, frames(), reference
