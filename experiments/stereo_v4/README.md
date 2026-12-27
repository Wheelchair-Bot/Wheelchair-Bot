# Stereo tracking and speech across 36 indoor recordings

[Interactive comparison](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v4/) · [Listen to the warning previews](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v4/#warnings) · [Standalone testing kit v4](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/download/stereo-bench-v4/Wheelchair-Bot-stereo.zip)

**Stationary, unoccupied bench research only.** The updated software completed all 46 distance warnings it started. It gave no distance warning in 21 recordings and missed most close surfaces at both dim edges. Silence cannot establish clearance. No physical comma, speaker or wheelchair was tested.

[Compare v3 and v4](results/comparison.json) · [All sessions and speech events](results/summary.json) · [Warning log](results/warnings.csv) · [Per-pair decisions](results/session.csv) · [Bench instructions](../../docs/stereo.md)

## Listen offline

Unzip `indoor-comparison.zip` and open `report.html` with both audio folders beside it. Select a recording or jump to the next dim edge example. Each transcript button plays from that point in the original timeline. Drag the slider or use the arrow keys to inspect both estimates against the measured distance. The timeline continues after a session stops so missed opportunities remain visible.

In **Plant 2**, the old “Close” started at 2.10 s and stopped after 111 ms. With earlier confirmation the new word began at 1.70 s and played for 457 ms. The nearest infrared tile was 429 mm at onset and briefly left the close band during playback. In **Foreground occlusion**, the new replay completed words at 4.17 and 7.89 s. It never started the old 14.93 s fragment. The scheduler can defer a questionable start or remain silent.

## Results

We processed 22,688 synchronized pairs (867 seconds) from the [first 14 sessions](../indoor_stereo/README.md) and [additional 22](../edge_bench/README.md). We used original images without inserting obstacles, mirroring views or repeating frames. Both sets informed development. A separate set is needed to estimate performance on new scenes.

| Speech measurement | Published v3 | Updated v4 |
| --- | ---: | ---: |
| Finished distance warnings, first 14 | 26 / 26 | 26 / 26 |
| Finished distance warnings, additional 22 | 7 / 17 | 20 / 20 |
| Finished distance warnings, combined | 33 / 43 | 46 / 46 |
| Finished “Close” | 19 / 25 | 32 / 32 |
| Finished warnings that started in dim light | 2 / 8 | 9 / 9 |
| Matched the nearest reference band at onset | 40 / 43 | 45 / 46 |
| Matched throughout the finished phrase | 31 / 33 | 37 / 46 |
| Sessions with any distance speech | 16 / 36 | 15 / 36 |
| Sessions stopped for exposure | 20 / 36 | 13 / 36 |

The number of complete phrases that agreed throughout rose, while the proportion fell. At 19.685 s in **Boxes**, both versions said “Close” at 486 mm while the nearest infrared tile was at 504 mm. The other eight v4 disagreements began in the measured band. The reference can change or disappear mid-phrase. In v4, Terrains 6/7, Scale change and Plant scene 2 lost distance speech, while Plant 3 and Einstein global light changes 2 gained it. All v4 startup, unavailable and end notices also finished. These are checks of 48 kHz software samples. They cannot establish intelligibility, device speed or physical speaker performance.

| Coverage on the same pairs | v3 | v4 |
| --- | ---: | ---: |
| Same band as nearest reference at 25 cm to 2 m | 5,436 / 20,364 | 6,429 / 20,364 |
| Stable close estimate when nearest measured close | 1,266 / 4,320 | 1,806 / 4,320 |
| Same check in dim light | 136 / 1,233 | 259 / 1,233 |
| Both consecutive close pairs estimated close | 1,140 / 4,123 | 1,604 / 4,123 |
| Stable close on measured dim left edge | 5 / 452 | 27 / 452 |
| Stable close on measured dim right edge | 17 / 492 | 71 / 492 |
| Stricter local match on dim left edge | 4 / 452 | 9 / 452 |
| Stricter local match on dim right edge | 7 / 492 | 23 / 492 |

**Tradeoffs.** When the nearest tile was close, farther estimates fell from 59 to 44. Another 2,470 close pairs had no stable v4 estimate. Close estimates when the nearest reference tile measured at least 500 mm rose from 69 to 151. Of those 151, 109 lacked a usable reference at the selected patch and 40 had a close local reference. A small foreground patch can differ from the nearest supported tile. Across all in-range references, farther-band errors rose from 185 to 228 and closer-band errors from 104 to 190 as stable coverage rose from 5,725 to 6,847. Local median and 95th-percentile absolute errors were 6 and 28 mm in both runs on different subsets with usable patch references.

The adjacent-pair comparison measures coverage over time. It cannot identify individual objects. Given a first correct close estimate and two close reference pairs, the second estimate was missing in 155 / 1,759 v4 cases versus 98 / 1,238 in v3. Frames from one recording are correlated. The 154 dim pairs with close surfaces at both edges count toward both sides. Just 43 were active in v4, and one distance warning began during them. The system reports one surface at a time and never announces a side.

## What the test measures

* A close surface is 250–499 mm along the optical axis from the camera. The other bands are 500–999 and 1,000–2,000 mm. Three consecutive same-band estimates must agree within 10%. Each session gets one attempt with eight seconds for startup. A rejected exposure at least 600 ms after the last usable pair stops the session. All relevant reference pairs count, including warmup and stopped intervals.
* The tracker uses a small appearance patch for up to 120 ms between observations. It checks both cameras again before reporting a new depth. A missing or rejected pair clears the association. During speech, a brief change of patch can spare the short word “Close” without retaining an estimate. Confirmed band changes, persistent loss and faults can still cancel speech.
* In 32 sessions, separate active infrared cameras provide approximate measurements. The other four use laser references from two simultaneous lens pairs in each of two rooms. Laser rectification changes per frame, so each pair gets a fresh matcher without transferring an appearance patch. The laser rooms have no supported close tiles. Measurements are read after stereo inference and never used to schedule warnings.
* We applied the [two-edge method](../edge_bench/README.md#measurement-and-replay) to both versions on all 32 infrared sessions. Dim means each full grayscale frame averages below 38/255 after rounding to one decimal. Left means columns 0–79 in camera 1 and right means 320–399 in camera 2 of the 400-pixel rectified views. This differs from the original first study's single-camera analysis. An edge hit needs a close reference and stable close estimate with the chosen patch on that side. A local hit additionally requires a center within eight pixels on both axes and an estimate within 10% of a valid close 3 × 3 reference. Reference tiles can include floors or walls and miss thin objects. Infrared measurements can have holes and registration errors.
* For the baseline we use saved v3 decisions and audio. We check frame indices, timing, brightness, shared image area and nearest reference against v4. For the first ten infrared runs we project the saved v3 patch into camera 2 using its own raw estimate and the rig calibration. No v4 detection is used to reconstruct a v3 estimate.

## Reproduce from the repository root

Use Python 3.11. The image run used NumPy 2.4.6 and OpenCV 4.13.0.92. To replay the saved observations, check the resulting audio samples and build the interactive comparison without downloading footage, run

```sh
python -m pip install -e '.[stereo,dev]'
python -m experiments.stereo_v4.replay
python -m experiments.stereo_v4.report
python -m pytest -q --no-cov experiments/stereo_v4/test_replay.py src/tests/test_stereo*.py
```

Open `dist/stereo-v4/report.html` or extract `dist/stereo-v4/indoor-comparison.zip`. The archive contains the page, 72 complete session files, summary tables and this guide. Individual raw observation CSVs are in the repository's `experiments/stereo_v4/results` directory. Join them to `session.csv` by name and zero-based index. Only rows marked `live` feed the range estimator.

For a full v4 image rerun, check out commit `f8de553` in a separate worktree. The measurement script imports the detector from the active checkout. For the [v5 study](../stereo_v5/README.md), use its separate output folder. For v4, use the archive download and SHA-256 verification blocks in the two earlier studies. Keep the [32 first-set archives](../indoor_stereo/inputs.sha256) in `dist/indoor-stereo` and the [66 additional archives](../edge_bench/inputs.sha256) in `dist/edge-bench/source`. Use the commands below in place of the earlier measurement commands. Laser extraction requires system libarchive.

```sh
python -m pip install libarchive-c==5.3
python -c "from experiments.indoor_stereo.videos import ROOMS, SOURCE, unpack; [unpack(SOURCE, r) for r in ROOMS]"
python -m experiments.stereo_v4.measure --workers 4
python -m experiments.stereo_v4.replay
python -m experiments.stereo_v4.report
```

To prepare the public version after replay and the offline report, use FFmpeg with libmp3lame. The preview joins unedited excerpts of Plant 2 from each version with v4 excerpts from Trashbin, Boxes and Foreground occlusion. The WAV preserves the original samples within each excerpt. The MP3 is a compact listening copy. The [transcript](../../media/stereo-v4/warnings-preview.txt) marks every edit and warning.

```sh
python -m experiments.stereo_v4.preview
python -m experiments.stereo_v4.report --pages
(cd dist/stereo-v4/pages && sha256sum --check --quiet checksums.sha256)
python -m pytest -q --no-cov experiments/stereo_v4
```

Review the generated files in `dist/stereo-v4/pages` before copying them to `media/stereo-v4`. The hosted report loads the original v3 WAVs from the two existing study directories. Follow the [Pages instructions](../../media/README.md#github-pages) to test the full site and ship the kit.

The archived v3 replays use a frozen copy of the earlier speech rules. To reproduce v3 from images, use a separate checkout of commit `d20ab02`. The live matcher in this checkout implements v4.

Source credit goes to Thomas Schöps and colleagues for [ETH3D SLAM](https://eth3d.ethz.ch/slam_datasets) and [ETH3D multi-camera data](https://eth3d.ethz.ch/datasets). The data and derived comparison are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
