# Wheelchair Bot

## Try v7 on a Mac

**[Mac quick start](docs/mac.md)** · [36 indoor replays](experiments/stereo_v7/README.md) · [Four new warnings (WAV)](media/stereo-v7/new-warnings.wav) · [Camera and LiDAR comparison](docs/autonomous-driving-review.md)

Open the following files from the root of a downloaded or cloned copy. The simulator, reports and audio work offline. No Python, camera or chair is needed.

```sh
open media/stereo-v7/index.html
open media/stereo-comparison.html
open media/Wheelchair-Bot.html
```

In v7, 23 of 36 recordings produced distance speech. All 55 warnings finished in software and 51 matched the measured band throughout. Most dim edge observations were missed. **Stationary bench research only. Never use the output or silence to decide whether to move.**

## Published v6 comma bench and website

**[Download the standalone stereo testing kit v6 for comma 3X and 4 (ZIP, 67 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-stereo.zip?v=6)** · **[Explore all 36 indoor recordings](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/)** · **[Listen to spoken warning previews](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/#warnings)**

[Compare all 72 audio tracks](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/#listen) · [Why 17 recordings had no distance warning](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/#why) · [Play individual samples](https://wheelchair-bot.github.io/Wheelchair-Bot/#warnings) · [15-second MP3](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/warnings-preview.mp3) · [WAV](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/warnings-preview.wav) · [Timed transcript](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/warnings-preview.txt)

**Stationary, unoccupied bench tests only.** No physical comma 3X, comma four or wheelchair was tested. Keep the chair powered off and disconnected. Never rely on speech or silence to decide whether to move.

Across 22,688 indoor stereo pairs, v6 detected a close surface on the measured side in **143 of 790 dim edge pairs**, up from 131 in v5. It still missed most of them. The same 19 of 36 recordings produced distance speech. All 51 warnings finished, and 42 agreed with the nearest measured band throughout playback. [See why 17 recordings had no distance speech](experiments/stereo_v6/results/silence.csv). These recordings informed both development and testing.

[Setup guide](docs/stereo.md) · [Calibration checkerboard](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-checkerboard.svg) · [Seven kit prompts](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-voice.mp3?v=6) · [Release notes](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/stereo-bench-v6) · [Kit checksums](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-stereo.sha256?v=6) · [Methods and measurements](experiments/stereo_v6/README.md) · [Recording diagnoses](experiments/stereo_v6/results/diagnosis.csv) · [Warning log](experiments/stereo_v6/results/warnings.csv)

[Open Wheelchair Bot](https://wheelchair-bot.github.io/Wheelchair-Bot/) · [Open the simulator](https://wheelchair-bot.github.io/Wheelchair-Bot/simulator.html) · [Watch the 38-second overview](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot.mp4) · [Watch the 19-second v3 replay](https://wheelchair-bot.github.io/Wheelchair-Bot/#replay)

<details>
<summary>Earlier studies, voice samples and testing kits</summary>

**[Previous 36-recording comparison with v5](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v5/)** · [Earlier warning preview](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v5/#warnings) · [Archived v5 kit](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/stereo-bench-v5) · [Methods](experiments/stereo_v5/README.md)

**[36-recording comparison with v4](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v4/)** · [Earlier warning preview](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v4/#warnings) · [Archived v4 kit](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/stereo-bench-v4) · [Methods](experiments/stereo_v4/README.md)

**[22 additional indoor recordings with v3](https://wheelchair-bot.github.io/Wheelchair-Bot/edge-bench/)** · [Replay video](https://wheelchair-bot.github.io/Wheelchair-Bot/edge-bench/foreground-occlusion.mp4) · [Original warning samples](https://wheelchair-bot.github.io/Wheelchair-Bot/edge-bench/warnings-preview.mp3) · [Transcript](https://wheelchair-bot.github.io/Wheelchair-Bot/edge-bench/warnings-preview.txt) · [Methods](experiments/edge_bench/README.md)

In this earlier test, 7 of 17 distance warnings finished, including 1 of 7 that began in dim light.

**[Earlier 14 indoor stereo replays](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/?v=3)** · [Warnings and transcript](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/?v=3#warnings)

These recordings informed the v3 changes. Six of 14 sessions produced warnings and all 26 distance warnings finished on this development set.

[Play the 12-second preview (MP3)](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/Indoor-stereo-preview.mp3?v=3) · [Download WAV](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/Indoor-stereo-preview.wav?v=3) · [Hear the dim plant recording](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/plant_5.wav?v=3) · [Inspect all 14 replays](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/?v=3#listen) · [Test method and measurements](experiments/indoor_stereo/README.md)

[Hear all seven kit prompts (MP3, 13 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-voice.mp3?v=3) · [Kit prompts (WAV)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-voice.wav?v=3) · [Release notes](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/stereo-bench-v3) · [Archived v3 checksums](https://github.com/Wheelchair-Bot/Wheelchair-Bot/blob/d20ab02/media/stereo/Wheelchair-Bot-stereo.sha256)

**[Explore the earlier comma 3X and 4 road replay with simulated targets (v2)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html)** · [Hear seven examples](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html#warnings) · [Play MP3](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.mp3) · [Download WAV](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.wav) · [Compare the interrupted and corrected warnings](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html#comparison) · [Test method](experiments/stereo/README.md)

**[Explore the indoor test results](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-results.html)** · **[Download the standalone replay kit (ZIP, 218 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-replay.zip)** · **[Hear the replay voice preview (MP3, 25 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/Recorded-cues.mp3)**

**Recorded examples only.** The [replay guide](experiments/indoor/README.md) covers the comma 3X and four. ViNT missed turns and Depth Anything V2 gave conflicting ranges. Never follow these cues for travel. [WAV preview](https://wheelchair-bot.github.io/Wheelchair-Bot/Recorded-cues.wav) · [Test details](experiments/indoor/FINDINGS.md)

**[Download the standalone comma 3X and 4 testing kit (ZIP, 36 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-comma.zip)** · **[Hear the six camera prompts (WAV, 14 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/Comma-camera-prompts.wav)** · [Setup guide](docs/standalone.md)

**[Download the laptop and OAK-D Lite testing kit (ZIP, 1.3 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-bench.zip)** · **[Listen to five spoken warnings (WAV, 12 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/bench-warnings.wav)**

</details>

## Practice in the simulator

Practice listening for turns and obstacle warnings in a virtual apartment. Pick a power chair, set a doorway width and hear the same short cues in a guided demo or while steering with the keyboard.

**The browser runs a simulation.** It cannot see your surroundings, warn about real obstacles or control a wheelchair. No chair or comma device is needed for practice.

**[Live depth and spoken warnings](docs/live-depth.md)** is a separate Python prototype for stationary, unoccupied bench tests. A Linux laptop hosts an OAK-D Lite. The laptop or an experimental comma 3X or four receiver processes depth and plays voice cues. Both chair setups require measurements. Physical operation remains unverified. Do not rely on it for mobility or connect it to chair controls.

**[Standalone stereo depth bench](docs/stereo.md)** pairs the two built-in forward cameras on a comma 3X or four and speaks estimated distance bands through its speaker. Use the [printable checkerboard](examples/stereo/board.svg) to calibrate each device. The [latest indoor replay](experiments/stereo_v7/README.md) compares two versions on real stereo pairs with separate infrared or laser measurements. Physical testing is pending. The kit cannot determine wheelchair clearance.

**[Standalone comma camera test](docs/standalone.md)** is designed to run locally on a 3X or four using its built-in forward camera and speaker. It reports where an object appears in the image. It cannot measure distance or tell you when a path is clear. The [model review and test findings](docs/navigation-models.md) cover missed obstacles and hardware limitations. Physical device testing is still pending.

[Quick start](QUICKSTART.md) · [Offline simulator](media/Wheelchair-Bot.html) · [Read the captions](media/Wheelchair-Bot.srt)

Select **Play demo** or press **Enter** to hear the first route. For an obstacle warning, press **2** then **Enter**. Use **R** to repeat the last cue and **Escape** to stop.

For offline use, download the raw HTML file on GitHub and open it locally in a browser. All the audio, graphics and chair sizes are inside that file.

![A blue virtual wheelchair follows a dashed route through an apartment doorway. A large voice guidance panel and the play and steering controls sit alongside the room.](media/practice.png)

## What works

- **Five practice routes** cover a left turn, a delivery box, a stair landing, a narrow doorway and a right turn. A box, drop or blocked doorway stops the simulated chair. Nothing in this software brakes a physical chair.
- **Speech and accessibility** include prerecorded English directions, repeat, mute, high contrast, keyboard shortcuts, screen reader status updates, touch controls and a floor plan fallback for browsers without WebGL.
- **Chair sizes** start with the Forcemech Navigator PRO and Foldawheel PW-999UL. [Ten presets](docs/wheelchair-support.md) use published dimensions. Another 39 names use illustrative sizes. Enter measured dimensions for other chairs or accessories. These are simplified rectangles.
- **Camera timing replay** for [comma 3X and comma four](docs/comma.md) uses virtual obstacles in the browser. Try a synthetic outage or import a local timing file.
- **Stationary depth warnings** use [measured geometry](docs/live-depth.md) for the Forcemech Navigator PRO and Foldawheel PW-999UL. The `wheelchair-live` command includes a synthetic audio check, USB stereo input and an optional SSH receiver.
- **Python simulation** includes a separate differential drive emulator, simulated proximity sensors, a command-line practice mode and regression tests. It shares the chair catalog with the browser.

## What remains unverified

The original goal is to make everyday mobility easier for people who use power chairs. This build lets a rider and a family member try cue wording and timing together at a computer. It cannot judge whether a real doorway is passable. It has no validated physical controller integration, on-chair perception, drop detection, navigation or autonomous driving. There have been no occupied trials.

[comma’s vehicle list](https://comma.ai/vehicles) covers automotive platforms. A supported camera message does not imply wheelchair compatibility. For actual mobility needs, involve the rider, a qualified wheelchair service and a low-vision rehabilitation specialist in assessing the exact seating, controls, accessories and environment. See the [WHO wheelchair provision guidelines](https://www.who.int/publications/i/item/9789240074521/).

## Development

The finished [single-file simulator](media/Wheelchair-Bot.html) requires no installation. To change it, use Node 22 and run these commands from the repository root.

```sh
npm --prefix sim ci
npm --prefix sim test
npm --prefix sim run build
cd sim
npx playwright install chromium
npm run smoke
```

The simulator is a separate package. Its [motion and warning logic](sim/engine.js) uses a continuous sweep of the rectangular chair for translation and small angular steps for rotation. The [renderer](sim/scene.js) draws the modeled room and the [browser app](sim/app.js) handles controls and audio. The [film sources and rebuild instructions](media/README.md) use the same simulator.

For the Python tools use a fresh Python 3.11 environment.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements/dev.lock
python -m pip install -e .
wheelchair-sim --model navigator_pro --interactive
wheelchair-sim --model pw_999ul --scenario testing --duration 2
wheelchair-comma --file examples/comma/tizi.jsonl > timing.json
python scripts/run_tests.py
```

The test runner isolates the two Python packages named `wheelchair_bot`. The original web workspace has its own checks. Run `npm install`, `npm test -- --runInBand`, `npm run lint` and `npm run build` at the root for those.

## Project notes

- [Camera and LiDAR code review](docs/autonomous-driving-review.md) explains why the KITTI detector cannot supply camera-only indoor guidance.
- [Package layout](docs/PACKAGE_LAYOUT.md) distinguishes the practice app from the older WebSocket viewer, WebRTC prototypes, sample API and hardware experiments. The default keyboard launcher uses mock GPIO. The existing electronics code is unvalidated. Keep it disconnected from chairs.
- The project [license](LICENSE) reserves all rights to Liam Broza. Contact [hello@liambroza.com](mailto:hello@liambroza.com) about access or use. Third-party components retain their own licenses.
