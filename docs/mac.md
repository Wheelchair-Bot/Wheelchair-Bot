# Test Wheelchair-Bot v7 on a Mac

For listening only, [open the online results](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v7/#warnings) or [download the v7 comparison](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/download/stereo-bench-v7/indoor-comparison.zip). Extract the entire ZIP and open `report.html` next to the `audio` and `baseline` folders. The viewer works offline.

For the simulator, source and tests, [download the v7 source](https://github.com/Wheelchair-Bot/Wheelchair-Bot/archive/refs/tags/stereo-bench-v7.zip) or clone the release tag in a fresh workspace.

```sh
git clone --depth 1 --branch stereo-bench-v7 https://github.com/Wheelchair-Bot/Wheelchair-Bot.git Wheelchair-Bot-v7
cd Wheelchair-Bot-v7
```

## Listen without installing anything

Open these files from Finder or use Terminal from the repository root. Keep the folders together. GitHub's file preview shows HTML source.

| Command | What to try |
| --- | --- |
| `open media/stereo-v7/index.html` | Play the four new warnings. Choose **Compare** on a line to jump to that moment in the full recording. Try both v6 and v7. Escape pauses playback. |
| `open media/stereo-v7/new-warnings.wav` | Listen to just the four excerpts with the system audio player. |
| `open media/stereo-comparison.html` | Change the minimum close interval and inspect the failures and code review. |
| `open media/Wheelchair-Bot.html` | Press Enter to start the practice simulator. Press 2 then Enter for a simulated obstacle. |

Expect 36 indoor recordings and 72 comparison tracks. The v7 viewer reads the original tracks from `media/stereo-v6/audio/`. If the older tracks are missing, extract the entire repository again. The v7 comma ZIP on GitHub Pages targets a separate ARM64 Linux device. It is unnecessary for Mac testing.

## Optional developer checks

Use Python 3.11 in the new workspace. The checks below run on saved observations and synthetic images. They need no PyTorch, downloaded model, raw ETH3D videos, comma or external camera.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install --only-binary=opencv-python-headless '.[stereo]' pytest pytest-cov
.venv/bin/python -m wheelchair.live stereo demo --text-only
.venv/bin/python -m pytest -q --no-cov experiments/stereo_v7 src/tests/test_stereo_depth.py::test_demo_uses_no_device
```

The demo should print 400, 750 and 1500 mm, then report no valid disparity. The tests rebuild the audio in temporary storage and compare it with the files in the checkout. To hear all seven synthetic demo prompts, repeat the demo without `--text-only`. If Python or an OpenCV binary is unavailable for your Mac, the offline viewer and simulator above still work.

To reproduce the independent coverage analysis, run the following optional check.

```sh
mkdir -p dist
.venv/bin/python -m experiments.fusion_review.indoor > dist/indoor.json
cmp experiments/fusion_review/indoor.json dist/indoor.json
```

The analysis prints the scripted voice cues to the terminal. A successful `cmp` is silent. The [full rebuild](../experiments/stereo_v7/README.md) is for changing the experiment. It writes results into the source tree.

**Test only.** These files play stored or synthetic examples and cannot see your surroundings. No physical speaker, chair or comma camera is validated by a passing replay. Keep any chair switched off and disconnected. Never use warnings or silence to decide whether to move.
