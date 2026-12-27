"""Read synchronized forward-only VisionIPC frames without retaining shared buffers."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from .depth import SensorError
from .native import FRAME_LIMIT_NS, ROAD_STREAMS, boot_ns
from .vision import ExposureError

# Same SOF tolerance as openpilot/system/camerad/test/test_camerad.py.
MAX_SKEW_NS = 1_100_000


def unit_id() -> str:
    """Bind calibration to the same physical device, without saving its serial."""
    # Same source as openpilot.common.hardware.comma.hardware.get_serial().
    try:
        tokens = Path("/proc/cmdline").read_bytes().split()
    except OSError:
        raise SensorError("Cannot read the comma hardware identifier") from None
    serials = [t.split(b"=", 1)[1] for t in tokens if t.startswith(b"androidboot.serialno=")]
    if (
        len(serials) != 1
        or not serials[0].isalnum()
        or serials[0].lower() in {b"none", b"unknown", b"null"}
        or not serials[0].strip(b"0")
    ):
        raise SensorError("Missing or ambiguous comma hardware identifier")
    return hashlib.sha256(b"wheelchair-stereo-v1/" + serials[0]).hexdigest()


def _copy_luma(buf, sequence: int) -> np.ndarray:
    """Strip NV12 padding and copy before camerad recycles the buffer."""
    if buf.frame_id != sequence:
        raise SensorError("Stereo buffer already recycled")
    w, h, stride, uv = buf.width, buf.height, buf.stride, buf.uv_offset
    raw = memoryview(buf.data).cast("B")
    if not (
        416 <= w <= 4096
        and 240 <= h <= w
        and w % 2 == h % 2 == 0
        and w <= stride <= 8192
        and stride * h <= uv <= len(raw) - stride * (h // 2)
    ):
        raise SensorError("Invalid stereo buffer geometry")
    image = np.frombuffer(raw, np.uint8, h * stride).reshape(h, stride)[:, :w].copy()
    if buf.frame_id != sequence:
        raise SensorError("Stereo buffer changed during copy")
    return image


class _Stream:
    def __init__(self, client):
        self.client = client
        self.sequence = -1
        self.stamp = 0
        self.previous = None

    def advance(self, deadline: int) -> np.ndarray:
        """Read a fresh frame. Never reuse even one side of a previous pair."""
        while boot_ns() < deadline:
            buf = self.client.recv(100)
            if buf is None:
                continue
            sequence = self.client.frame_id
            stamp, end = self.client.timestamp_sof, self.client.timestamp_eof
            now = boot_ns()
            if not (0 < stamp <= now and stamp < end and now - stamp <= FRAME_LIMIT_NS):
                raise SensorError("Bad or expired stereo timestamps")
            if sequence <= self.sequence or stamp <= self.stamp:
                raise SensorError("Repeated or out-of-order stereo frame")
            self.sequence, self.stamp = sequence, stamp
            image = _copy_luma(buf, sequence)
            # camerad estimates EOF as SOF + sensor readout. Wait out small
            # timestamp jitter, but never deliver future-dated observations.
            delay = end - boot_ns()
            if 0 < delay <= 10_000_000:
                time.sleep(delay / 1e9)
            if end > boot_ns():
                raise SensorError("Invalid stereo end timestamp")
            if self.previous is not None:
                if image.shape != self.previous.shape:
                    raise SensorError("Stereo image dimensions changed")
                if np.array_equal(image, self.previous):
                    raise SensorError("Frozen stereo camera")
            return image
        raise SensorError("Timed out waiting for synchronized forward frames")


def _central_exposure(image: np.ndarray, margin: int) -> bool:
    h, w = image.shape
    dx, dy = w // margin, h // margin
    crop = image[dy:-dy, dx:-dx]
    sample = crop[::4, ::4]
    mean, contrast = sample.mean(), sample.std()
    if not 12 <= mean <= 230 or contrast < 6:
        return False
    # A well-lit checkerboard can have many black squares. Preserve its
    # contrast when there is also substantial detail above the dark range.
    if (
        mean >= 38
        and ((sample >= 38) & (sample <= 235)).mean() >= 0.25
        and (sample < 16).mean() <= 0.25
    ):
        return True
    # A dark room may still have a textured subject. Require usable raw
    # samples above the shadow floor instead of a mostly lit background.
    if ((sample >= 24) & (sample <= 220)).mean() < 0.10:
        return False

    if mean < 28 or (sample < 24).mean() > 0.25:
        # Averaging across a bright/dark boundary creates false gradients.
        # Check for real tonal variation *before* resizing mixed exposures.
        mids = sample[(sample > 16) & (sample < 160)]
        if mids.size < 0.10 * sample.size or mids.std() < 6:
            return False
        hist = np.bincount(mids, minlength=256)
        if np.convolve(hist, np.ones(5, dtype=int), mode="valid").max() > 0.75 * mids.size:
            return False

    # Area averaging suppresses pixel noise. Bound the influence of bright
    # lamps and ignore clipped shadows when counting gradients below.
    import cv2

    grid = cv2.resize(crop, (96, 64), interpolation=cv2.INTER_AREA).clip(16, 160)
    if grid.std() < max(6, contrast / 2):
        return False
    # A lone light against an otherwise flat wall can produce high contrast.
    # Reject if three neighboring brightness levels cover most of the view.
    hist = np.bincount(grid.ravel(), minlength=256)
    if (hist[:-2] + hist[1:-1] + hist[2:]).max() > 0.75 * grid.size:
        return False
    # Look for contrast in both directions within at least eight of the
    # central 8 x 8 tiles. One edge or a few isolated lights are insufficient.
    tiles = grid[:, 16:-16].astype(np.int16).reshape(8, 8, 8, 8)
    lit = (tiles > 16) & (tiles < 160)
    horizontal = ((np.abs(np.diff(tiles, axis=3)) >= 5) & lit[:, :, :, 1:] & lit[:, :, :, :-1]).sum(
        axis=(1, 3)
    )
    vertical = ((np.abs(np.diff(tiles, axis=1)) >= 5) & lit[:, 1:, :, :] & lit[:, :-1, :, :]).sum(
        axis=(1, 3)
    )
    detailed = (horizontal >= 2) & (vertical >= 2) & (tiles.std(axis=(1, 3)) >= 4)
    return bool(np.count_nonzero(detailed) >= 8)


def _side_detail(image: np.ndarray) -> bool:
    """Look for distributed shadow texture missed by the central exposure crop.

    A narrow pool of light can contain useful detail on either side. Check the
    native samples before averaging so a black/white boundary cannot manufacture
    midtones. This gate permits matching, never a depth reading on its own.
    """
    h, w = image.shape
    crop = image[h // 10 : h - h // 10, w // 20 : w - w // 20]
    sample = crop[::4, ::4]
    if not 8 <= sample.mean() < 70:
        return False
    mids = sample[(sample > 16) & (sample < 160)]
    if mids.size < 0.08 * sample.size or mids.std() < 6:
        return False
    if np.convolve(np.bincount(mids, minlength=256), np.ones(5), "valid").max() > 0.75 * mids.size:
        return False
    import cv2

    grid = cv2.resize(crop, (96, 64), interpolation=cv2.INTER_AREA)
    # Require scene structure that survives averaging, unlike sensor noise.
    if grid.std() < 0.5 * sample.std():
        return False
    blocks = grid.astype(np.int16).reshape(8, 8, 12, 8).transpose(0, 2, 1, 3)
    lit = (blocks > 16) & (blocks < 160)
    dx = (np.abs(np.diff(blocks, axis=3)) >= 5) & lit[..., 1:] & lit[..., :-1]
    dy = (np.abs(np.diff(blocks, axis=2)) >= 5) & lit[:, :, 1:] & lit[:, :, :-1]
    detail = (
        (dx.any(axis=3).sum(axis=2) >= 3)
        & (dy.any(axis=2).sum(axis=2) >= 3)
        & (lit.sum(axis=(2, 3)) >= 24)
        & (blocks.clip(16, 160).std(axis=(2, 3)) >= 6)
    )
    # Scattered bright pixels or one small reflection are insufficient.
    return bool(
        detail.sum() >= 6 and detail.any(axis=1).sum() >= 3 and detail.any(axis=0).sum() >= 2
    )


def _fine_contrast(sample: np.ndarray, blurred: np.ndarray) -> bool:
    """Reject isolated bright regions and noise in a dim, high-resolution view."""

    def spread(hist):
        # The middle half excludes small glare spots and clipped shadows.
        size = hist.sum()
        low, high = np.searchsorted(hist.cumsum(), [size // 4, 3 * size // 4])
        return high - low

    hist = np.bincount(blurred.ravel(), minlength=256)
    if np.convolve(hist, np.ones(5, dtype=int), "valid").max() > 0.60 * blurred.size:
        return False
    raw = np.bincount(sample.ravel(), minlength=256)
    return spread(hist) >= max(4, 0.75 * spread(raw))


def _shadow_corners(image: np.ndarray, *, fine: bool = False) -> bool:
    """Qualify small, distributed features that disappear on the coarse grid.

    Check real midtones under each corner before counting it. Resampling a
    clipped edge can otherwise produce a smooth but entirely artificial ramp.
    """
    import cv2

    h, w = image.shape
    crop = image[h // 10 : h - h // 10, w // 20 : w - w // 20]
    sample = crop[::4, ::4]
    if fine:
        # A second scale can resolve small features in broadly lit shadows.
        # Exclude mostly dark scenes and never upsample to manufacture detail.
        if crop.shape[0] < 256 or crop.shape[1] < 384 or not 10 <= sample.mean() < 38:
            return False
        if (sample <= 8).mean() > 0.20 or (sample > 235).mean() > 0.05:
            return False
        if ((sample >= 17) & (sample < 160)).mean() < 0.20:
            return False
        size, floor, minimum = (384, 256), 12, 4
    else:
        if not 6 <= sample.mean() < 70:
            return False
        mids = sample[(sample > 16) & (sample < 160)]
        if mids.size < 0.04 * sample.size or mids.std() < 6:
            return False
        if np.bincount(mids).max() > 0.6 * mids.size:
            return False
        size, floor, minimum = (192, 128), 16, 3

    grid = cv2.resize(crop, size, interpolation=cv2.INTER_AREA)
    # Unstructured shot noise loses most of its contrast under averaging.
    if fine:
        blurred = cv2.GaussianBlur(grid, (5, 5), 1)
        if blurred.std() < 0.75 * sample.std() or not _fine_contrast(sample, blurred):
            return False
    else:
        if grid.std() < 0.6 * sample.std():
            return False
        blurred = cv2.GaussianBlur(grid, (3, 3), 0.8)
    fraction = cv2.resize(cv2.inRange(crop, floor + 1, 159), size, interpolation=cv2.INTER_AREA)
    usable = cv2.erode(fraction, np.ones((3, 3), np.uint8)) >= 153
    # The smaller structure-tensor eigenvalue needs contrast along two axes.
    strength = cv2.cornerMinEigenVal(grid.astype(np.float32), 3)
    peaks = strength == cv2.dilate(strength, np.ones((5, 5), np.uint8))
    corners = usable & peaks & (strength > 6)
    shape = (size[1] // 8, 8, size[0] // 8, 8)
    blocks = blurred.reshape(shape).clip(floor, 160)
    tiles = corners.reshape(shape).any(axis=(1, 3)) & (blocks.std(axis=(1, 3)) >= 4)
    y, x = np.nonzero(tiles)
    # One isolated reflection or one textured line is insufficient.
    return bool(
        len(x) >= 6
        and tiles.any(axis=1).sum() >= minimum
        and tiles.any(axis=0).sum() >= minimum
        and max(np.ptp(x), np.ptp(y)) >= size[0] // 32
    )


def _exposed(image: np.ndarray, margin: int) -> bool:
    return (
        _central_exposure(image, margin)
        or _side_detail(image)
        or _shadow_corners(image)
        or _shadow_corners(image, fine=True)
    )


class ExposureWindow:
    """Bound recovery from bad lighting separately from sensor and timing faults."""

    def __init__(self, monitor: bool):
        self.monitor = monitor
        self.last_good = None

    def accept(self, exposed: bool, stamp: int) -> bool:
        if exposed:
            self.last_good = stamp
            return True
        if self.last_good is None:
            return False  # The caller enforces the initial startup deadline.
        if not self.monitor or stamp - self.last_good >= FRAME_LIMIT_NS:
            raise ExposureError("Stereo image too dark, bright or uniform")
        return False  # Timed missing observation. Do not reuse either image.


def pairs(
    service: str = "camerad", *, monitor: bool = False
) -> Iterator[tuple[int, int, np.ndarray | None, np.ndarray | None]]:
    """Yield frame ID, older start-of-frame in boot ns, narrow Y and wide Y."""
    from msgq.visionipc import VisionIpcClient

    deadline = boot_ns() + 8_000_000_000
    streams = []
    for camera in ("narrow", "wide"):
        # Conflate so slower processing will shed old frames rather than build a queue.
        client = VisionIpcClient(service, ROAD_STREAMS[camera], True)
        while not client.connect(False):
            if boot_ns() >= deadline:
                raise SensorError(f"No {camera} forward camera stream")
            time.sleep(0.1)
        streams.append(_Stream(client))
    narrow, wide = streams
    exposure = ExposureWindow(monitor)
    check = _exposed if monitor else _central_exposure
    while True:
        narrow_y = narrow.advance(deadline)
        wide_y = wide.advance(deadline)
        # Either publisher can skip a frame. Catch up only the lagging stream.
        while narrow.sequence != wide.sequence:
            if narrow.sequence < wide.sequence:
                narrow_y = narrow.advance(deadline)
            else:
                wide_y = wide.advance(deadline)
        if abs(narrow.stamp - wide.stamp) > MAX_SKEW_NS:
            raise SensorError("Stereo cameras out of sync")
        if narrow_y.shape != wide_y.shape:
            raise SensorError("Mismatched forward camera dimensions")
        if np.array_equal(narrow_y, wide_y):
            raise SensorError("Identical images on both stereo streams")
        stamp = min(narrow.stamp, wide.stamp)
        if boot_ns() - stamp > FRAME_LIMIT_NS:
            raise SensorError("Expired stereo pair")
        # Never relax synchronization or freeze checks while a camera adjusts.
        exposed = check(narrow_y, 10) and check(wide_y, 4)
        good = exposure.accept(exposed, stamp)
        if exposure.last_good is None:
            if boot_ns() >= deadline:
                raise ExposureError("Timed out waiting for stereo exposure")
            continue
        narrow.previous, wide.previous = narrow_y, wide_y
        if good:
            yield narrow.sequence, stamp, narrow_y, wide_y
        else:
            yield narrow.sequence, stamp, None, None
        deadline = boot_ns() + FRAME_LIMIT_NS
