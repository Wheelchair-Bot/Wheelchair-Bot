# Close surfaces and speech in 22 additional indoor recordings

[Explore all 22 recordings](https://wheelchair-bot.github.io/Wheelchair-Bot/edge-bench/) · [Watch the captioned replay](https://wheelchair-bot.github.io/Wheelchair-Bot/#replay) · [Listen to the warning samples](https://wheelchair-bot.github.io/Wheelchair-Bot/edge-bench/warnings-preview.mp3)

**Stationary research only.** Just 7 of 17 distance warnings finished. Only 1 of 7 that began in dim light finished. The software often missed close surfaces, especially at the edges. Silence gives no assurance of clearance. No physical comma 3X, comma four, wheelchair or speaker was tested.

[All results](results/summary.json) · [Every distance warning and cutoff](results/warnings.csv) · [Exposure and stable readings per pair](results/session.csv) · [Source archive checksums](inputs.sha256)

We held the detector, exposure rules, warning policy and audio assets at [stereo-bench-v3](https://github.com/Wheelchair-Bot/Wheelchair-Bot/tree/f245cd16b2b3a01acae3aa882aa5b19db901c36a). The [earlier 14 sessions](../indoor_stereo/README.md) informed its development. These 22 recordings were new to the test. The new sample deliberately includes darkness, changing lights, close approaches, clutter and occlusion. Some rooms and subjects recur. The counts describe repeated views of surfaces, not independent hazards or a random sample.

## Close surfaces at each edge

Of 15,136 synchronized pairs over 559 seconds, 9,931 were dim. Both whole-image grayscale means rounded to one decimal had to fall below 38 on a 0–255 scale. This brightness measure includes blackouts and does not measure illumination in lux. Close means 250–499 mm along the camera's optical axis.

| Edge and lighting | Close reference pairs | At or after stop | Active | Stable close anywhere | Close at this edge | Local match | “Close” starts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Left, dim | 402 | 305 | 73 | 9 | 1 | 1 | 0 |
| Right, dim | 444 | 271 | 130 | 40 | 17 | 7 | 2 |
| Left, all | 1,056 | 653 | 361 | 86 | 2 | 1 | 2 |
| Right, all | 1,213 | 668 | 491 | 143 | 66 | 9 | 6 |

Active pairs passed exposure while the session was running. The remaining pairs before a stop were warming up or temporarily rejected. The “Close” starts column counts starts while a close surface was present on that side, even if the software selected another patch. Only one of the two dim right starts selected a patch on that edge. The voice gives a distance band without announcing a side.

* We scored each edge independently. A total of 557 pairs had close surfaces on both sides across all lighting conditions. Dim pairs are a subset of the all-lighting rows.
* In dim light, 714 distinct pairs had a close surface at either edge across 14 recordings. Of these, 132 had close surfaces on both sides at once. Only 20 of those passed exposure during a running session. Four had a stable close reading anywhere. No distance warning began during these 132 pairs. One already in progress in Plant 4 overlapped them and ended 14.5 ms early.
* Exposure failure stopped 15 sessions. Boxes in darkness and Plant in darkness never passed exposure. Excluding both, the dim results were 1 of 154 left and 17 of 324 right for a stable close reading on the measured side.
* Across the entire view, 2,273 of 13,582 pairs with a nearest reference from 25 cm to 2 m had a stable estimate. Of these, 2,059 matched the reference band, 134 were farther and 80 closer. In dim conditions the nearest surface was close in 1,113 pairs and the stable estimate was close in 93.
* Where both a stable estimate and a local reference existed, the median absolute error was 7 mm and the 95th percentile was 32 mm. These 1,852 comparisons omit most pairs and can concern a different surface from the closest one.

## Listen for the interruption

Ten recordings produced distance speech. The initial band matched the nearest reference for 15 of 17 starts. Six of the seven complete phrases agreed throughout playback. The short “Close” clip finished 6 of 12 times. At the ten cutoffs, five new readings changed bands, three pairs lacked a depth match, one failed exposure and one lost agreement within the same band. Cancellation can guard against stale advice. Even the 14.5 ms missing from the end of one clip counts as incomplete here. Audio completion measures samples, not intelligibility.

* [Plant 3, pair 19](results/plant_3.csv) at 0.70 s had a left reference of 463 mm and a stable reading of 469 mm during startup. No distance warning began in this session.
* [Foreground occlusion, pair 116](results/foreground_occlusion.csv) at 4.28 s had a right reference of 409 mm, nearest surface of 406 mm and a stable reading of 407 mm. The whole word “Close” played.
* At 14.93 s in the same recording, pair 405 started “Close” at 433 mm. Pair 406 selected a different patch at 926 mm while the nearest reference was still 414 mm. Playback stopped after 1,769 samples, about 37 ms. This second warning was away from the edges.

## Measurement and replay

1. Thomas Schöps and colleagues provide [ETH3D SLAM recordings](https://eth3d.ethz.ch/slam_datasets) and [camera and depth documentation](https://eth3d.ethz.ch/slam_documentation). Separate active infrared cameras supply approximate depth registered to camera 1. Occlusions, registration error and missing samples limit this reference. The software saw the original stereo pairs after grayscale conversion and the existing geometric preparation. No inserted objects, mirrored views or repeated test frames were used.
2. The [existing ETH3D adapter](../indoor_stereo/eth3d.py) checks timestamps and uses the calibrated rig on a 400 × 240 grid. The detector runs before scoring. At close range camera 1's rightmost fifth contained zero qualifying close tiles in geometric overlap. We used columns 0–79 of camera 1 for the left and 320–399 of camera 2 for the right. These are two image edges on the same rig, with different geometry from the earlier single-view analysis. They do not establish full coverage of either camera or a wheelchair's sides.
3. For scoring only, project shared infrared samples to camera 2 using x₂ = x₁ + 340 × |baseline in mm| / depth in mm. Round to the nearest pixel, retain the closest sample on collision and leave holes empty. Project the detector's chosen patch separately using its own raw estimate. The closest 16 × 16 tile per side needs at least 75% of its pixels within 6% of the valid median. Tiles can include walls or floors and miss small objects.
4. The stable estimate is the median of three consecutive readings in one band with maximum at most 1.1 times minimum. An edge match additionally requires the current selected patch on that side. A local match also requires a center within eight pixels on each axis of that nearest tile, a close 3 × 3 patch reference with seven agreeing samples and a stable estimate within 10% of it.
5. [The v3 replay](../indoor_stereo/replay.py) uses original times, up to eight seconds for startup and no restart after a stop. A rejected pair at least 600 ms after the last good exposure ends an active session. The saved raw observations include diagnostics after a stop. Only active observations feed the distance logic. We verified each 48 kHz warning against its full waveform or exact prefix. The MP4 uses the software output with original gaps, encoded to AAC, with pictures and captions rounded to 30 Hz. Use the WAV files for exact timing. Device throughput, audio buffering and audibility remain untested.

## Reproduce

For v3 image processing, use a separate checkout of `d20ab02`. The saved observations below still replay with the archived v3 speech rules. See the [36-session comparison](../stereo_v4/README.md) to test the updated matcher and speech together.

From the repository root, use Python 3.11. The run used NumPy 2.4.6 and OpenCV 4.13.0.92. To reconstruct all speaker WAV files and the tables from the saved observations without downloading footage, run

```sh
python -m pip install -e '.[stereo,dev]'
python -m experiments.edge_bench.replay
python -m pytest -q --no-cov experiments/edge_bench/test_replay.py
```

For a full repeat including image inference, fetch the 66 input archives into the ignored output folder. Allow about 12 GiB for downloads. The manifest contains checksums of the files used here. For the video, install FFmpeg with libass, libx264, AAC and the Lato font.

```sh
mkdir -p dist/edge-bench/source
(
  set -e
  cd dist/edge-bench/source
  while read -r hash file
  do
    curl -fL --retry 3 -o "$file" "https://eth3d.ethz.ch/data/slam/datasets/$file"
  done < ../../../experiments/edge_bench/inputs.sha256
  sha256sum -c ../../../experiments/edge_bench/inputs.sha256
)
python -m experiments.edge_bench.measure --workers 4
python -m experiments.edge_bench.replay
python -m experiments.edge_bench.report
python -m experiments.edge_bench.video
```

Open `dist/edge-bench/report.html` locally for the 22 audio tracks, 30 original stereo still pairs, transcripts and frame readings. The same folder contains `foreground-occlusion.mp4` and the uncompressed files in `audio/`.

ETH3D imagery and data, derived results, the compiled report and annotated replay are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The report and replay combine the original imagery with Wheelchair-Bot measurements, captions and software speech.

## Build the web report

After the full image replay and video build above, use FFmpeg with libmp3lame for the combined preview. The preview builder checks the source audio against the reviewed transcript. It preserves the original samples within each excerpt. The three WAV clips cover 0–5.20 s of Foreground occlusion, 2.10–4.70 s of Mannequin face 2 and 14.50 s through the end of Foreground occlusion. Only the combined MP3 is compressed.

```sh
python -m experiments.edge_bench.preview
python -m experiments.edge_bench.report --pages
(cd dist/edge-bench/web && sha256sum --check checksums.sha256)
cp -a dist/edge-bench/web/. media/edge-bench/
npm --prefix sim run pages
npm --prefix sim run smoke:pages
```

The web report loads the selected WAV and original stills on demand. The [Pages build](../../media/README.md#github-pages) uses the checked-in copy and verifies its manifest during deployment. Keep original archives and the self-contained HTML in the local output folder.
