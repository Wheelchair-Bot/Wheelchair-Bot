# Review of rezatorabi13/Autonomous-driving

Reviewed [commit cc45330](https://github.com/rezatorabi13/Autonomous-driving/tree/cc453308c3a13b27dd9c006bb7ece3c227d863cd) on CPU with Python 3.11 and PyTorch 2.16. All 17 upstream tests passed. Four additional synthetic checks exposed the issues below. I did not retrain the model, reproduce its benchmark, change the upstream code or test physical sensors.

## Decision for Wheelchair Bot

Keep this project as an offline research reference. Its [projection layer](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/models/detector.py#L17-L30) uses **LiDAR points** to locate even the image features. Without them, the camera feature grid is all zeros. A paired camera and calibrated point cloud are prerequisites for this model. A recording from a comma road camera alone cannot supply those inputs.

The [input filter](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/data/kitti.py#L199-L207) intentionally discards points at camera depth of 1 m or less and anything outside the front image. This removes precisely the kind of nearby evidence a small indoor turn can require. The [training classes](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/configs/default.yaml#L2-L16) cover cars, pedestrians and cyclists. There is no trained category for a step down, a box or a door jamb. An empty detection list cannot establish a clear path.

The [reported 0.671 mAP](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/README.md#L42-L57) uses 500 validation frames and centre-distance thresholds of 0.5, 1, 2 and 4 m. The [matching rule](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/metrics.py#L21-L35) ignores size, yaw and height. This is a documented research metric. It gives no estimate of chair clearance, time available to react, or missed drops.

## Findings, in priority order

### High · Empty point clouds crash inference

The [pillar encoder](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/models/lidar.py#L24-L28) reshapes zero elements to `[0, 32, -1]`. PyTorch cannot infer the last dimension. I passed an empty float32 array of shape `(0, 4)` through `points_to_pillars` and then `PillarFeatureNet().eval()`. This raised a RuntimeError. A separate call to `camera_to_bev` with a nonzero feature map and zero correspondences returned all zeros.

**Fix** the per-sample path before fusion. Mark missing observations explicitly, skip predictions for that sample and preserve batch ordering. Test a mixed batch and a frame where all points are discarded by the depth filter. Returning a zero tensor alone could turn missing data into apparently normal predictions.

### High · Validation can silently use a previous dataset

The [cache key](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/data/kitti.py#L222-L234) excludes `data.root` and source revisions. With one temporary cache directory, I mocked the frame loader to return the requested root. I loaded stem 000001 under A, changed the root to B and loaded again. The second result was still A. Corrected calibration or labels can also remain stale.

**Fix** the key by including the canonical root, a preprocessing schema version and an input manifest or revision. Provide explicit cache invalidation. Test that a root change and a changed label force reloads.

### Medium · Same-cell objects inherit the last box

[Target construction](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/data/dataset.py#L60-L78) creates a peak per class but writes a single regression vector per cell. The [decoder](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/postprocess.py#L20-L33) reads that vector for every class. With synthetic centres (4.05, 0.05) and (4.31, 0.20) m in different classes, I got two peaks and one regression target. Decoding the exact targets gave both classes the second box. Car AP at 0.5 m was still 1.0.

**Fix** by defining and counting collisions. Use per-class regression or multiple slots if both objects should be represented. At minimum, choose one deterministic target and mask conflicting peaks. Test both label orders and check decoded dimensions.

### Medium · Odd grid sizes fail late

The [backbone](https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/models/detector.py#L39-L53) downsamples with a stride-two convolution and doubles its size on return. A 50 m range with 0.4 m cells gives 125 cells. An input of shape `[1, 2, 125, 125]` to `BEVBackbone(2, 2).eval()` failed at concatenation with 125 versus 126. The default 128 by 128 grid works.

**Fix** by validating the grid during configuration or aligning the upsampled output to the original spatial shape. Test each odd axis separately.

## What to borrow

Use the calibration overlay and coordinate round-trip tests to audit future **recorded** datasets. Preserve timestamps and sensor validity, report blind zones and inspect missed hazards at near range. For a future offline warning study, score missed hazards, false alerts per minute, time to warning and periods with insufficient evidence separately. Include obstacles outside the trained classes, drop-offs, turns, reverse motion and sensor outages. Do not use this detector to direct a rider or actuate a wheelchair.
