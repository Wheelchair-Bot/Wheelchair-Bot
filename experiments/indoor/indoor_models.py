"""Inference on preprocessed recording samples. No camera or control interface."""

import math
from time import perf_counter

import numpy as np
import onnxruntime as ort

MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def session(path, threads=2):
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = threads
    opt.inter_op_num_threads = 1
    opt.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return ort.InferenceSession(str(path), opt, providers=["CPUExecutionProvider"])


def normalized(images):
    if images.dtype == np.uint8:
        images = images.astype(np.float32) / 255
    if not np.isfinite(images).all():
        raise ValueError("Invalid input pixels")
    return np.ascontiguousarray(
        ((images - MEAN) / STD).transpose(0, 3, 1, 2).reshape(1, -1, *images.shape[1:3])
    )


def band(meters):
    if not 0 < meters <= 20:
        raise ValueError("Invalid metric estimate")
    return "under1" if meters < 1 else "under2" if meters < 2 else "no_cue"


def direction(degrees):
    if not math.isfinite(degrees):
        raise ValueError("Invalid heading")
    return "left" if degrees > 15 else "right" if degrees < -15 else "straight"


def depth_stats(prediction):
    if prediction.ndim != 3 or prediction.shape[0] != 1:
        raise ValueError("Unexpected depth shape")
    _, h, w = prediction.shape
    if not np.isfinite(prediction).all() or prediction.min() <= 0 or prediction.max() > 20:
        raise ValueError("Invalid depth output")
    patch = prediction[0, 2 * h // 5 : 13 * h // 20, w // 3 : 2 * w // 3]
    return float(np.percentile(patch, 10))


def depth(model, image):
    start = perf_counter()
    (pred,) = model.run(["depth"], {"image": normalized(image[None])})
    meters = depth_stats(pred)
    return meters, 1000 * (perf_counter() - start)


def route(model, history, goal):
    if history.shape != (6, 64, 85, 3) or goal.shape != (64, 85, 3):
        raise ValueError("Expected six observations and one goal")
    start = perf_counter()
    steps, points = model.run(
        ["temporal_distance", "waypoints"],
        {"obs": normalized(history), "goal": normalized(goal[None])},
    )
    if points.shape != (1, 5, 4) or not np.isfinite(points).all() or not np.isfinite(steps).all():
        raise ValueError("Invalid navigation output")
    x, y = points[0, 2, :2]
    angle = math.degrees(math.atan2(y, x))
    return angle, float(steps.item()), 1000 * (perf_counter() - start)


def exposed(image):
    h, w = image.shape[:2]
    roi = image[h // 4 : 3 * h // 4, w // 4 : 3 * w // 4]
    luma = roi @ np.array([0.299, 0.587, 0.114], np.float32)
    if image.dtype != np.uint8:
        luma *= 255
    return bool(38 <= luma.mean() <= 230 and luma.std() >= 6)
