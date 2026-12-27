"""One StereoDepth observation per indoor ETH3D two-view training pair.

From the repository root, with the stereo extra and 7-Zip installed:

    mkdir -p dist/indoor-stereo/laser
    (
      cd dist/indoor-stereo/laser
      for f in two_view_training.7z two_view_training_gt.7z; do
        curl -fSLO "https://www.eth3d.net/data/$f"
        7z x -y "$f"
      done
    )
    PYTHONPATH=src python -m experiments.indoor_stereo.laser dist/indoor-stereo/laser

https://www.eth3d.net/datasets identifies the two indoor training scenes.
https://www.eth3d.net/documentation describes scan disparities and masks.
https://vision.middlebury.edu/stereo/data/scenes2014/ defines the units of calib.txt.
No frame repetition, added targets, speech, live sensor session or unit calibration.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from wheelchair.live.stereo_cal import OUTPUT
from wheelchair.live.stereo_depth import MAX_MM, MIN_MM, StereoDepth
from wheelchair.live.stereo_input import _exposed

from .eth3d import nearest, patch

ARCHIVES = {
    "two_view_training.7z": "cb7683a01ba037759f30b5a4f561d302453e20f1f7095cbdc51c8564b218224b",
    "two_view_training_gt.7z": "e440f7ec4444dfd2af33a44495f325a3aed06762432e2419277596ba7dcb9b40",
}


class RectifiedPair:
    """Fit both already rectified views on the standard grid, preserving aspect ratio."""

    def __init__(self, path):
        params = dict(line.split("=") for line in path.read_text().splitlines())
        if params["cam0"] != params["cam1"] or float(params["doffs"]) != 0:
            raise ValueError(f"Expected identical rectified cameras in {path}")
        self.baseline = float(params["baseline"])  # mm
        self.fx = float(params["cam0"].lstrip("[").split()[0])
        self.size = w, h = int(params["width"]), int(params["height"])
        width, height = OUTPUT
        self.ratio = min(width / w, height / h)
        y, x = np.indices((height, width), dtype=np.float32)
        self.maps = (
            (x - (width - 1) / 2) / self.ratio + (w - 1) / 2,
            (y - (height - 1) / 2) / self.ratio + (h - 1) / 2,
        )

    def rectification(self):
        return self.maps, self.maps, self.fx * self.ratio, self.baseline

    def reference(self, folder):
        # PFM is bottom-up. OpenCV decodes it into top-down image coordinates.
        disp = cv2.imread(str(folder / "disp0GT.pfm"), cv2.IMREAD_UNCHANGED)
        mask = cv2.imread(str(folder / "mask0nocc.png"), cv2.IMREAD_GRAYSCALE)
        if (
            disp is None
            or mask is None
            or disp.shape != mask.shape
            or disp.shape != self.size[::-1]
        ):
            raise ValueError(f"Missing or mismatched reference in {folder}")
        ok = (mask == 255) & np.isfinite(disp) & (disp > 0)
        # Disparity is still in original pixels. Use the original focal length.
        mm = np.divide(self.fx * self.baseline, disp, out=np.zeros_like(disp), where=ok)
        return cv2.remap(mm, *self.maps, cv2.INTER_NEAREST)


def interior(z, matcher):
    """Diagnostic mask excluding legacy v2 SGBM search borders in both views, ignoring texture."""
    # For minDisparity 0, SGBM loses count columns on the left. For the
    # reverse pass, minDisparity 1-count moves most of this border to the right.
    other = matcher.x - matcher.scale / np.maximum(z, 1)
    right_ok = cv2.remap(matcher.masks[1], other, matcher.y, cv2.INTER_NEAREST)
    return (
        (z > 0)
        & (matcher.masks[0] > 0)
        & (right_ok > 0)
        & (matcher.x >= matcher.count)
        & (np.rint(other) >= 1)
        & (np.rint(other) < z.shape[1] - matcher.count + 1)
    )


def evaluate(folder):
    rig = RectifiedPair(folder / "calib.txt")
    left, right = [
        cv2.imread(str(folder / name), cv2.IMREAD_GRAYSCALE) for name in ("im0.png", "im1.png")
    ]
    matcher = StereoDepth(rig)
    surface = matcher.observe(left, right)
    estimate = surface.depth_mm if surface else None
    # Read laser data only after the single prediction has been made.
    z = rig.reference(folder)
    ref = patch(z, surface)
    closest, x, y = nearest(z, z > 0)
    inside, _, _ = nearest(z, interior(z, matcher))
    return {
        "name": folder.name,
        "baseline_mm": rig.baseline,
        "source_fx_px": rig.fx,
        "exposed": _exposed(left, 10) and _exposed(right, 4),
        "measured_pixels": int(np.count_nonzero(z)),
        "in_range_pixels": int(np.count_nonzero((z >= MIN_MM) & (z <= MAX_MM))),
        "nearest_mm": closest,
        "nearest_xy": [x, y] if closest else None,
        "v2_left_margin_px": matcher.count,
        "nearest_interior_mm": inside,
        "estimate_mm": estimate,
        "xy": [surface.x, surface.y] if surface else None,
        "patch_mm": ref,
        "patch_error_mm": estimate - ref if ref is not None else None,
    }


def run(folder):
    for name, sha in ARCHIVES.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != sha:
            raise ValueError(f"Unexpected ETH3D archive {name}")
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    pairs = [
        evaluate(folder / f"{scene}_{i}{lens}")
        for scene, count in (("delivery_area", 3), ("terrains", 2))
        for i in range(1, count + 1)
        for lens in ("l", "s")
    ]
    errors = [abs(p["patch_error_mm"]) for p in pairs if p["patch_error_mm"] is not None]
    eligible = [
        p for p in pairs if p["nearest_mm"] is not None and MIN_MM <= p["nearest_mm"] <= MAX_MM
    ]
    return {
        "source": "ETH3D low-res two-view training, delivery area and terrains only",
        "url": "https://www.eth3d.net/datasets",
        "archive_sha256": ARCHIVES,
        "opencv": cv2.__version__,
        "grid": list(OUTPUT),
        "metric": "Laser axial mm, non-occluded samples only. Error = estimate minus patch.",
        "patch": "3x3 centered on estimate. At least 7 samples within 6% of the median.",
        "nearest": "Closest 16x16 median with at least 75% of pixels within 6% of it.",
        "interior": "Secondary nearest measure excluding legacy v2 SGBM borders and masked pixels.",
        "summary": {
            "pairs": len(pairs),
            "estimates": sum(p["estimate_mm"] is not None for p in pairs),
            "nearest_in_range": len(eligible),
            "estimates_when_in_range": sum(p["estimate_mm"] is not None for p in eligible),
            "scored_patches": len(errors),
            "median_abs_error_mm": float(np.median(errors)) if errors else None,
            "max_abs_error_mm": max(errors, default=None),
            "p95_abs_error_mm": round(float(np.percentile(errors, 95)), 2) if errors else None,
        },
        "pairs": pairs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_suffix(".json"))
    args = parser.parse_args()
    result = run(args.folder)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["summary"])
