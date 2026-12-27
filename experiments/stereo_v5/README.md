# Why 21 indoor replays had no distance warning

[Interactive comparison](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v5/) · [Listen to the new warnings](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v5/#warnings) · [Download the v5 testing kit](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/download/stereo-bench-v5/Wheelchair-Bot-stereo.zip)

**Stationary, unoccupied bench experiment only.** The updated software gave a distance warning in 19 of 36 recordings, up from 15. It missed most close surfaces at both dim edges. Silence cannot establish clearance. These tests used recorded ETH3D images on a host computer. No physical comma 3X, comma four, speaker or wheelchair was tested.

[Recording diagnoses](results/diagnosis.csv) · [Decision for each pair](results/decisions.csv) · [Warning events](results/warnings.csv) · [Comparison](results/comparison.json) · [Session details](results/summary.json)

## Why the earlier version held back

We reproduced all 36 v4 audio tracks byte for byte, then traced the first rule that prevented a warning at each camera timestamp. A recording can contain startup, unavailable and end messages without any distance speech.

| What happened in v4 | Recordings | Evidence |
| --- | ---: | --- |
| No usable exposure | 3 | Sofa dark 2, Boxes in darkness and Plant in darkness timed out at eight seconds. |
| Only 50 cm to 2 m readings stabilized | 15 | Of 1,576 stable samples, 1,302 were still settling and 210 needed longer after a gap or a patch change. Patch movement, threshold checks, variation or message spacing blocked the other 64. |
| A reading under 50 cm stabilized but speech was held | 3 | In Cables 3, eight samples arrived during startup and one was tentative. Plant 1 had two tentative samples. Mannequin head in motion had eight. The tentative check comes before testing whether the audio channel is available. |

Twelve of the 21 sessions eventually stopped for exposure. This overlaps the categories above. Ten of the 21 had no **measured** close tile in the shared view. An infrared reference can have holes. Absence of a close tile does not rule out an obstacle.

Across these same 21 recordings, the independent measurements identified 1,288 close pairs. The main loss was before speech scheduling. In v4, 1,034 pairs were at or after an exposure stop, 116 were warming up and 17 had a temporary exposure rejection. The test makes one continuous attempt without restarting after a fault.

| Outcome for the same 1,288 close pairs | v4 | v5 |
| --- | ---: | ---: |
| Outside usable exposure time | 1,167 | 927 |
| Live, no valid stereo match | 79 | 114 |
| Live match without three consistent readings | 17 | 53 |
| Stable estimate in a farther band | 7 | 10 |
| Stable close estimate | 18 | 184 |

The decision log records a start only on its first pair. A hold can occur while an earlier clip plays. In the diagnosis table, `longest_s` is the elapsed time between the first and last samples of the longest continuous run of stable estimates. The `near_` columns count the close subset of each speech hold. Join the logs to the observation CSVs using the recording name and zero-based index. Only live rows feed distance estimates to the speaker.

## What changed

* The exposure check looks for dispersed, textured corners in real midtones when coarse averaging loses small details. This can admit usable shadowed frames before the timeout without restarting a stopped session. Calibration and timing limits remain unchanged.
* An extra search checks 14 × 14 patches near both edges of the shared view. It requires strong agreement on disparity, texture in both images and a unique reciprocal match on the same row. It cannot see a surface visible to only one camera.
* Three consecutive fresh distances still have to agree within 10% and occupy the same band. Sustained far measurements can now qualify despite earlier changes of patch. A continuous approach across 1 m can establish a middle range after a loss notice. A trend toward the close band can veto this early phrase. A recent, receding close repeat after a loss waits for more evidence. No gaps count toward the continuous track, no predicted range is spoken and the cancellation checks still apply. See the [bench guide](../../docs/stereo.md).

## What changed in the audio

| Previously silent recording | New speech starts | Measured at onset |
| --- | --- | --- |
| Mannequin head in motion | “Close” at 12.90 s | 434 mm |
| Desk in fast motion | “Close” at 15.37 and 20.39 s | 455 and 433 mm |
| Terrains 67 | “One to two meters” at 3.69 s | 1,080 mm |
| Plant, sofa and table | “Half a meter to one meter” at 8.59 s | 914 mm |

All five additional warnings agreed with the measured band throughout playback. Both close examples came after the original exposure stops at about 10.36 s. Four earlier “Close” warnings moved forward by 74–111 ms and one moved back by 37 ms. All 46 earlier warnings retained their words and whole-phrase agreement result.

| Speech and exposure | v4 | v5 |
| --- | ---: | ---: |
| Recordings with distance warnings | 15 / 36 | 19 / 36 |
| Completed distance warnings | 46 / 46 | 51 / 51 |
| Completed close warnings | 32 / 32 | 35 / 35 |
| Completed warnings starting in dim light | 9 / 9 | 9 / 9 |
| Agreed with nearest band at onset | 45 / 46 | 50 / 51 |
| Agreed throughout | 37 / 46 | 42 / 51 |
| Exposure stops | 13 | 9 |

**Seventeen recordings still had no distance warning.** Completion only means the software rendered the full 48 kHz clip. In Boxes, both versions announced “Close” at 486 mm while the nearest measured tile was at 504 mm. Eight other warnings started in the measured band but lacked agreement at some point during playback. The reference can disappear or change during speech.

## Close edges and distance errors

All 22,688 pairs (867.47 seconds) were processed from the original stereo recordings. No obstacles were inserted. We used the same exposure clock and [two-camera scoring method](../stereo_v4/README.md#what-the-test-measures) for both versions. Separate active infrared measurements cover 32 recordings. The remaining four use two lens pairs in each of two laser-measured rooms and do not contribute to edge scores. Measurements were used only for scoring after inference. The same recordings informed development, so these results cannot establish performance on new scenes.

| Stable estimate | v4 | v5 |
| --- | ---: | ---: |
| Correct band for nearest measured surface from 25 cm to 2 m | 6,429 / 20,364 | 6,917 / 20,364 |
| Close when nearest measured close | 1,806 / 4,320 | 2,006 / 4,320 |
| Same check in dim light | 259 / 1,233 | 310 / 1,233 |
| Correct on both of two consecutive close pairs | 1,604 / 4,123 | 1,792 / 4,123 |
| Dim left edge, same side | 27 / 452 | 33 / 452 |
| Dim right edge, same side | 71 / 492 | 98 / 492 |
| Dim left edge, stricter local check | 9 / 452 | 11 / 452 |
| Dim right edge, stricter local check | 23 / 492 | 33 / 492 |

Close means 250–499 mm along the camera axis. Dim means both frames averaged below 38 on a 0–255 scale. A side hit needs a close reference and selected close patch in the leftmost fifth of camera 1 or rightmost fifth of camera 2. The stricter check also needs a center within eight pixels on each axis and agreement within 10% of the local 3 × 3 close reference. These are correlated frame pairs, not counts of distinct objects. The software announces one distance band and gives no side or steering instructions.

Both edges were close in 154 dim pairs. Counting each pair once, the same-side result improved from 98 to 131 of 790. In v5, 290 pairs were nearly black (both means at most 2/255), 86 were otherwise inactive, 92 had no match, 99 had no consensus, 11 read farther and 81 selected a different area. Of 131 same-side results, 44 met the stricter local check. Just five warnings started while a dim edge was measured close. A frame-level match does not imply a spoken warning.

**Tradeoffs.** On the 4,320 close pairs, 45 estimates were farther than measured, up from 44, and 2,269 had no stable estimate. Close estimates when the nearest tile was at least 500 mm rose from 151 to 156. Different surfaces may occupy the same image. Of 57 stable results from the new small-patch search, 42 had local depth measurements and all 42 agreed within 10%. Five of the 57 disagreed with the nearest tile. Across the full 25 cm to 2 m comparison, farther-band disagreements rose from 228 to 235 and closer-band disagreements from 190 to 195. Median and 95th-percentile absolute errors at scored local patches remained 6 and 28 mm on different subsets.

## Listen and reproduce

The 15.15-second `new-warnings.wav` preview joins four excerpts in order. Terrains 67 starts the test and reports one to two meters. Plant, sofa and table reports half a meter to one meter. Mannequin head in motion says “Close” once. Desk in fast motion says it twice, with the original pause. These excerpts come from separate scenes.

Extract the complete offline archive and open `report.html` with the `baseline` and `audio` directories beside it. Choose a group, select a recording, then choose a transcript line to play. The time slider shows the measurements, availability and the first deciding rule in each version. Escape pauses playback. The data tables remain usable without a browser.

To rebuild from the saved observations at the repository root, use Python 3.11 with the stereo dependencies. The full image run used NumPy 2.4.6 and OpenCV 4.13.0.92.

```sh
python -m pip install -e '.[stereo,dev]'
python -m experiments.stereo_v5.replay
python -m experiments.stereo_v5.report
python -m pytest -q --no-cov experiments/stereo_v5 experiments/stereo_v4 src/tests/test_stereo*.py
```

The archive is written to `dist/stereo-v5/indoor-comparison.zip`. For the historical v5 image measurement, use a separate checkout of commit `26a2863`. The current detector has changed. In that checkout, follow the source download instructions for the [first 14](../indoor_stereo/README.md) and [additional 22](../edge_bench/README.md) sessions. Install system libarchive and run the following from the repository root. The explicit destination keeps the archived v4 observations intact.

```sh
(cd dist/indoor-stereo && sha256sum -c ../../experiments/indoor_stereo/inputs.sha256)
(cd dist/edge-bench/source && sha256sum -c ../../../experiments/edge_bench/inputs.sha256)
python -m pip install libarchive-c==5.3
python -c "from experiments.indoor_stereo.videos import ROOMS, SOURCE, unpack; [unpack(SOURCE, r) for r in ROOMS]"
python -m experiments.stereo_v4.measure --workers 4 --out experiments/stereo_v5/results
python -m experiments.stereo_v5.replay
python -m experiments.stereo_v5.report
```

## Build the web report

After replay, run the following with FFmpeg and libmp3lame installed. The web version uses the archived v4 audio alongside the v5 tracks, the combined preview, three separate samples and a timed transcript.

```sh
python -m experiments.stereo_v5.report --pages
(cd dist/stereo-v5/pages && sha256sum --check --quiet checksums.sha256)
```

Review the staged files in `dist/stereo-v5/pages` before copying the contents into `media/stereo-v5`. Keep the v4 folder available for baseline playback. Follow the [site build instructions](../../media/README.md#github-pages).

Original imagery and reference measurements by Thomas Schöps and colleagues at ETH3D. [Indoor sequences](https://eth3d.ethz.ch/slam_datasets) · [Multi-camera data](https://eth3d.ethz.ch/datasets) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The archive contains derived measurements and software speech. It omits the original camera images.
