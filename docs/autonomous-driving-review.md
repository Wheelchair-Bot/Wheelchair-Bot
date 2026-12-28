# Camera–LiDAR fusion compared with Wheelchair-Bot stereo v7

**Keep the calibrated stereo experiment for distance speech. Borrow the projection diagnostics from Autonomous-driving.** Its detector requires a point cloud, discards measurements in much of our test range and has no warning scheduler. Adding its network would leave the most important observed failures unresolved.

I checked [rezatorabi13/Autonomous-driving at cc45330][source] against Wheelchair-Bot `e27188c`, the local [v7 replay study](../experiments/stereo_v7/README.md). Both the Forcemech Navigator PRO and Foldawheel PW-999UL need their own physical measurements. The stereo bench reports depth along a camera axis. Neither project establishes the gap from a footrest, the space swept in a turn, or whether the floor continues ahead. **Keep the experiment stationary, unoccupied and disconnected from chair controls.**

[Reproducible upstream probes](../experiments/fusion_review/probe.py) · [Probe output](../experiments/fusion_review/probe.json) · [Indoor analysis](../experiments/fusion_review/indoor.py) · [Indoor data (JSON)](../experiments/fusion_review/indoor.json)

## What each system actually does

| Question | Autonomous-driving | Wheelchair-Bot v7 stereo |
| --- | --- | --- |
| What supplies depth? | A calibrated LiDAR sweep. The camera adds appearance at projected points. | Correspondences between rectified narrow and wide forward images. Only their common field can contribute. |
| What is represented? | A 128 × 128 top-down feature map with 40 cm cells and learned sub-cell offsets. Object boxes for cars, pedestrians and cyclists. | A selected textured surface on a 400 × 240 grid. Three consistent estimates can support a band from 25 cm to 2 m. No object identity. |
| What persists across frames? | Each frame is processed separately. A raw drive is paired by file stem. | A nearby patch can be remeasured on the next pair. Freshness, exposure, agreement, voice playback and cancellation have separate checks. |
| What does the user receive? | Scored 3D boxes, heatmaps and visualizations. | A spoken distance band or an unavailable notice when possible. No verified side, safe direction, route or motion command. |
| Where does it run? | PyTorch training and offline evaluation on CPU or CUDA. No comma deployment path in this checkout. | A packaged Python, NumPy and OpenCV bench intended for comma 3X and four. No physical-device timing or speaker validation in this review. |
| What counts as success? | Ranked detections near a labeled class center in the ground plane. | Reference-band agreement, stability, warning onset, completion and coverage over camera time. |

The upstream [camera encoder][camera] produces multiscale image features. Its [projection and fusion code][fusion] samples them at each LiDAR return, averages samples in the corresponding ground cell and combines them with a learned summary of the points in that cell. The head predicts class peaks and box geometry. The [decoder][decode] recovers continuous centers, so a 40 cm cell does **not** imply 40 cm rounding of every prediction.

Wheelchair-Bot instead checks [frame identity, skew, freshness and exposure](../src/wheelchair/live/stereo_input.py), validates [held-out board poses](../src/wheelchair/live/stereo_cal.py), [measures a surface](../src/wheelchair/live/stereo_depth.py), [checks the next pair](../src/wheelchair/live/stereo_track.py) and [decides whether a full warning can play](../src/wheelchair/live/stereo.py). A stereo match can be accurate at one patch and still miss a closer surface elsewhere. Reacquiring a patch does not identify the same physical object.

## What I reproduced

All **17 upstream tests** and **7 Wheelchair-Bot v7 replay tests** passed. I also exercised the upstream loader, full forward path, projection, training targets, decoder and score with controlled inputs. The default network has 23,694,027 parameters, about 90.4 MiB for FP32 parameters alone. A valid synthetic input produced a 1 × 3 × 128 × 128 heatmap. The network used random weights with pretrained downloads disabled. This checks execution and shapes only.

The reviewed tree contains no trained checkpoint. I did not train on KITTI, reproduce the reported accuracy, or run the detector against the indoor recordings. The latter lack the corresponding KITTI-style LiDAR observations and object annotations. I reanalyzed all 22,688 saved stereo observations and reran speech tests. I did not regenerate disparities from source images. No hardware was connected.

### 1. The input filter conflicts with the warning range

The [frame constructor][filter] retains only points in the camera view, spatial grid and height interval with **camera depth strictly greater than 1 m**. This uses the forward component in rectified camera coordinates. It is distinct from radial range and from the grid's forward LiDAR coordinate.

I projected six synthetic points through the middle of the same image. The loader discarded 0.25, 0.50, 0.999 and 1.000 m and kept 1.001 and 1.50 m. In Wheelchair-Bot, **49 of 55 warnings** began with both the estimate and nearest measured tile below 1 m. These comprised all 36 “Close” warnings and all 13 middle ranges. Of 20,364 in-range reference pairs, 14,574 were below 1 m and 22 were recorded at exactly 1,000 mm.

This comparison identifies conflicting range assumptions. It cannot predict 49 specific misses. The coordinate origins differ, millimeters are rounded, and a large object can still have returns farther away. Changing the cutoff alone would still leave the model dependent on point clouds, outdoor training examples and three road classes.

### 2. One empty frame can take down a batch

**High priority for reuse.** With a nonzero image feature map and zero point correspondences, the [camera projection][projection] returned exactly zero in every cell. With all points rejected, the [pillar encoder][pillar] then tried to infer a dimension in a zero-element reshape. Both a single empty frame and a mixed batch containing a valid frame raised a runtime error. The failure was reproducible through the full model.

Handle absence per sample before fusion, preserve batch order and propagate an explicit unavailable state. Test an empty sweep, an entirely filtered sweep and a mixed batch. A zero feature grid alone cannot convey that an observation was unavailable.

### 3. Edge appearance weakens before fusion

**Relevant to low light, with no measured effect size on detection.** The [pixel normalization][filter] and [bilinear sampler][projection] combine normalized edge coordinates with zero padding. For a constant feature map of ones, I measured the following responses at positions corresponding to a synthetic 416 × 128 image and 52 × 16 feature map.

| Sample | Center | Left edge | Rightmost pixel | Upper-left corner |
| --- | ---: | ---: | ---: | ---: |
| Value entering the cell | 1.000 | 0.500 | 0.625 | 0.250 |

This is a sampling effect. It cannot be interpreted as a percentage loss of detection accuracy. For an adaptation, test the pixel-center convention and the amount of valid image support at both borders. Mark unsupported samples unknown. A projected point can also lie behind a foreground surface along the same camera ray. The projection contains no explicit depth-visibility test for that case.

The [video overlay][video-box] also skips a whole box if any corner has camera depth below 0.5 m. That affects the drawing, independently of what the decoder returned. A near-field diagnostic should clip the visible edges and flag omitted geometry.

### 4. The frame cache can silently substitute older measurements

**High priority for reproducible experiments.** I wrote two real temporary frame trees with the same stem and points at 2 m and 3 m respectively. The direct loader correctly read 3 m from the second tree. The [shared cache][cache] still returned 2 m. Its key omits the dataset root and source revisions, so even corrected calibration or labels can be hidden behind a cache hit.

Include a data manifest, calibration revision, canonical source root and preprocessing version in the cache identity. Test changing a single calibration with unchanged frame names.

### 5. Two objects in a cell can receive the same box

The [target builder][targets] creates class-specific peaks but one regression vector per cell. The [decoder][decode] reads the same vector for every peak at that location. With perfect target logits for a 4 m car and a 0.8 m pedestrian in the same cell, both decoded lengths were 0.8 m. Reversing the label order made both 4 m. Car AP at 0.5 m stayed at 1.0 in both cases. With both objects in one class only one detection survived.

This is a representation limit under a deliberately constructed collision. Its frequency on KITTI is unmeasured. Count collisions by class and distance, test both label orders, and use separate hypotheses or explicitly mask conflicts.

### 6. Resizing for indoor scenes needs validation

The stock square grid works. Two configurations exposed different failures.

- A 125 × 125 input failed when the [two-scale backbone][backbone] concatenated sizes 125 and 126. Validate both dimensions or align the upsampled feature map explicitly.
- With a 5.7 m span and 0.4 m cells, [rounding][grid] created 14 columns. A point at 5.65 m was [clipped into column 13][index], while its label stayed in the evaluation set and [generated no training target][targets]. Validate exact cell multiples and share one indexing rule across points and labels.

For rectangular grids, the [video renderer][video-grid] stretches the heatmap to a square but scales both point axes by the forward span. Use the same transform for the heatmap, points and boxes.

## What 0.671 mAP can and cannot tell us

The [author reports][score] 0.671 mean average precision on the first 500 validation frames after training on 3,712 KITTI frames. The underlying measure uses horizontal center-distance thresholds of 0.5, 1, 2 and 4 m. The author distinguishes it from the [official KITTI 3D overlap evaluation][kitti]. The [training loop][selection] selects the best epoch using the same validation subset. Treat the figure as a model-selection result. The [score floor for evaluation][config] is 0.05 and the default for visualization is 0.30.

Two constructed examples illustrate what the [metric][metric] leaves unmeasured.

1. A box centered 2.4 m ahead with length 4 m puts its nearest face at 0.4 m. Changing its length to 1 m places that face at 1.9 m. The center stayed fixed and AP at the strictest threshold was **1.0**, despite a 1.5 m error at the face.
2. I ranked one matching detection above 49 distant false detections. AP was **1.0 at all four thresholds**, while precision at the display threshold was **2%**. After full recall, further false detections add no recall area. This is expected for this metric and says nothing about the trained model's actual false-positive rate.

For spoken warnings, measure time to first audible cue, missed sustained close intervals, false announcements per minute of independently labeled negative footage, and whether the named side and band stay correct. The present indoor reference tiles cannot establish object-level recall or false alarms per minute.

### Reproducibility issues found by inspection

- The [video panel][panel] hardcodes the example metrics, model size and class labels, while its [end card][card] reads a neighboring metrics file. The [drive check][split] excludes known training matches but does not prove membership in the checkpoint's evaluated subset. This does not establish leakage. Generate both displays from a single checkpoint-bound evaluation manifest with explicit split IDs.
- The [evaluation CLI][overrides] accepts overrides before loading weights. Reordering classes without changing their count can silently change the meaning of output channels. Check class order and geometry against checkpoint metadata.
- [Training][training] applies the freeze schedule and reduced learning rate to [the same backbone modules][camera] even when initialization from pretrained weights is disabled. In a short custom run the randomly initialized backbone could stay frozen throughout. Gate this behavior on the initialization actually used.
- [Classes with zero ground truth][metric] receive undefined AP and are omitted by the mean. With no evaluable classes an undefined score cannot beat the best score, yet the [loop][selection] still opens `best.pt`. Reject an unevaluable split and use a fresh run directory.

## What the 36 indoor recordings reveal

All counts here use [the saved v7 observations](../experiments/stereo_v7/results/comparison.json) from [ETH3D indoor sequences](https://eth3d.ethz.ch/slam_datasets) and [multi-camera data](https://eth3d.ethz.ch/datasets). The reference is a [coherent measured tile in the shared view](../experiments/indoor_stereo/eth3d.py). These recordings were used during development. Adjacent pairs and test variants reuse the same scenes.

**Completion and coverage answer different questions.** In the primary replay, 55 of 55 warnings finished, 51 agreed with the reference band throughout, and 23 of 36 recordings had some distance speech. A close reference occurred in 24 recordings, but only 16 had a close warning. Under [simulated processing and speaker delays](../experiments/stereo_v7/results/stress.csv) of 100 ms each, 51 warnings started and three were interrupted.

### How often was a sustained close reading announced?

I grouped consecutive measured depths from 250 to under 500 mm. A missing reference, departure from that band, gap over 120 ms or recording boundary ends a run. Duration runs from the first to the last measured timestamp. A warning counts if it starts in that run. This definition excludes a word already playing at entry. The rows below overlap.

| Minimum duration | Intervals | Any stable close estimate | “Close” started | Finished within interval | Median start delay when spoken |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.5 s | 73 | 51 | 31 | 30 | 295 ms |
| 1 s | 39 | 33 | 22 | 22 | 424 ms |
| 2 s | 21 | 17 | 14 | 14 | 369 ms |

Of the **17 one-second-or-longer intervals without a new close warning**, six were inactive throughout and eleven contained a stable close estimate. The [decision log](../experiments/stereo_v7/results/decisions.csv) shows tentative readings, startup or loss notices, repeat timing and end-of-session holds. Some holds suppress repeated warnings about the same surface. These 17 intervals differ from the 17 previously silent v6 recordings. A run can span different objects or split one object at a band boundary. The delays use the replay clock and exclude device and speaker latency.

### What blocked the 13 recordings without any distance speech?

Six of the 13 contained a total of 860 measured-close pairs. **753 of those 860 pairs occurred outside active monitoring**. Of these, 670 came after a stop, 76 during startup and seven during a temporary gap. Among the 107 active pairs, 69 lacked a match, 18 lacked consensus, eight reported a farther band and 12 reached the correct close band. None of the 12 resulted in a spoken close warning.

I separately tested the idea of starting a fresh speech session after exposure returns. Across the eight recordings that stopped, I tried one new scheduler per recording at the first opportunity after 0.5, 1 or 2 seconds of continuously acceptable exposure. The trigger used only exposure and timestamps. The measured references were reserved for scoring. I kept the stored matcher output and reset the speech and exposure state. This cannot reproduce a hardware camera restart.

**No previously silent recording gained a complete warning in any variant.** In Desk with lights switching, all three variants attempted a middle range at camera pair 418. The phrase was cut short each time. Three dark recordings never met even the shortest exposure condition. The original one-session scores above are unchanged. This result argues against enabling automatic restart based solely on brightness.

### Why the speaker should still avoid left and right

Across 790 dim pairs with a measured close edge, 154 had a stable close reading on that side. Only 52 passed the [local position and depth check](../experiments/edge_bench/replay.py). Three warnings started while a dim edge was measured close. Two selected the same side, and **none of the three passed the local check at onset**. The cases were Plant 4 at index 35 and Foreground occlusion at indices 112 and 214. All three got the distance band right. The small sample and imperfect reference do not prove the selected patches belonged to different objects. They give no basis for speaking a direction.

## What to borrow, in priority order

1. **Build a calibration and failure viewer.** Adapt the idea behind the [camera-to-LiDAR transforms][geometry] and [projection tests][geometry-test]. Overlay both raw and rectified camera views, the shared region, the selected patch in both views, its measured reference and the reason for speech or silence. Mark missing, occluded and out-of-view regions explicitly. Test paired corner coordinates, including near, tilted and edge targets. Sorting each axis independently can hide incorrect corner pairing.
2. **Score the warning policy on new scenes.** Record separate, labeled, stationary sessions for each chair setup. Measure the camera origin relative to the footrests and outer envelope on each one. Keep scenes from the same room and session together when splitting development and evaluation data. Include periods with no nearby target, exposure transitions, thin legs, multiple surfaces, edges and loss of one camera. Report audible delay and interruptions separately from detector error.
3. **Explore a small top-down diagnostic map offline.** Project only verified stereo patches with timestamps, uncertainty and an unknown state. Resolve collisions by preserving multiple depths or marking ambiguity. Compare the result against the existing nearest-patch baseline using the same replay clock. Never equate an unobserved cell with free space. A box-center heatmap would not be a clearance map.
4. **Keep semantics optional.** The [standalone single-camera experiment](standalone.md) and [external depth-camera bench](live-depth.md) already separate appearance and geometry. Giving the upstream network a cloud reconstructed from the same stereo images would inherit the same blind regions and add a different point distribution and missing reflectance. It would need indoor data, new labels, retraining and an independent reference sensor for evaluation. There is no evidence here that adding that network would improve the two chair setups.

### Engineering strengths worth keeping in mind

The external project makes the [sensor geometry][geometry], [grid and classes][setup] and [decode rules][decode] easy to inspect. Its [tests][modeltest] exercise target inversion, metric behavior and gradient flow into both streams. Its [raw drive reader][raw] is appropriate for paired files. It assumes synchronization from the dataset. A device integration would still need the live checks above. The [code license][license] and dataset terms are separate. The review uses synthetic fixtures and existing Wheelchair-Bot observations only.

## Reproduce the checks

The Mac replay does not need PyTorch. The separate upstream probes below use a Linux CPU environment. The review used Python 3.11.15, PyTorch 2.6.0+cpu, torchvision 0.21.0+cpu and NumPy 2.4.6. No pretrained downloads are needed for the checks. Start at the Wheelchair-Bot root and choose a fresh directory for the external checkout.

```sh
review_dir=$(mktemp -d)
git clone https://github.com/rezatorabi13/Autonomous-driving.git "$review_dir/upstream"
git -C "$review_dir/upstream" checkout --detach cc453308c3a13b27dd9c006bb7ece3c227d863cd
python3.11 -m venv "$review_dir/venv"
"$review_dir/venv/bin/python" -m pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cpu
"$review_dir/venv/bin/python" -m pip install -e "$review_dir/upstream[dev]"
(cd "$review_dir/upstream" && "$review_dir/venv/bin/python" -m pytest -q)
"$review_dir/venv/bin/python" experiments/fusion_review/probe.py
```

Use the Wheelchair-Bot development environment with the stereo extra for the second part. The replay tests use the saved CSVs, reference files and archived audio. The analysis writes temporary audio outside the source tree and prints JSON. It does not open a camera or play speech.

```sh
python -m pytest -q --no-cov experiments/stereo_v7
python -m experiments.fusion_review.indoor
```

[source]: https://github.com/rezatorabi13/Autonomous-driving/tree/cc453308c3a13b27dd9c006bb7ece3c227d863cd
[score]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/README.md#L42-L60
[config]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/configs/default.yaml#L39-L43
[camera]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/models/camera.py#L24-L44
[projection]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/models/detector.py#L17-L30
[fusion]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/models/detector.py#L80-L112
[pillar]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/models/lidar.py#L24-L29
[filter]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/data/kitti.py#L187-L219
[cache]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/data/kitti.py#L222-L234
[targets]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/data/dataset.py#L60-L78
[decode]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/postprocess.py#L12-L34
[metric]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/metrics.py#L8-L54
[backbone]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/models/detector.py#L39-L53
[grid]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/config.py#L22-L38
[index]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/geometry.py#L28-L42
[selection]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/engine.py#L146-L171
[training]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/engine.py#L91-L126
[overrides]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/scripts/evaluate.py#L26-L35
[panel]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/scripts/make_video.py#L194-L218
[card]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/scripts/make_video.py#L277-L298
[split]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/scripts/make_video.py#L58-L75
[video-box]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/scripts/make_video.py#L96-L109
[video-grid]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/scripts/make_video.py#L131-L144
[kitti]: https://www.cvlibs.net/datasets/kitti/eval_object.php?obj_benchmark=3d
[geometry]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/data/kitti.py#L116-L159
[geometry-test]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/tests/test_geometry.py#L19-L36
[raw]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/src/kitti_fusion/data/raw.py#L61-L74
[setup]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/configs/default.yaml#L2-L22
[license]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/LICENSE
[modeltest]: https://github.com/rezatorabi13/Autonomous-driving/blob/cc453308c3a13b27dd9c006bb7ece3c227d863cd/tests/test_model.py#L26-L96
