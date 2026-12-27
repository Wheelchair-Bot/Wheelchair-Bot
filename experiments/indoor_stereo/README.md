# Indoor stereo and speech replay

**Stationary bench research only.** All 26 distance warnings finished in the v3 replay, up from 4 of 14 in [v2](https://github.com/Wheelchair-Bot/Wheelchair-Bot/commit/7f9fa317b43b20356053fdb64e4c7e5805ced4a6). Only 6 of the 14 sessions produced any distance warning. Silence never establishes clearance. These runs did not test a physical comma 3X or four, a wheelchair or safe operation in motion.

[Before and after](results/comparison.json) · [Full summary and speech events](results/summary.json) · [Every session decision](results/session.csv) · [Object spot checks](results/target_checks.csv) · [Input checksums](inputs.sha256)

## What changed

The replay used 7,552 original ETH3D stereo pairs with no inserted obstacles or repeated frames. The same recordings informed the changes and measured their effect. Performance on new recordings may differ. A pair counts as a match below only if the detector produced a stable reading in the same distance band as the nearest supported reference tile. All relevant pairs count toward the denominator, including those without a reading.

| Nearest reference surface | Pairs | Matched in v2 | Matched in v3 | Too far in v2 | Too far in v3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| All, 25 cm to 2 m | 6,782 | 938 | 3,377 | 49 | 51 |
| Dim views | 1,302 | 24 | 356 | 0 | 13 |
| Dim views at either side | 208 | 0 | 53 | 0 | 0 |
| Dim views under 50 cm at either side | 22 | 0 | 3 | 0 | 0 |
| Under 1 m at either side | 787 | 21 | 282 | 42 | 22 |
| Under 50 cm at either side | 436 | 0 | 168 | 1 | 7 |
| Under 50 cm anywhere | 1,956 | 41 | 943 | 1 | 18 |

The rows overlap. “Dim” means both full-frame mean grayscale values were below 38 on a 0–255 scale. The sides are the outer fifths of the 400-pixel rectified view, where the reference tile center falls below column 80 or at column 320 or higher. “Too far” means the reading was in a farther band than the reference. For example, of 436 pairs with a close surface at either side, 168 matched, 7 read too far and 261 had no stable reading. Only 79 matched the band with the selected patch also on that same edge. A band match does not establish that the detector found the same object.

**The footage does not test both sides equally.** All 436 close edge pairs placed the nearest tile on the left. Only one of 787 edge pairs under 1 m placed it on the right. Separate synthetic unit tests exercise both sides. Two “Close” warnings began during those 436 pairs. One distance warning started during the 1,302 dim pairs. Speech waits for sustained evidence and avoids frequent repeats.

**Dim and close at the edge.** All 22 of these pairs came from one recording, Plant 5. At 4.20 s the speaker said “Close” for a surface near the middle. The estimate was 457 mm and the local infrared reference was 452 mm. Later, at 4.57–4.64 s, the nearest reference moved to the left edge. The detector returned the correct band on three successive pairs. The other 19 dim close edge pairs had no stable reading. The speaker did not announce a direction.

* **Lighting and edges.** The exposure check now looks for texture in dim scenes. The matcher can lift shadows in both views together and verify a match at a half-pixel offset when the cameras capture fine detail at different scales. It checks overlapping patches and searches closer to the sides, requiring detail and a matching patch in both cameras. For dim close surfaces, a second check can distinguish a unique horizontal shift even if texture repeats vertically. It requires strong correlation in the same row, agreement in both directions and no competing shift within one row. Surfaces visible to just one lens cannot yield stereo depth.
* **Speech.** The short word comes from the existing “Close on your right” recording, with the direction removed. The startup and two longer range clips use the same voice at a faster tempo. The first close warning after startup or a loss of tracking can use the short word “Close.” A new close reading can also interrupt a less urgent warning. The speaker waits for steadier readings before starting longer numerical phrases after a gap. It can finish a word across a brief dropout without reporting the old distance as a new measurement.
* **Playback.** The bin, gift boxes, desk, second plant recording and two Terrains views produced 13 “Close” warnings, 9 “Half a meter to one meter” and 4 “One to two meters.” All 22 “Distance unavailable” notices and all startup and end messages also finished. In 25 of 26 warnings the band agreed with the reference throughout playback. At 19.685 s in gift boxes, “Close” started at an estimate of 486 mm while the nearest infrared tile measured 504 mm. The local reference was unavailable. By the end of the word the nearest tile measured 459 mm.
* **Remaining gaps.** All 281 dark sofa pairs failed exposure and the session timed out at 8 s. The first plant recording failed exposure shortly after startup. The cable session stopped at 6.34 s after 13 stable readings and no distance speech. Infrared values around the wire cluster can include the tabletop. These results provide no evidence of reliable detection of individual cables.

## What the distances mean

| Reference | Pairs | Nearest tile 0.25–2 m | Of these, active | Stable | Same band | Farther band | Closer band |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Active infrared | 6,748 | 6,383 | 5,312 | 3,199 | 3,140 | 35 | 24 |
| Laser scan | 804 | 399 | 399 | 253 | 237 | 16 | 0 |
| Total | 7,552 | 6,782 | 5,711 | 3,452 | 3,377 | 51 | 24 |

The table narrows from all pairs to those with a reference in range, then to those accepted during an active session and finally to those with a stable reading. One additional stable reading was excluded because the nearest reference tile was outside 25 cm to 2 m. Across the in-range pairs, band disagreements rose from 50 of 988 stable readings to 75 of 3,452. The count increased even as the fraction decreased.

The nearest surface and the patch chosen by the detector can differ. At the chosen patch, median and 95th percentile absolute errors changed from 10 and 42 mm across 94 laser comparisons to 15 and 34.2 mm across 138. For infrared they changed from 6 and 22 mm across 795 comparisons to 5 and 25.3 mm across 2,615. The set of patches with usable readings changed between versions. Local error alone cannot establish coverage.

Repeated observations of the same scene are correlated. Counts describe stereo pairs and can include many views of the same obstacle. The two laser recordings each have two simultaneous lens pairs. They contribute four of the 14 replays. The [ten single-pair laser checks](laser.json) overlap those videos and are excluded from the totals.

## Inputs and scoring

The detector received the original camera images after grayscale conversion and geometric rectification. We applied no additional image enhancement outside the production pipeline. The 17 stable observations ending in a strip selection do not identify the object as thin.

1. [ETH3D SLAM](https://eth3d.ethz.ch/slam_datasets) provides synchronized RGB views and a separate pair of infrared cameras with projected texture. [Calibration and depth format](https://eth3d.ethz.ch/slam_documentation) describe the active-stereo estimates registered to the first RGB camera. These measurements are approximate and may contain holes or registration errors. We selected short and long captures of furniture, boxes, plants, cables, a bin, mannequins and a desk, including deliberate lighting challenges. The set is descriptive and was not randomly sampled.
2. [ETH3D multi-camera data](https://eth3d.ethz.ch/datasets) includes the indoor Delivery Area and Terrains videos. The [laser scan reference](https://eth3d.ethz.ch/overview) supplies [per-frame rectified disparity and masks](https://eth3d.ethz.ch/documentation). We use only finite positive disparity and non-occluded pixels. Depth in millimeters equals the published focal length in pixels times baseline in millimeters divided by native disparity. Neither laser scene contained a supported surface below 50 cm. All short-range checks therefore use the infrared reference.
3. Both paths use the production 400 × 240 matcher grid. The SLAM path inverts the supplied camera 2 to 1 transform, retains the common native extent from the top left and uses 340 px focal length so 25 cm is inside the 125 px disparity limit. The negative baseline keeps camera 1 as reference. Nearest-neighbor depth sampling preserves holes. The rectification rotation converts native axial depth to rectified axial depth. Laser frames use their individual calibration and uniform fit to the grid. Reference pixels never enter detection or audio scheduling.
4. A stable reading requires three consecutive estimates in the same band, with the largest at most 10% higher than the smallest. The bands are 250–499, 500–999 and 1,000–2,000 mm. For local error, compare it to the median of a 3 × 3 window at the latest patch center, with at least seven valid readings within 6% of the median. For scene coverage, independently find the closest 16 × 16 tile with at least 75% of its samples within 6% of its valid median in the shared view. The tile search includes the sides of the shared view independently of the area where the detector can match. It can include floor or walls and miss thin objects. Distances are along the optical axis from the camera. The [marked points](targets.csv) provide separate native-view context at clip midpoints and two additional plant frames. They are never fed into inference. The reported patch offset is in rectified pixels.
5. Every recording starts with “Stereo test only” on a virtual clock at the first pair. The adapter checks matching timestamps, frozen frames, gaps and production exposure. It allows up to 8 s for startup. Once active, each failed exposure becomes a missing observation. If a rejected pair arrives at least 600 ms after the last well-exposed pair, the session stops without restarting. Raw observations after a stop are diagnostic only. The replay supplies recorded time to the actual StereoAlerts and renders Speaker output at 48 kHz, checking written PCM against each full clip or its exact interrupted prefix. The final frame occupies a median frame interval. Physical capture, processing delay, platform audio buffers, speaker audibility and device temperature are untested.

## Reproduce

For v3 image processing, use a separate checkout of `d20ab02`. The saved observations below still replay with the archived v3 speech rules. See the [36-session comparison](../stereo_v4/README.md) to test the updated matcher and speech together.

Start at the repository root with Python 3.11, the stereo extra and the project installed. The runs used OpenCV 4.13.0.92 and NumPy 2.4.6. Recheck the speech results from the saved CSVs without downloading ETH3D data.

```sh
python -m pytest -q --no-cov experiments/indoor_stereo/test_replay.py
python -m experiments.indoor_stereo.replay
```

The replay writes WAVs in `dist/indoor-stereo/audio/` and refreshes the session and summary files. The scene CSVs include diagnostic raw results even on rejected pairs. Join each with `session.csv` on scene name and zero-based index to recover what was available to the speaker.

To refresh the comparison, extract the v2 results from Git and compare them after replay. This checks that frame identities, timing, mean brightness, reference measurements and shared image area agree across both runs.

```sh
mkdir -p dist/indoor-stereo/v2/results
git archive 7f9fa317b43b20356053fdb64e4c7e5805ced4a6:experiments/indoor_stereo/results | tar -x -C dist/indoor-stereo/v2/results
python -m experiments.indoor_stereo.compare dist/indoor-stereo/v2/results
```

To rerun image processing and build the self-contained local report, first extract the v2 results as above and allow around 10 GB of disk space. The laser reader needs system libarchive and the libarchive-c Python binding. Read the [ETH3D data license](https://creativecommons.org/licenses/by-nc-sa/4.0/) before downloading or sharing. The raw archives and self-contained HTML stay outside Git. The report includes only selected original still pairs for visual inspection.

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
python -m experiments.indoor_stereo.compare dist/indoor-stereo/v2/results
python -m experiments.indoor_stereo.report
```

Open `dist/indoor-stereo/report.html` locally. Each range phrase links to the original stereo pair at its start. The report includes the uncut software output of each session, with the original gaps preserved. [laser.py](laser.py) documents the optional separate single-pair check.

## Preview the results locally

The [public results](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/?v=3) and [public preview](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/?v=3#warnings) show the v3 run. Generate the local v3 preview and web report from the repository root after replay and comparison, with FFmpeg installed.

```sh
python -m experiments.indoor_stereo.preview
python -m experiments.indoor_stereo.report --pages
(cd dist/indoor-stereo/pages && sha256sum --check --quiet checksums.sha256)
```

The preview in `dist/indoor-stereo/pages/Indoor-stereo-preview.wav` joins excerpts from Desk, Boxes and Terrains 6/7, preserving the timing within each excerpt. The web report loads original PNG pairs and complete session WAVs on demand.

## Publish a reviewed web report

For a future release, refresh the hosted files and update any version-specific smoke checks before deployment.

```sh
rsync -a --delete dist/indoor-stereo/pages/ media/indoor-stereo/
npm --prefix sim run pages
npm --prefix sim run smoke:pages
```

The [Pages workflow](../../.github/workflows/pages.yml) checks the hosted report, stills, preview files and recordings before deploying the [static build](../../media/README.md#github-pages). Keep full recordings from the original datasets, IR maps, and archives out of the public build.

Source credit goes to Thomas Schöps and colleagues for [ETH3D](https://eth3d.ethz.ch/), including the CVPR 2017 multi-view benchmark and CVPR 2019 BAD SLAM. ETH3D data and the derived report are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
