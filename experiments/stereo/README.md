# Forward camera replay

[Interactive results](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html) · [Seven warning clips and transcripts](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html#warnings) · [Combined MP3](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.mp3) · [Combined WAV](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.wav)

This offline experiment tests Wheelchair-Bot at `44b08f2`. It reads public road recordings, checks the camera pairs and renders the warning audio in software. No chair, physical speaker or camera service is connected. The [results](results.json) contain aggregate measurements and audio checksums only.

## What we could verify

Each recording has 1,200 narrow and wide pairs at about 20 Hz. The table uses the maximum absolute difference between recorded frame start times. All pairs were within the app's 1.1 ms limit. Standstill comes from the nearest valid carState sample within 50 ms.

| Source | Device and sensor | Max difference | Both views passed exposure | Passed while stopped |
| --- | --- | ---: | ---: | ---: |
| [Daylight highway](https://github.com/commaai/openpilot/blob/v0.10.0/selfdrive/test/process_replay/model_replay.py#L20-L21) | 3X, tizi, OX03C10 | 118.654 µs | 1,200 | 0 |
| [Daylight traffic](https://github.com/commaai/openpilot/blob/8acf04083f23506c550aec6d19a8725c7c90a737/openpilot/selfdrive/test/process_replay/test_processes.py#L37) | four, mici, OS04C10 | 16.667 µs | 1,200 | 410 |
| [Night traffic](https://github.com/commaai/openpilot/blob/8acf04083f23506c550aec6d19a8725c7c90a737/openpilot/selfdrive/test/process_replay/model_replay.py#L22-L23) | four, mici, OS04C10 | 19.530 µs | 356 | 249 |

The app’s pair reader delivered 2,400 daylight pairs and timed out 8.01 seconds into the night replay. The first night pair that passed exposure arrived at 21.15 seconds. All subsequent analysis of that recording uses offline samples. These are different scenes and devices, so the numbers cannot rank the two models.

The [commabody indoor archive](https://huggingface.co/datasets/commaai/commabody) offers only driver-camera video in the tested segments. A separate log audit found 8 of 3,600 forward pairs above the synchronization limit. The first was at index 96, about 4.8 seconds in. Those indoor logs give us timing information only.

## What we could not measure

The road data lacks a checked stereo calibration for each physical unit and surveyed targets in the 25 cm to 2 m interval. Model predictions and the vehicle's orientation estimate cannot supply those measurements. The normal live command rejected a missing calibration file before opening the camera or speaker. There was no spoken message in that case.

We fitted one approximate background alignment per recording. This can absorb parallax or introduce residual shifts. The pixel diagnostic found coherent shifts of at least five pixels in 208 of 1,000 eligible highway pairs and zero of 1,356 eligible traffic pairs. These are image offsets only. Neither direction of the demo geometry produced a stable range or a spoken distance on the road scenes alone. There is no basis here for a real-world accuracy or missed-obstacle rate.

## Warning checks

We added synthetic targets after aligning the recorded views, using the demo's virtual 400 pixel focal length and 30 mm baseline. These values describe only the test fixture. No device calibration file is produced. Each run used frame indices 891 through 950. Both traffic recordings were stopped during this window. Each clip begins after the startup announcement. We advanced the software audio renderer on the recorded clock and checked whether the complete original PCM phrase was present.

| Added target | Expected virtual band | What finished playing |
| --- | --- | --- |
| 80 × 80 textured square, 30 pixel offset | 40 cm | “Under half a meter” in all three clips |
| 80 × 80 textured square, 16 pixel offset | 75 cm | “Half a meter to one meter” in all three |
| 80 × 80 textured square, 8 pixel offset | 1.5 m | “One to two meters” in all three |
| Plain square or visible in one camera only | No reliable match | “Distance unavailable” in all six |
| 6 × 80 textured stripe, 30 pixel offset | 40 cm | One complete warning, one “Distance unavailable” and one interrupted after “Under” |

On the highway background, the thin target produced 50 stable samples out of 60. A break in agreement canceled speech. The five-second repeat delay prevented a restart in this three-second test, and uncertainty never lasted long enough for the fallback phrase. Before any mobility use, investigate that failure and verify real distances, missed objects, latency and audibility with an individually calibrated unit on a stationary bench. Keep both chairs powered off, disconnected and unoccupied.

## Reproduce from the repository root

Use Linux, FFmpeg with HEVC decoding and libmp3lame, Python 3.11 and about 1 GB for the road data and derived files, plus the virtual environment. Keep recordings and logs local. The route IDs and schema revision are pinned in [prepare.py](prepare.py). The only video inputs are fcamera (narrow) and ecamera (wide).

```bash
set -e
work=dist/stereo-real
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
  for stage in correspondence controls stress; do
    python "experiments/stereo/$stage.py" "$work/$name"
  done
done
python experiments/stereo/report.py "$work"
```

- Preparation verifies [all input checksums](inputs.sha256), device type, sensor, both encode indices, segment lengths, timestamps, decoded frame counts and consecutive duplicates. The first encoded pair in each segment has no corresponding camera state within that segment. The other 1,199 also match both camera states.
- Capture feeds the native decoded luma through the app's pair reader, filling the unused chroma plane with neutral values and substituting an in-memory stream and a clock advanced to recorded end-of-frame times. This assumes immediate delivery and no scheduling delay. Compression can change the pixels compared with the live feed.
- The correspondence test fits the warp on 40 pairs from the first 200 frames. It checks the remaining 1,000 with the app's stereo matcher and texture, consistency and uniqueness checks in both disparity directions. The stress test runs the demo geometry on uninterrupted runs of at least three eligible pairs, with and without horizontal reflection. It resets across gaps and excludes a single isolated night pair.
- The report uses the saved indoor timing result if no local indoor audit exists. To repeat that audit, follow [Recorded data and logs](../indoor/REPRODUCE.md#recorded-data-and-logs) with a separate data directory and schema. Only the first three info and rlog files are needed. Run `python -m experiments.stereo.indoor_timing "$DATA" "$SCHEMA" > "$work/indoor.json"` from the repository root before building the report.
- Open `dist/stereo-real/Stereo-replay.html` locally. The self-contained report embeds seven examples and a 23-second preview. The builder also writes `Stereo-replay.wav` and `Stereo-replay.mp3` with the kit’s “Stereo test only” notice followed by all seven windows. It writes `results.json` and checks it against the recorded run, including hashes of the seven WAV examples. If results change, compare the two JSON files and review the audio before updating the narrative and transcripts.
