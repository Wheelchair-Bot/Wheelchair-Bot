# Indoor model test results

**Keep these predictions in recorded replay.** The applications to powered mobility need measured ranges and a reliably specified goal. Neither has been established by this test. The published stationary object detector is unchanged.

## Recordings and measurements

We used segments 0, 1 and 2 of route `0af8aa6bb58c3281|2023-09-27--19-21-44` in [comma's indoor dataset](https://huggingface.co/datasets/commaai/commabody/tree/16123f8d2cf28e39cf52e0e1bfb5c0e6975287d0). The robot used the driver camera. Its lens, camera height and orientation differ from the forward cameras in the proposed setup. These are three consecutive minutes of one indoor run, with overlapping observations. No wheelchair appears as a test platform.

All 3,600 decoded video frames at 20 Hz had a matching driver encode index. Gyro and wheel telemetry covered 3,572 frames. The first 28 were outside the joint range. We used the [recording's openpilot revision](https://github.com/commaai/openpilot/tree/bc6c6421a99da5a5d7b5ece0da17174646b6a78d) and matching cereal schema. For this robot the driver view looks opposite the positive speed axis. We reversed the speed sign and removed stationary gyro bias over 1.5–5 seconds. Gyro direction was cross-checked against horizontal image motion. Integration estimates short-window motion only. There was no independent obstacle-range reference.

## How well did ViNT anticipate a turn?

We ran the [released ViNT checkpoint](https://github.com/robodhruv/visualnav-transformer/tree/dca79815b704e5aa9c6bdc3082351f9e3b2848c2) on six frames at 4 Hz and a goal image from three seconds later. This gives the model a goal from the very same route. A live application needs a separate goal source, such as a previously recorded route. ViNT's learned time-to-goal value cannot supply obstacle distance.

We compared the bearing of the third predicted waypoint with the bearing obtained by integrating forward speed and gyro heading over the next 0.75 seconds. The time horizon is an experimental assumption. We filtered windows with missing telemetry, low exposure or contrast, reverse speed below −0.05 m/s, or estimated forward displacement under 0.1 m. Both the normal and alternate goal had to pass exposure checks. Of 669 candidate windows, 365 remained. A 15° threshold in either direction defined a turn for this comparison.

| Recorded direction | ViNT left | ViNT straight | ViNT right |
| --- | ---: | ---: | ---: |
| Left | 1 | 38 | 4 |
| Straight | 5 | 280 | 2 |
| Right | 1 | 33 | 1 |

Of the 78 turning windows, ViNT matched 2, predicted straight on 71, and indicated the opposite turn on 5. Overall it matched 282 of 365. Always guessing straight matched 287. Replacing the goal with a frame 30 seconds away, wrapping within the same segment, changed 35 predictions and matched 270 windows. At a 1.5-second evaluation horizon, ViNT matched 237 of 394 windows and always guessing straight matched 244.

| Model cutoff, fixed recorded labels | Matched turns out of 78 | Opposite turns | False turns out of 287 straight windows |
| --- | ---: | ---: | ---: |
| 5° | 33 | 15 | 158 |
| 10° | 9 | 7 | 38 |
| 15° | 2 | 5 | 7 |
| 20° | 0 | 0 | 1 |

These numbers evaluate this particular direction rule and reference, not the accuracy of the whole ViNT navigation stack. The recorded path is not proof of a safe path.

## How stable was Depth Anything V2?

We ran the same [Metric Hypersim Small weights](https://huggingface.co/depth-anything/Depth-Anything-V2-Metric-Hypersim-Small) at three resolutions. The smallest graph processed 720 samples at 4 Hz. The others each processed 180 samples at 1 Hz. An exposure and contrast filter left 179 matched comparisons. Each estimate is the 10th percentile across the middle third of the image from 40% to 65% of the image height. This statistic can include the floor or background and miss narrow objects. It cannot measure distance from footrests.

We compared three illustrative categories, under 1 m, 1 to under 2 m, and no cue. They are not stopping thresholds. All graphs are estimates, including the largest.

| Input vs 826 × 518 | Median absolute gap | 95th percentile gap | Category changed |
| --- | ---: | ---: | ---: |
| 266 × 168 | 1.27 m | 2.93 m | 31 / 179 |
| 448 × 280 | 1.14 m | 3.74 m | 27 / 179 |

In all 18 paired cases where the largest input gave under 1 m, the smallest gave 1 m or more. At 2:51 (segment 2, frame 1020), estimates ranged from 0.62 m to 4.74 m. These gaps measure sensitivity to resizing. They cannot identify which estimate was closer to the physical distance.

## What can run locally?

The [standalone replay kit](README.md) uses ONNX Runtime on CPU. It runs both models on six selected preprocessed examples, including a wrong turn. It can play the recording through the device speaker or render the same phrases to a WAV. The two spoken correct turns were deliberately selected from the two matches. The final disagreement is announced as uncertain using recorded telemetry. This test gives no basis to enable live guidance. The package contains no camera capture or control interface.

Both graphs were checked against their source PyTorch models. We extracted the ZIP and ran all six examples with its own ONNX Runtime libraries under Linux ARM64 emulation (QEMU, Cortex-A72, NumPy 2.2.6, CPython 3.11.18 and 3.12.16). Both rendered WAVs were byte-identical to the desktop run. A separate virtual ALSA test matched all eight sound clips. No physical comma device was available. Emulation cannot determine actual camera latency, thermal throttling, speaker quality or performance on AGNOS.

The [published ZIP](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-replay.zip) has SHA-256 `0abec9e4fa3cd8efff5f7737b9cadcdc6d206fc559a475bcb4be82fe95459316`. Its updated links and notices leave the tested code, models and samples unchanged. The 24.79-second WAV has SHA-256 `cdfd707ee55ada64dea3413ae4d8390b1567be574ba597da8096d8cd11a86c30`. Rebuilding the archive can change timestamps and the ZIP hash.

Next, test the isolated hardware on a stationary bench. Record capture-to-audio delay and dropouts on each device. For distance evaluation collect independently measured reference distances with a calibrated depth sensor or surveyed targets, including thin objects and differing light. Evaluate route suggestions against held-out runs with independently supplied goal photos. Keep these experiments disconnected from the chair and out of occupied use.

[Per-window directions](results/bearings.csv) · [Matched depth estimates](results/depths.csv) · [Middle input comparison](results/medium_vs_reference.csv) · [Counts and alternate horizon](results/summary.json) · [Reproduction](REPRODUCE.md)
