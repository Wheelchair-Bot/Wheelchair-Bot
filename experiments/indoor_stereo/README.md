# Indoor stereo and speech replay

**Stationary bench research only.** The v2 code at [9b5d224](https://github.com/Wheelchair-Bot/Wheelchair-Bot/commit/9b5d22447f4ff4a493a3513d9515d49f5b47cb6a) completed 4 of 14 distance announcements. The only announcement below half a meter was interrupted. These recordings cannot establish safe use on a moving wheelchair, clearance ahead, or performance on either comma model.

[Full summary and speech events](results/summary.json) · [Every session decision](results/session.csv) · [Object spot checks](results/target_checks.csv) · [Input checksums](inputs.sha256)

## What happened

| Reference | Pairs | Nearest tile 0.25–2 m | Of these, active | Stable | Same band | Farther band | Closer band |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Active infrared | 6,748 | 6,383 | 2,408 | 852 | 849 | 2 | 1 |
| Laser scan | 804 | 399 | 399 | 136 | 89 | 47 | 0 |
| Total | 7,552 | 6,782 | 2,807 | 988 | 938 | 49 | 1 |

Repeated observations of the same scene are correlated. These are counts of stereo pairs, not numbers of distinct obstacles. The two laser recordings each have two simultaneous lens pairs. They contribute four of the 14 replays. The [ten single-pair laser checks](laser.json) overlap those videos and are excluded from the totals.

* **Coverage.** Of the 6,782 in-range pairs, 3,975 occurred during warm-up, at an exposure stop or after it. Another 1,819 reached the active session without a stable distance. Among 294 active pairs with a measured surface under 50 cm, 42 gave stable results and 41 were in the correct band. Silence carries no clearance information.
* **Distance.** At the selected patch, the median and 95th percentile absolute errors were 10 and 42 mm across 94 usable laser comparisons. On infrared they were 6 and 22 mm across 795. The other 99 stable results had insufficient local reference. The closest measured surface can differ from the selected patch. For instance, the Terrains 6/7 replay started announcing one to two meters at 8.70 s on an estimate of 1,047 mm. The local scan was 1,006 mm and the nearest supported tile was 969 mm. That phrase was canceled after 0.074 s.
* **Speech.** Three complete range phrases came from gift boxes and one from Terrains 6/7. Their bands agreed with the reference through playback. Of the ten cancellations, six occurred with no raw match on the cancellation frame and four with a changed reading. The desk scene at 5.05 s had a 397 mm estimate and a nearest measured tile at 415 mm. The IR map lacked a usable measurement at the selected patch. “Under half a meter” lasted 0.59 of 1.81 s. Separately, 21 of 22 “Distance unavailable” messages finished.
* **Difficult scenes.** Neither plant recording passed exposure before it ended. The dark sofa timed out after 8 s. The brighter sofa had 498 active pairs and no stable range. The cable scene stopped at 1.44 s, with no stable output. The IR value at the wire cluster can include the tabletop. This experiment provides no evidence that individual cables are reliably detectable.

## Inputs and scoring

The detector saw the original camera images after grayscale conversion and geometric rectification. No obstacle was inserted, no frame was repeated to sustain speech, and no extra brightening was applied. The production low-light and narrow-strip paths remained enabled. The 82 stable observations ending in a strip selection do not identify the object as thin.

1. [ETH3D SLAM](https://eth3d.ethz.ch/slam_datasets) provides synchronized RGB views and a separate pair of infrared cameras with projected texture. [Calibration and depth format](https://eth3d.ethz.ch/slam_documentation) describe the active-stereo estimates registered to the first RGB camera. These measurements are approximate and may contain holes or registration errors. We selected short and long captures of furniture, boxes, plants, cables, a bin, mannequins and a desk, including deliberate lighting challenges. The set is descriptive and was not randomly sampled.
2. [ETH3D multi-camera data](https://eth3d.ethz.ch/datasets) includes the indoor Delivery Area and Terrains videos. The [laser scan reference](https://eth3d.ethz.ch/overview) supplies [per-frame rectified disparity and masks](https://eth3d.ethz.ch/documentation). We use only finite positive disparity and non-occluded pixels. Depth in millimeters equals the published focal length in pixels times baseline in millimeters divided by native disparity. Neither laser scene contained a supported surface below 50 cm. All short-range checks therefore use the infrared reference.
3. Both paths use the production 400 × 240 matcher grid. The SLAM path inverts the supplied camera 2 to 1 transform, retains the common native extent from the top left and uses 340 px focal length so 25 cm is inside the 125 px disparity limit. The negative baseline keeps camera 1 as reference. Nearest-neighbor depth sampling preserves holes. The rectification rotation converts native axial depth to rectified axial depth. Laser frames use their individual calibration and uniform fit to the grid. Reference pixels never enter detection or audio scheduling.
4. A stable reading requires the production three-sample consensus. For local error, compare it to the median of a 3 × 3 window at the latest patch center, with at least seven valid readings within 6% of the median. For scene coverage, independently find the closest 16 × 16 tile with at least 75% of its samples within 6% of its valid median in the shared view. This includes image edges beyond the matcher’s search area. It can include floor or walls and miss thin objects. Distances are along the optical axis from the camera. The [marked points](targets.csv) provide separate native-view context at clip midpoints and two additional plant frames. They are never fed into inference. The reported patch offset is in rectified pixels.
5. Every recording starts with “Stereo test only” on a virtual clock at the first pair. The adapter checks matching timestamps, frozen frames, gaps and production exposure. It models the 8 s startup timeout and stops after the first exposure failure once active. No automatic restart. Raw observations after a stop are diagnostic only. The replay supplies recorded time to the actual StereoAlerts and renders Speaker output at 48 kHz, checking written PCM against each full clip or its exact interrupted prefix. The final frame occupies a median frame interval. Physical capture, processing delay, platform audio buffers, speaker audibility and device temperature are untested.

## Reproduce

Start at the repository root with Python 3.11, the stereo extra and the project installed. The runs used OpenCV 4.13.0.92 and NumPy 2.4.6. Recheck the speech results from the saved CSVs without downloading ETH3D data.

```sh
python -m pytest -q --no-cov experiments/indoor_stereo/test_replay.py
python -m experiments.indoor_stereo.replay
```

The second command writes WAVs in `dist/indoor-stereo/audio/` and refreshes the session and summary files. The scene CSVs include diagnostic raw results even on rejected pairs. Join each with `session.csv` on scene name and zero-based index to recover what was available to the speaker.

To rerun image processing and build the self-contained local report, allow around 10 GB of disk space. The laser reader needs system libarchive and the libarchive-c Python binding. Read the [ETH3D data license](https://creativecommons.org/licenses/by-nc-sa/4.0/) before downloading or sharing. The raw archives and self-contained HTML stay outside Git. The published report includes only the original still pairs used for inspection.

```sh
python -m pip install libarchive-c==5.3
mkdir -p dist/indoor-stereo
(
  set -e
  cd dist/indoor-stereo
  while read -r digest file; do
    case "$file" in
      *.zip) base=https://eth3d.ethz.ch/data/slam/datasets ;;
      *.7z) base=https://eth3d.ethz.ch/data ;;
    esac
    curl -fSL --retry 2 -C - -o "$file" "$base/$file"
  done < ../../experiments/indoor_stereo/inputs.sha256
  sha256sum -c ../../experiments/indoor_stereo/inputs.sha256
)
python -m experiments.indoor_stereo.measure
python -m experiments.indoor_stereo.videos
python -m experiments.indoor_stereo.replay
python -m experiments.indoor_stereo.report
```

Open `dist/indoor-stereo/report.html` locally. Each range phrase links to the original stereo pair at its start. The report includes the uncut software output of each session, including cancellations. [laser.py](laser.py) documents the optional separate single-pair check.

## Publish the web report

[Interactive results](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/) · [Preview and transcript](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/#warnings)

The Pages build loads original PNG pairs and uncut session WAVs on demand. Its short preview uses the full desk recording followed by excerpts from Boxes and Terrains 6/7. All interruptions are preserved. The simulator's Help panel also links to these results.

After replay, run the following from the repository root with FFmpeg installed.

```sh
python -m experiments.indoor_stereo.preview
python -m experiments.indoor_stereo.report --pages
(cd dist/indoor-stereo/pages && sha256sum --check --quiet checksums.sha256)
cp -R dist/indoor-stereo/pages/. media/indoor-stereo/
npm --prefix sim run pages
npm --prefix sim run smoke:pages
```

The [Pages workflow](../../.github/workflows/pages.yml) checks the hosted report, stills, preview files and recordings before deploying the [static build](../../media/README.md#github-pages). Keep full recordings from the original datasets, IR maps, and archives out of the public build.

Source credit goes to Thomas Schöps and colleagues for [ETH3D](https://eth3d.ethz.ch/), including the CVPR 2017 multi-view benchmark and CVPR 2019 BAD SLAM. ETH3D data and the derived report are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
