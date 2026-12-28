# Why the same 17 indoor recordings still have no distance warnings

[Explore all 36 recordings](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/) · [Hear the spoken previews](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/#warnings) · [Download the v6 testing kit](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/download/stereo-bench-v6/Wheelchair-Bot-stereo.zip)

**Stationary, unoccupied bench tests only.** This is an offline replay on a computer. No physical comma 3X, comma four, speaker or wheelchair was tested. Most dim edge targets were missed. Silence gives no assurance of clearance. Do not use the results to decide whether to move.

Open `report.html` in the extracted comparison archive to listen to both versions. Keep the `baseline` and `audio` folders beside it. Choose a group and recording to jump to a recovered estimate or a representative pair. Use the time slider to compare both decisions. The inspector uses the original camera clock even when the test ended early. Escape pauses audio.

[17 recording diagnoses](results/silence.csv) · [All recordings](results/diagnosis.csv) · [Per-pair decisions](results/decisions.csv) · [Spoken warnings](results/warnings.csv) · [Scores](results/comparison.json)

## Where the warnings were lost

We reproduced the published v5 summary and all 36 original audio tracks byte for byte. We then reran image processing and the same speech rules on 22,688 original stereo pairs (867.47 seconds). No obstacles were added. Each recording had one continuous attempt. Opening, loss and end messages are separate from distance speech.

| What happened in the 17 recordings in v5 | Count | Evidence |
| --- | ---: | --- |
| No camera pair qualified for startup in time | 3 | Sofa dark 2, Boxes in darkness and Plant in darkness timed out at eight seconds. |
| Only 50 cm to 2 m distances stabilized | 11 | A patch could register briefly and then move, change band or disappear before a numerical phrase could begin. |
| A close estimate stabilized but speech was held | 3 | Cables 3 overlapped startup. Plant 1 and Mannequin entering the view had only tentative close readings. |

Seven of the 11 recordings with only middle or far readings never had a full second of stable estimates. In the other four, a longer run could still fail the checks after a gap or a change of patch. In Mannequin 4, for example, the first hold was settling on 108 pairs, reacquisition on 105 and patch movement on three.

The three recordings with close estimates show why a stable depth can still produce no speech.

* **Cables 3** had nine close readings between 1.106 and 1.401 seconds. The opening clip ran until 1.682 seconds. Eight were held for that clip and one failed an earlier tentative-distance check.
* **Plant 1** reached 495 mm twice, just 5 mm below the band boundary. The measured distance changed from 496 to 608 mm. Even at the first estimate only 0.369 seconds remained, shorter than the 0.457-second word “Close.”
* **Mannequin entering the view** reached 482–495 mm three times in 74 milliseconds. The selected patch moved from horizontal pixel 224 to 282, beyond the 32-pixel spread check. The readings never lasted long enough to clear the tentative hold.

The first reason for withholding speech across 1,297 stable pairs was settling on 1,084, reacquiring after a gap or patch change on 192, patch movement on four, range variation on three, tentative close readings on six and startup audio on eight. These reasons can overlap. Each pair is counted once, in scheduler order.

Eight of the 17 had no measured close tile. This can also reflect gaps in the reference. Nine had 952 pairs with a measured depth of 250–499 mm. In v5, **828 of the 952 were outside usable exposure time**. Boxes in darkness and Plant in darkness account for 383 of these. All 363 close pairs in Desk with lights switching came after the test had stopped for exposure.

| Outcome on those 952 pairs | v5 | v6 |
| --- | ---: | ---: |
| Warming up, rejected exposure or stopped | 828 | 782 |
| No stereo match during active measurement | 85 | 113 |
| Match without three consistent readings | 18 | 25 |
| Stable estimate in a farther band | 8 | 8 |
| Stable close estimate | 13 | 24 |

In **Approach and retreat**, v6 stayed active through the end and gained all 11 additional correct close readings in this subset. Two overlapped startup, four were tentative and five came too late to fit the word “Close” and the end margin. Its last notice changed from “Distance unavailable” to the test ending. The other 35 audio files were unchanged. Exposure stops in this subset fell from seven to six. Of the 424 dim pairs with a close edge in these 17 recordings, 290 were nearly black. Same-side hits went from one to two, both on the right. Neither passed the stricter local check.

### Could speaking earlier have helped?

After rendering speech we checked each stable sample as a possible start, ignoring start holds except for time to finish. We used the short word for close estimates, the actual numerical clips for other bands, and the playback cancellation checks. We scored the resulting possibilities against the reference only after the decision. Neither future frames nor measured distances feed the detector or scheduler.

* Nine recordings had no start that could finish under these conditions.
* Two others, Cables 3 and Plant and furniture, had possible starts only while the opening message played.
* Six had some unoccupied starts that would match the measured band throughout. The longest uninterrupted run of stable readings leading up to any such start was 0.627 seconds.

In each version 118 individual timestamps could fit a full phrase. Of those, 25 overlapped startup and ten overlapped a loss notice. Only 53 of the remaining 83 agreed with measurements throughout. These windows overlap. They cannot be counted as extra warnings or selected in advance using hindsight. We kept the speech timing, cancellation, calibration and exposure deadlines unchanged.

## What changed in the detector

A finer exposure check looks for small features that survive blurring across multiple areas in dim views. It rejects clipped areas, concentrated glare and unstructured noise. Both cameras must qualify before matching. For dim edges the matcher now checks between grid positions, requires stronger disparity agreement there and checks that shadow texture survives smoothing in both views. Fractional disparities get an additional half-pixel check when there is real image data in the extra column. The new searches leave an existing close estimate in place. See the [bench guide](../../docs/stereo.md) for the checks and limits.

## All 36 indoor recordings

| Outcome on the same inputs | v5 | v6 |
| --- | ---: | ---: |
| Recorded pairs active for measurement | 15,763 | 15,885 |
| Exposure stops | 9 | 8 |
| Nearest measured band matched, 25 cm to 2 m | 6,917 / 20,364 | 6,945 / 20,364 |
| Stable close when nearest measured close | 2,006 / 4,320 | 2,031 / 4,320 |
| Same check in dim light | 310 / 1,233 | 333 / 1,233 |
| Both of two consecutive close pairs correct | 1,792 / 4,123 | 1,812 / 4,123 |
| Dim left, same side | 33 / 452 | 42 / 452 |
| Dim right, same side | 98 / 492 | 101 / 492 |
| Dim left, stricter local check | 11 / 452 | 15 / 452 |
| Dim right, stricter local check | 33 / 492 | 34 / 492 |
| Predicted farther when measured close | 45 | 40 |
| Predicted close when measured at least 50 cm | 156 | 156 |
| Recordings with distance speech | 19 / 36 | 19 / 36 |
| Completed distance warnings | 51 / 51 | 51 / 51 |
| Nearest band agreed at onset | 50 / 51 | 50 / 51 |
| Nearest band agreed throughout playback | 42 / 51 | 42 / 51 |

All 51 warnings retained their timing and words, including 35 close warnings and nine beginning in dim light. Only five began while a dim edge was measured close. In Boxes, “Close” began with a 486 mm estimate and a 504 mm nearest measured tile. Eight more warnings lost agreement or reference coverage during playback. Completion measures software audio rendering.

The 25 newly correct close pairs preserved every previous correct close pair. Two correct middle readings disappeared in Foreground occlusion at pairs 24 and 25 while the software sought new confirmation following a brief close estimate. Across all measured bands, farther disagreements fell from 235 to 230 and closer disagreements stayed at 195. Of 69 stable readings from the small edge search, 53 had local measurements. All 53 were within 10% of that patch. Five of the 69 disagreed with the nearest tile. An accurately measured patch can still be the wrong surface.

Dim means both frames averaged below 38 on a 0–255 scale. The left and right checks use the outer fifth of the first and second camera respectively. A same-side hit requires a measured close edge and a stable close patch there. The stricter check also needs a center within eight pixels on each axis and depth agreement within 10% of the local 3 × 3 reference. These are repeated image pairs. They do not count distinct objects. Speech reports one distance band with no side or steering command.

Counting the 154 pairs with both edges close only once gives **143 of 790** same-side hits, up from 131. Of those 143, 49 passed the stricter check, up from 44. In v6, 290 pairs averaged at most 2/255 in both views, 74 more were inactive, 96 had no match, 98 lacked consensus, seven read farther and 82 selected a close patch elsewhere.

The 32 infrared recordings have edge references. Four recordings from two laser-measured rooms using two lens pairs per room contribute only to the broader test. References have limited coverage. The same data informed development and evaluation. These results cannot predict performance in a new room or on a moving wheelchair.

## Reproduce the comparison

From the repository root with Python 3.11, the saved observations are sufficient to reproduce both audio tracks and the report.

```sh
python -m pip install -e '.[stereo,dev]'
python -m experiments.stereo_v6.replay
python -m experiments.stereo_v6.report
python -m pytest -q --no-cov experiments/stereo_v6 experiments/stereo_v5 experiments/stereo_v4 src/tests/test_stereo*.py
```

The outputs are `dist/stereo-v6/report.html` and `dist/stereo-v6/indoor-comparison.zip`. The per-recording CSV files hold raw observations. Join them to `session.csv` and `decisions.csv` by recording and zero-based index. The `main_hold` column gives the most frequent first reason among close holds, or all holds when there are no close holds. The columns from `full_clip_starts` onward in `silence.csv` describe the retrospective check.

To remeasure v6 from images, use a checkout of `5768e27` with the v6 matcher. Follow the source instructions for the [first 14](../indoor_stereo/README.md) and [additional 22](../edge_bench/README.md) recordings. Install system libarchive. This run used NumPy 2.4.6 and OpenCV 4.13.0.92. Use the explicit destination to keep prior studies intact. Then repeat the replay and report commands above.

```sh
(cd dist/indoor-stereo && sha256sum -c ../../experiments/indoor_stereo/inputs.sha256)
(cd dist/edge-bench/source && sha256sum -c ../../../experiments/edge_bench/inputs.sha256)
python -m pip install libarchive-c==5.3
python -c "from experiments.indoor_stereo.videos import ROOMS, SOURCE, unpack; [unpack(SOURCE, r) for r in ROOMS]"
python -m experiments.stereo_v4.measure --workers 4 --out experiments/stereo_v6/results
```

## Build the web report

After replay, use FFmpeg with libmp3lame installed. The web report compares 36 archived v5 tracks with 36 v6 tracks. The preview joins five unchanged warnings from four v6 replays. The build checks the original speech samples before encoding the MP3 and splitting the three homepage excerpts.

```sh
python -m experiments.stereo_v6.report --pages
(cd dist/stereo-v6/pages && sha256sum --check --quiet checksums.sha256)
```

Review the staged files and copy the contents of `dist/stereo-v6/pages` into `media/stereo-v6`. Keep the v5 archive in place for baseline audio. See the [site build and release instructions](../../media/README.md#github-pages).

Original images and measurements by Thomas Schöps and colleagues at ETH3D. [Indoor sequences](https://eth3d.ethz.ch/slam_datasets) · [Multi-camera data](https://eth3d.ethz.ch/datasets) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The archive includes derived measurements and rendered speech and omits source images.
