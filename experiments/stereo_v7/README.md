# Four more recordings gained a complete distance warning

**[Explore 36 recordings](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v7/)** · [Listen to the four new warnings](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v7/#warnings) · [MP3](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v7/warnings-preview.mp3) · [Timed transcript](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v7/warnings-preview.txt) · [Download the v7 stereo bench kit](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-stereo.zip?v=7)

**[Mac quick start](https://github.com/Wheelchair-Bot/Wheelchair-Bot/blob/main/docs/mac.md)** · In a checkout, open `media/stereo-v7/index.html` in your browser. Keep the adjacent `stereo-v6` folder for the baseline recordings. The extracted ZIP has a separate layout.

**Stationary, unoccupied bench research only.** We tested software on a computer. No comma 3X, comma four, wheelchair or physical speaker was tested. Most dim edge observations were missed. Never treat silence or a distance estimate as permission to move.

In the extracted comparison, open `report.html` beside `audio`, `baseline` and `new-warnings.wav`. Play a preview excerpt or use **Compare** to jump to its original camera time. The recording selector, both audio tracks and per-pair decisions work offline. Escape pauses audio.

[Recording diagnoses](results/diagnosis.csv) · [Decisions](results/decisions.csv) · [Distance warnings](results/warnings.csv) · [Scores](results/comparison.json) · [Delay and drop tests](results/stress.csv)

## What changed in the 17 recordings without a v6 distance warning?

All four new warnings finished and agreed with the nearest measured distance band throughout playback. Speech timing accounts for the gains. Three were middle or far ranges. This does not establish that the detector recognized a specific object at an edge.

| Recording | Start | Stereo estimate | Nearest measured tile at start | Spoken warning | Why it could start |
| --- | ---: | ---: | ---: | --- | --- |
| Cables 3 | 1.106 s | 470 mm | 459 mm | Close. | The shorter opening finished before the patch disappeared. |
| Mannequin entering the view | 1.880 s | 1,174 mm | 1,077 mm | One to two meters. | A receding distance settled after startup. Earlier near-threshold readings stayed tentative. |
| Tables by flashlight | 11.317 s | 918 mm | 888 mm | Half a meter to one meter. | A gentle approach stabilized during the unavailable notice. |
| Mannequin 4 | 18.026 s | 1,908 mm | 1,832 mm | One to two meters. | A far surface held within 1% for half a second after loss. |

**Thirteen recordings still lacked distance speech.** Three timed out in darkness. In eight, only middle or far readings stabilized and could not clear the remaining timing, continuity or motion checks. Plant 1 and Approach and retreat had brief close readings that were tentative, overlapped startup or left too little time to finish. Opening, loss and end notices are counted separately.

The opening now says “Test only.” Early speech requires current, uninterrupted readings and a finished notice. A single low reading can no longer bypass the tentative check when the median is at least 485 mm. Earlier numerical announcements need at least six same-band observations, no gap over 60 ms in the continuous sequence and a latest reading no older than 50 ms. Motion estimates can veto speech. They never supply the spoken range. Missing measurements, faults, deadlines and conflicting observations can still stop playback. See the [bench guide](https://github.com/Wheelchair-Bot/Wheelchair-Bot/blob/main/docs/stereo.md).

## All 36 recordings

We verified 98 source files and reran image processing on 22,688 original ETH3D stereo pairs covering 867.47 seconds. No obstacles were added. Each recording got one continuous attempt with the original timestamps. Eight sessions stopped for exposure in each version. We reproduced the archived v6 audio and compared it to v7 on the same reference timeline. The reference data are used for scoring only. The same recordings informed development and evaluation, so these results cannot predict performance on new footage.

| Outcome | v6 | v7 |
| --- | ---: | ---: |
| Recordings with distance speech | 19 / 36 | 23 / 36 |
| Distance warnings completed | 51 / 51 | 55 / 55 |
| Agreed with nearest measured band at the start | 50 / 51 | 55 / 55 |
| Agreed throughout the phrase | 42 / 51 | 51 / 55 |
| Completed close warnings | 35 | 36 |
| Completed warnings starting in dim light | 9 | 12 |
| Correct band across all in-range pairs | 6,945 / 20,364 | 6,962 / 20,364 |
| Correct close readings | 2,031 / 4,320 | 2,048 / 4,320 |
| Correct close readings in dim light | 333 / 1,233 | 346 / 1,233 |
| Close in both of two successive measured-close pairs | 1,812 / 4,123 | 1,824 / 4,123 |
| Farther estimate when measured close | 40 | 38 |
| Close estimate when measured at least 500 mm | 156 | 156 |

We also swapped the detector and speech versions across all 36 recordings. With v6 measurements and v7 speech, the same 23 recordings gained or retained warnings and 50 of 55 phrases agreed throughout. With v7 measurements and v6 speech, the original 19 recordings had warnings and 43 of 51 agreed throughout. This separates the four gains in speech coverage from the smaller improvement in depth estimation.

All 51 previous warnings retained their wording. Of these, 35 started on the same pair, 13 earlier and three later. The reference band changed during four v7 phrases in Plant 2, Foreground occlusion, Desk IR light and `einstein_global_light_changes_2`. Audio completion only measures the rendered samples. Shorter clips also leave less time for a reference change.

The new clips use the existing 48 kHz mono recordings. `stereoBrief.wav` starts 650 ms into `stereoTest.wav`. FFmpeg's pitch-preserving `atempo` filter sped up “Close” by 12% and the middle and far phrases by 10%. The full near phrase is unchanged. Faster delivery may affect comprehension. The kit plays the files directly. The preview copies the actual rendered samples, keeps the first test notice and separates recordings by half a second.

## Close surfaces near the edges in dim light

The matcher now tries narrow vertical and horizontal patches on both edges when square patches fail. It can also sharpen a weak patch for comparison if every contributing pixel is valid and the original views confirm a unique match in both directions. Neither search overrides an existing close estimate. Seventeen more pairs across seven recordings had the correct close band, with no loss of previously correct bands.

| Pairs with measured close edge | Left / 452 | Right / 492 | Either / 790 |
| --- | ---: | ---: | ---: |
| Same-side close reading, v6 → v7 | 42 → 43 | 101 → 111 | 143 → 154 |
| Also passed the local check, v6 → v7 | 15 → 16 | 34 → 36 | 49 → 52 |

Dim means both views averaged below 38/255. Close means under 500 mm inside the evaluated range. The outer fifths of the first and second images supply left and right references. The local check needs a center within eight pixels on each axis and depth within 10% of the local 3 × 3 measurement. The 154 pairs with both edges close count once in “Either”. These are repeated camera samples, not distinct objects. The 32 infrared recordings provide edge references. Four laser-referenced recordings from two rooms contribute only to the broader test.

Of 790 pairs, 290 were nearly black and 74 more were outside active exposure. Of the 426 active pairs, 89 had no match, 94 lacked three consistent readings, six gave a farther estimate, 83 selected a different region, 102 matched only the side and 52 also passed the local check.

Within the 17 previously quiet recordings, same-side matches rose from two to three of 424 dim edge pairs. None passed the local check. Across all 36 recordings, **only three warnings began while a dim edge was measured close, down from five**. In Plant 3 and Plant 5, “Close” began about 0.66 and 0.74 seconds earlier respectively. At those earlier times the nearest measured tile was already close, but the edges had no measured close tile. Nine warnings overlapped dim close edge pairs in each version. The speaker gives a distance band without identifying a side or steering direction.

## Timing sensitivity

We delayed observations and simulated a single busy speaker slot using the actual clip lengths. The nearest reference was scored over audible playback, including skipped observations. These are simulated delays on the same footage. They do not measure device latency.

| Processing + output delay | v7 starts | Interrupted | Agreed throughout | Four new warnings agreed throughout |
| --- | ---: | ---: | ---: | ---: |
| 0 + 0 ms | 55 | 0 | 51 | 4 |
| 20 + 20 ms | 55 | 0 | 50 | 4 |
| 30 + 40 ms | 55 | 0 | 50 | 4 |
| 50 + 50 ms | 55 | 0 | 49 | 4 |
| 100 + 100 ms | 51 | 3 | 42 | 0 |

At 100 ms each, all four new warnings were withheld. Dropping observations after matching also caused omissions and interruptions. Across all phases of skipping every fifth, tenth, twentieth or thirtieth observation with no added delay, the four new recordings produced 120 starts in 260 replays. All 120 completed with reference agreement. Skipping every other observation produced only one start across eight replays of those recordings, and it was interrupted. These trials reuse the same images.

## Reproduce from the repository root

With Python 3.11 and the saved per-recording observations, rebuild the comparison and preview offline after installing dependencies.

```sh
python -m pip install -e '.[stereo,dev]'
python -m experiments.stereo_v7.replay
python -m experiments.stereo_v7.stress
python -m experiments.stereo_v7.report
python -m pytest --no-cov -q experiments/stereo_v7 experiments/stereo_v6 experiments/stereo_v5 experiments/stereo_v4 src/tests/test_stereo*.py
```

Outputs are under `dist/stereo-v7/`. Join per-recording observations to `results/session.csv` and `results/decisions.csv` by recording and zero-based pair index.

To refresh the files for GitHub Pages after the steps above, install FFmpeg with the libmp3lame encoder and run `python -m experiments.stereo_v7.publish`. This rebuilds `media/stereo-v7/`, checks all four excerpts against the rendered recordings and writes the MP3, individual WAVs, transcript, data tables and SHA-256 manifest. The offline comparison ZIP and Mac replay tests work without FFmpeg.

For a fresh image run, follow the source instructions for the [first 14](https://github.com/Wheelchair-Bot/Wheelchair-Bot/blob/main/experiments/indoor_stereo/README.md) and [additional 22](https://github.com/Wheelchair-Bot/Wheelchair-Bot/blob/main/experiments/edge_bench/README.md) recordings. Install system libarchive. This run used NumPy 2.4.6 and OpenCV 4.13.0.92. Use the explicit destination below, then repeat the replay, stress and report steps.

```sh
(cd dist/indoor-stereo && sha256sum -c ../../experiments/indoor_stereo/inputs.sha256)
(cd dist/edge-bench/source && sha256sum -c ../../../experiments/edge_bench/inputs.sha256)
python -m pip install libarchive-c==5.3
python -c "from experiments.indoor_stereo.videos import ROOMS, SOURCE, unpack; [unpack(SOURCE, r) for r in ROOMS]"
python -m experiments.stereo_v4.measure --workers 4 --out experiments/stereo_v7/results
```

Original images and measurements by Thomas Schöps and colleagues at ETH3D. [Indoor sequences](https://eth3d.ethz.ch/slam_datasets) · [Multi-camera data](https://eth3d.ethz.ch/datasets) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The archive contains derived measurements and rendered speech and omits source images.
