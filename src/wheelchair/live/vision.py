"""Camera-only object cues. Locations are image regions, never metres or clearance."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .depth import SensorError

MODEL = "yolox_nano.onnx"
MODEL_URL = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/" + MODEL
MODEL_SHA256 = "c789161ed43c8269fcd4e67c67eeeb4e80c622da2eb296a20bc6007bd18a0b7d"
SIZE = 416
# COCO classes likely to occupy floor space, including people, pets and furniture.
CLASSES = {0, 1, 2, 3, 5, 7, 13, 15, 16, 24, 25, 26, 28, 32, 36, 56, 57, 58, 59, 60, 61, 72}

CAMERA_WORDS = {
    "testOnly": "Camera test only.",
    "objectAhead": "Object ahead.",
    "objectLeft": "Object on the left.",
    "objectRight": "Object on the right.",
    "unavailable": "Camera warnings unavailable.",
    "finished": "Camera test finished.",
}


class ExposureError(SensorError):
    """Camera startup may require a few frames to adjust to the light."""


def nv12_input(buf) -> tuple[np.ndarray, int]:
    """Sample only needed pixels. NV12 on comma has row and plane padding."""
    w, h, stride, uv = buf.width, buf.height, buf.stride, buf.uv_offset
    raw = memoryview(buf.data).cast("B")
    if not (
        416 <= w <= 4096
        and 240 <= h <= w
        and w % 2 == h % 2 == 0
        and w <= stride <= 8192
        and stride * h <= uv <= len(raw) - stride * (h // 2)
    ):
        raise SensorError("Invalid camera buffer geometry")
    y_plane = np.frombuffer(raw, np.uint8, h * stride).reshape(h, stride)
    chroma = np.frombuffer(raw, np.uint8, h // 2 * stride, uv).reshape(h // 2, stride)
    rows = int(h * SIZE / w)
    x = ((np.arange(SIZE) + 0.5) * w / SIZE).astype(int)
    y = ((np.arange(rows) + 0.5) * h / rows).astype(int)[:, None]
    luma = y_plane[y, x].astype(np.float32)
    middle = luma[rows // 4 : 3 * rows // 4, SIZE // 4 : 3 * SIZE // 4]
    if middle.std() < 6 or not 38 <= middle.mean() <= 230:
        raise ExposureError("Image too dark, bright or uniform")
    u = chroma[y // 2, x & ~1].astype(np.float32) - 128
    v = chroma[y // 2, x | 1].astype(np.float32) - 128
    # Limited-range BT.601 to BGR. The official model expects unscaled BGR,
    # top-left letterboxing, and padding value 114.
    y0 = (luma - 16) * 1.164
    image = np.full((1, 3, SIZE, SIZE), 114, dtype=np.float32)
    image[0, 0, :rows] = y0 + 2.018 * u
    image[0, 1, :rows] = y0 - 0.391 * u - 0.813 * v
    image[0, 2, :rows] = y0 + 1.596 * v
    np.clip(image, 0, 255, out=image)
    return image, rows


def grid():
    cells = []
    for stride in (8, 16, 32):
        n = SIZE // stride
        cells.extend((x, y, stride) for y in range(n) for x in range(n))
    return cells


CELLS = grid()


@dataclass(frozen=True)
class Detection:
    cue: str
    score: float
    label: int


def select_detection(output: np.ndarray, rows: int) -> Detection | None:
    """Select one salient detection without inferring range or an action."""
    if output.shape != (1, len(CELLS), 85) or not np.isfinite(output).all():
        raise SensorError("Malformed detector output")
    predictions = output[0]
    labels = predictions[:, 5:].argmax(axis=1)
    scores = predictions[:, 4] * predictions[np.arange(len(CELLS)), 5 + labels]
    best = None
    best_rank = 0.0
    for index in np.flatnonzero(scores >= 0.45):
        label = int(labels[index])
        if label not in CLASSES:
            continue
        dx, dy, dw, dh = map(float, predictions[index, :4])
        x, y, stride = CELLS[index]
        if max(abs(dw), abs(dh)) > 10:
            raise SensorError("Invalid detector box")
        cx, cy = (x + dx) * stride, (y + dy) * stride
        w, h = math.exp(dw) * stride, math.exp(dh) * stride
        left, right = max(0.0, cx - w / 2), min(SIZE, cx + w / 2)
        top, bottom = max(0.0, cy - h / 2), min(rows, cy + h / 2)
        if left >= right or top >= bottom or bottom < rows * 0.45:
            continue
        area = (right - left) * (bottom - top) / (SIZE * rows)
        if area < 0.015:
            continue
        center = (left + right) / (2 * SIZE)
        side = "Left" if center < 0.35 else "Right" if center > 0.65 else "Ahead"
        score = float(scores[index])
        rank = score * math.sqrt(area)
        if rank > best_rank:
            # A coat stand was classified as a person even across several frames.
            # Keep category IDs for bench diagnostics, never speak the predicted class.
            best = Detection("object" + side, score, label)
            best_rank = rank
    return best


def verified_model(path: Path) -> bytes:
    with path.open("rb") as f:
        model = f.read(4_000_000)
    if hashlib.sha256(model).hexdigest() != MODEL_SHA256:
        raise SensorError("Expected the verified YOLOX-Nano 0.1.1rc0 ONNX weights")
    return model


class CameraDetector:
    def __init__(self, path: Path):
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.session = ort.InferenceSession(
            verified_model(path), opts, providers=["CPUExecutionProvider"]
        )
        self.previous = None
        self.changed_at = 0

    def observe(self, buf, timestamp_ns: int) -> Detection | None:
        image, rows = nv12_input(buf)
        if self.previous is None or not np.array_equal(self.previous, image):
            self.changed_at = timestamp_ns
        elif timestamp_ns - self.changed_at >= 1_000_000_000:
            raise SensorError("Camera image frozen")
        self.previous = image
        output = self.session.run(["output"], {"images": image})[0]
        return select_detection(output, rows)
