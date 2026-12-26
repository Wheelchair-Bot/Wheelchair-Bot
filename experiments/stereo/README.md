# Forward camera replay

[Interactive results](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html) · [Seven warning clips and transcripts](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html#warnings) · [Combined MP3](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.mp3) · [Combined WAV](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.wav)

We reran the [previous experiment](https://github.com/Wheelchair-Bot/Wheelchair-Bot/blob/a38d3f014bdc38c18c0b58756ce9318fcec875dc/experiments/stereo/results.json) on the same public road recordings with the stereo code from `22c20e1`. The decoded 400 × 240 views and registration matrices matched byte for byte. The updated replay checks camera pairs and renders warning audio in software. No chair, physical speaker or camera service is connected. The [results](results.json) contain aggregate measurements and audio checksums only.

## What we could verify

Each recording has 1,200 narrow and wide pairs at about 20 Hz. The table uses the maximum absolute difference between recorded frame start times. All pairs were within the app's 1.1 ms limit. Standstill comes from the nearest valid carState sample within 50 ms.

| Source | Device and sensor | Max difference | Both views passed exposure | Passed while stopped |
| --- | --- | ---: | ---: | ---: |
| [Daylight highway](https://github.com/commaai/openpilot/blob/v0.10.0/selfdrive/test/process_replay/model_replay.py#L20-L21) | 3X, tizi, OX03C10 | 118.654 µs | 1,200 | 0 |
| [Daylight traffic](https://github.com/commaai/openpilot/blob/8acf04083f23506c550aec6d19a8725c7c90a737/openpilot/selfdrive/test/process_replay/test_processes.py#L37) | four, mici, OS04C10 | 16.667 µs | 1,200 | 410 |
| [Night traffic](https://github.com/commaai/openpilot/blob/8acf04083f23506c550aec6d19a8725c7c90a737/openpilot/selfdrive/test/process_replay/model_replay.py#L22-L23) | four, mici, OS04C10 | 19.530 µs | 1,200 | 337 |

The updated reader delivered all 3,600 pairs from the first frame to the last. Previously the night replay timed out after 8.01 seconds and only 356 pairs passed exposure offline. Checking for distributed contrast in dim views allowed the reader to start without extending the deadline. Exposure eligibility alone does not verify depth. These are different scenes and devices, so the numbers cannot rank the two models.

The [commabody indoor archive](https://huggingface.co/datasets/commaai/commabody) offers only driver-camera video in the tested segments. A separate log audit found 8 of 3,600 forward pairs above the synchronization limit. The first was at index 96, about 4.8 seconds in. Those indoor logs give us timing information only.

## What we could not measure

The road data lacks a checked stereo calibration for each physical unit and surveyed targets in the 25 cm to 2 m interval. Model predictions and the vehicle's orientation estimate cannot supply those measurements. The normal live command rejected a missing calibration file before opening the camera or speaker. There was no spoken message in that case.

We fitted one approximate background alignment per recording. This can absorb parallax or introduce residual shifts. The original pixel diagnostic found coherent shifts of at least five pixels in 208 of 1,000 eligible highway pairs and zero of 2,000 eligible traffic pairs. This diagnostic uses the original brightness and 16 × 16 tiles. The separate stress test runs the updated matcher on the same 3,000 pairs in both horizontal orientations. These are image offsets only. Neither direction of the demo geometry produced a stable range or a spoken distance on the road scenes alone. There is no basis here for a real-world accuracy or missed-obstacle rate.

## Warning checks

We added synthetic targets after aligning the recorded views, using the demo's virtual 400 pixel focal length and 30 mm baseline. These values describe only the test fixture. No device calibration file is produced. Each run used frame indices 891 through 950. Both traffic recordings were stopped during this window. Each clip begins after the startup announcement. We advanced the software audio renderer on the recorded clock and checked whether the complete original PCM phrase was present.

| Added target | Expected virtual band | What finished playing |
| --- | --- | --- |
| 80 × 80 textured square, 30 pixel offset | 40 cm | “Under half a meter” in all three clips |
| 80 × 80 textured square, 16 pixel offset | 75 cm | “Half a meter to one meter” in all three |
| 80 × 80 textured square, 8 pixel offset | 1.5 m | “One to two meters” in all three |
| Plain square or visible in one camera only | No reliable match | “Distance unavailable” in all six |
| 6 × 80 textured stripe, 30 pixel offset | 40 cm | “Under half a meter” in all three clips, up from one |

The 3X highway recording previously lost four thin-target matches, at indices 11 and 26–28 within the 60-frame window. It had 50 stable readings and the warning stopped after “Under.” Replaying the original matcher with only the revised speech logic preserved the same 50 readings and completed the phrase. The updated matcher produced 58 stable readings in each of the three windows. The first estimate requires three matching frames, so the first two frames never count as stable. [Listen to the original](previous-3X.wav) or compare both recordings in the [offline report](../../media/stereo/Stereo-replay.html).

## Additional development checks

The [extra trials](challenges.py) used 60-frame windows beginning at indices 240, 540 and 1020. At those positions we added 64-pixel-tall textured strips of widths 4, 6 and 9 pixels with disparities of 28, 15 and 9 pixels respectively. We also tested single-view strips and low-contrast targets on the night recording. The texture stayed fixed with independent noise of up to two luma units per view per frame. The dim texture used luma values 24–71. We ran both versions on exactly the same inputs, independently of the exposure check. A clean response requires exactly one correct start and one complete matching waveform.

| Trial | Earlier version | Updated version |
| --- | ---: | ---: |
| Textured strips, three windows on each recording | 0/9 | 9/9 |
| Dim squares on night traffic | 0/3 | 3/3 |
| Dim strips on night traffic | 0/3 | 3/3 |
| One view only, “Distance unavailable” | 9/9 | 9/9 |

The four-pixel strip on the daylight traffic background produced 47 stable estimates out of 60. A complete phrase does not guarantee continuous detection. We used these examples during development, including to identify the effect of blurring the edges of thin textures. They cannot predict the detection rate on new scenes. Real objects may have little texture, different shapes, lens blur or occlusions. Verify real distances, missed objects, latency and audibility with an individually calibrated unit on a stationary bench. Keep both chairs powered off, disconnected and unoccupied.

## Reproduce from the repository root

Use Linux, FFmpeg with HEVC decoding and libmp3lame, Python 3.11 and about 1 GB for the road data and derived files, plus the virtual environment. Keep recordings and logs local. The route IDs and schema revision are pinned in [prepare.py](prepare.py). The only video inputs are fcamera (narrow) and ecamera (wide).

```bash
set -e
work=dist/stereo-rerun
mkdir -p "$work/schema"
python3.11 -m venv "$work/env"
source "$work/env/bin/activate"
python -m pip install -e '.[stereo]' numpy==2.4.6 pycapnp==2.3.0 opendbc==0.3.1 zstandard==0.26.0
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
base=https://commadataci.blob.core.windows.net/openpilotci
for name in threex stop four; do
  route=$(python -c "from experiments.stereo.prepare import ROUTES; print(ROUTES['$name'][-1])")
  mkdir -p "$work/$name"
  for f in fcamera.hevc ecamera.hevc rlog.zst; do
    curl -fL --retry 3 "$base/$route/$f" -o "$work/$name/$f"
  done
done
rev=$(python -c 'from experiments.stereo.prepare import SCHEMA; print(SCHEMA)')
for f in log deprecated custom; do
  curl -fL --retry 3 "https://raw.githubusercontent.com/commaai/openpilot/$rev/openpilot/cereal/$f.capnp" -o "$work/schema/$f.capnp"
done
python experiments/stereo/prepare.py "$work"
python experiments/stereo/capture.py "$work"
for name in threex stop four; do
  for stage in correspondence controls stress challenges; do
    python "experiments/stereo/$stage.py" "$work/$name"
  done
done
python experiments/stereo/report.py "$work"
```

- Preparation verifies [all input checksums](inputs.sha256), device type, sensor, both encode indices, segment lengths, timestamps, decoded frame counts and consecutive duplicates. The first encoded pair in each segment has no corresponding camera state within that segment. The other 1,199 also match both camera states.
- Capture feeds the native decoded luma through the app's pair reader, filling the unused chroma plane with neutral values and substituting an in-memory stream and a clock advanced to recorded end-of-frame times. This assumes immediate delivery and no scheduling delay. Compression can change the pixels compared with the live feed.
- The correspondence test fits the warp on 40 pairs from the first 200 frames. It checks the remaining 1,000 with the app's stereo matcher and texture, consistency and uniqueness checks in both disparity directions. The stress test runs the demo geometry on uninterrupted runs of at least three eligible pairs, with and without horizontal reflection. It resets across gaps. All held-out windows were uninterrupted on this rerun.
- The report uses the saved indoor timing result if no local indoor audit exists. To repeat that audit, follow [Recorded data and logs](../indoor/REPRODUCE.md#recorded-data-and-logs) with a separate data directory and schema. Only the first three info and rlog files are needed. Run `python -m experiments.stereo.indoor_timing "$DATA" "$SCHEMA" > "$work/indoor.json"` from the repository root before building the report.
- Open `dist/stereo-rerun/Stereo-replay.html` locally. The self-contained report embeds seven examples and a 23-second preview. The builder also writes `Stereo-replay.wav` and `Stereo-replay.mp3` with the kit’s “Stereo test only” notice followed by all seven windows. It writes `results.json` and checks it against the recorded run, including hashes of the seven WAV examples. The comparison uses a separate copy of the original interrupted 3X clip. If results change, compare the two JSON files and review the audio before updating the narrative and transcripts.


The [baseline data](baseline.json) contains the previous night exposure counts, the original interrupted recording’s checksum and the additional trials run with the original code. To recheck the additional trials against that version, use the prepared views from above and a separate directory. Run from the same environment.

```bash
previous=$(mktemp -d)
git archive a38d3f014bdc38c18c0b58756ce9318fcec875dc src/wheelchair | tar -x -C "$previous"
for name in threex stop four; do
  mkdir -p "$previous/$name"
  cp "$work/$name"/{views.npy,timing.npz,registration.npy} "$previous/$name/"
  PYTHONPATH="$previous/src" python experiments/stereo/challenges.py "$previous/$name"
done
```
