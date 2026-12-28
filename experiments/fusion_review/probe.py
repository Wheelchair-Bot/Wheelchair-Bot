"""Offline checks against the external KITTI implementation, with no trained weights.

Run with the reviewed checkout's src on PYTHONPATH. See docs/autonomous-driving-review.md.
All cases are synthetic. No KITTI data, model downloads or third-party checkpoints.
"""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import kitti_fusion
import numpy as np
import torch
from kitti_fusion.config import Config, DataConfig, GridConfig
from kitti_fusion.data.dataset import KittiFusionDataset, build_targets, collate
from kitti_fusion.data.kitti import Calibration, load_frame, load_frames, make_frame
from kitti_fusion.geometry import grid_cells
from kitti_fusion.metrics import average_precision
from kitti_fusion.models.detector import BEVBackbone, CameraLidarCenterPoint, camera_to_bev
from kitti_fusion.postprocess import decode
from PIL import Image

# Simplified rectified camera, with camera Z equal to forward LiDAR X.
P = np.array([[200, 0, 208, 0], [0, 200, 64, 0], [0, 0, 1, 0]])
T = np.array([[0, -1, 0, 0], [0, 0, -1, 0], [1, 0, 0, 0], [0, 0, 0, 1]])
NO_BOXES = np.empty((0, 8), np.float32)


def frame(cfg, distances):
    pts = np.array([[d, 0, 0, 0.5] for d in distances], dtype=np.float32)
    return make_frame(
        "test", Image.new("RGB", (416, 128)), pts, Calibration(P, T), NO_BOXES, cfg.data, cfg.grid
    )


def runtime_error(function):
    try:
        function()
    except RuntimeError as error:
        return str(error)
    return None


def forward(cfg):
    model = CameraLidarCenterPoint(cfg).eval()
    source = [0.25, 0.5, 0.999, 1.0, 1.001, 1.5]
    good, empty = frame(cfg, source), frame(cfg, source[:4])
    ds = KittiFusionDataset([good, empty], cfg.grid, cfg.num_classes)
    batch = collate([ds[0]])
    shape = list(model.forward_batch(batch)["heatmap"].shape)
    missing = ds[1]
    camera_map = camera_to_bev(
        torch.ones(64, 16, 52), missing["point_uv"], missing["point_cells"], 128, 128
    )
    return {
        "parameters": sum(p.numel() for p in model.parameters()),
        "valid_forward_shape": shape,
        "depths_m": source,
        "retained_m": [round(float(x), 3) for x in good.points[:, 0]],
        "empty_camera_nonzero": int(camera_map.count_nonzero()),
        "empty_error": runtime_error(lambda: model.forward_batch(collate([missing]))),
        "mixed_error": runtime_error(lambda: model.forward_batch(collate([ds[0], missing]))),
    }


def projection():
    # Make the feature value exactly one everywhere. Use separate output cells.
    uv = torch.tensor([[0, 0], [-1, 0], [2 * 415 / 416 - 1, 0], [-1, -1]])
    values = camera_to_bev(torch.ones(1, 16, 52), uv, torch.arange(4), 1, 4)
    return dict(zip(("center", "left", "right", "upper_left"), values.flatten().tolist()))


def perfect_peaks(boxes, cfg):
    heat, reg, mask = build_targets(boxes, cfg.grid, cfg.num_classes)
    offsets, z, size, rot = torch.from_numpy(reg).unsqueeze(0).split([2, 1, 3, 2], dim=1)
    outputs = dict(
        heatmap=torch.logit(torch.from_numpy(heat[None]).clamp(1e-4, 0.9999)),
        offset=offsets,
        z=z,
        size=size,
        rot=rot,
    )
    decoded = decode(outputs, cfg.grid)[0]
    return {
        "targets": int(mask.sum()),
        "lengths_by_class_m": {int(d[7]): round(float(d[3]), 3) for d in decoded},
        "detections": len(decoded),
        "car_AP_at_0.5m": average_precision([decoded], [boxes], 0, 0.5),
    }


def collisions(cfg):
    boxes = np.array(
        [[4.05, 0.05, 0, 4, 1.8, 1.6, 0, 0], [4.31, 0.20, 0, 0.8, 0.6, 1.7, 0, 1]], dtype=np.float32
    )
    both_cars = boxes.copy()
    both_cars[:, 7] = 0
    return {
        "car_first": perfect_peaks(boxes, cfg),
        "pedestrian_first": perfect_peaks(boxes[::-1], cfg),
        "same_class": perfect_peaks(both_cars, cfg),
    }


def metric(cfg):
    # The same centre, but a 1.5 m error at the nearest face along x.
    gt = np.array([[2.4, 0, 0, 4, 1.8, 1.6, 0, 0]])
    det = np.array([[2.4, 0, 0, 1, 1.8, 1.6, 0, 0, 0.99]])
    # Lower-ranked distant false detections, all above both configured score floors.
    extras = np.repeat(det, 49, axis=0)
    extras[:, 0] = 10 + np.arange(49) % 7 * 4
    extras[:, 1] = -9 + np.arange(49) // 7 * 3
    extras[:, 8] = 0.9
    predictions = np.vstack((det, extras))
    return {
        "true_face_m": round(gt[0, 0] - gt[0, 3] / 2, 2),
        "predicted_face_m": round(det[0, 0] - det[0, 3] / 2, 2),
        "wrong_size_only_AP_at_0.5m": average_precision([det], [gt], 0, 0.5),
        "AP_with_49_extras": {
            str(d): average_precision([predictions], [gt], 0, d)
            for d in cfg.eval.distance_thresholds
        },
        "precision_at_visual_threshold": 1
        / int((predictions[:, 8] > cfg.eval.vis_score_threshold).sum()),
    }


def grids():
    # Column 14 is physically in the requested extent but outside the rounded index space.
    grid = GridConfig(x_range=(0, 5.7), y_range=(-1.6, 1.6))
    box = np.array([[5.65, 0, 0, 1, 1, 1, 0, 0]])
    item = make_frame(
        "grid",
        Image.new("RGB", (416, 128)),
        np.array([[5.65, 0, 0, 0.5]]),
        Calibration(P, T),
        box,
        DataConfig(),
        grid,
    )
    _, _, mask = build_targets(item.boxes, grid, 3)
    return {
        "even_grid_columns": grid.width,
        "point_col": int(grid_cells(item.points, grid)[1][0]),
        "retained_labels": len(item.boxes),
        "supervised_cells": int(mask.sum()),
        "odd_grid_error": runtime_error(
            lambda: BEVBackbone(2, 2).eval()(torch.zeros(1, 2, 125, 125))
        ),
    }


def cache():
    # Real loader and files in two temporary roots with the same frame ID.
    with TemporaryDirectory() as tmp:
        config = DataConfig(cache_dir=str(Path(tmp) / "cache"))
        grid = GridConfig()
        seen = []
        for folder, distance in (("A", 2.0), ("B", 3.0)):
            root = Path(tmp) / folder
            sub = root / "training"
            for key in ("image_2", "velodyne", "calib", "label_2"):
                (sub / key).mkdir(parents=True)
            Image.new("RGB", (416, 128)).save(sub / "image_2/000001.png")
            np.array([distance, 0, 0, 0.5], np.float32).tofile(sub / "velodyne/000001.bin")
            (sub / "label_2/000001.txt").write_text("")
            matrices = {"P2": P, "R0_rect": np.eye(3), "Tr_velo_to_cam": T[:3]}
            (sub / "calib/000001.txt").write_text(
                "".join(k + ": " + " ".join(map(str, m.flat)) + "\n" for k, m in matrices.items())
            )
            config.root = str(root)
            direct = load_frame(root, "000001", config, grid)
            cached = load_frames(["000001"], config, grid)[0]
            seen.append(
                {"direct": float(direct.points[0, 0]), "shared_cache": float(cached.points[0, 0])}
            )
        return seen


@torch.inference_mode()
def main():
    source = Path(kitti_fusion.__file__).resolve().parents[2]
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    cfg = Config.load(source / "configs/default.yaml")
    cfg.model.pretrained = False
    torch.manual_seed(42)
    results = {
        "commit": sha,
        "torch": str(torch.__version__),
        "forward": forward(cfg),
        "constant_feature": projection(),
        "synthetic_metric": metric(cfg),
        "same_cell": collisions(cfg),
        "custom_grids": grids(),
        "two_roots_m": cache(),
    }
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
