# Wheelchair Bot

**[Explore the indoor stereo results](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/)** · **[Hear the spoken warning previews and read the transcript](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/#warnings)**

[Play the 16-second MP3](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/Indoor-stereo-preview.mp3) · [Download WAV](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/Indoor-stereo-preview.wav) · [Inspect all 14 replays](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/#listen) · [Test method and measurements](experiments/indoor_stereo/README.md)

**Only 4 of 14 distance warnings finished.** The warning under half a meter cut off after 0.59 seconds. The software processed 7,552 real indoor stereo pairs from ETH3D with separate infrared or laser measurements and no added obstacles. These were offline tests on a different camera rig. Comma hardware and wheelchair operation remain unverified. Never rely on these warnings for mobility.

**[Download the standalone stereo testing kit v2 (ZIP, 67 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-stereo.zip)** · **[Explore the comma replay with simulated targets](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html)** · **[Hear seven spoken warnings](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html#warnings)**

[Play all seven (MP3, 23 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.mp3) · [Download WAV](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.wav) · [Compare the interrupted and corrected warnings](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html#comparison)

**Comma 3X and 4 · Stationary, unoccupied tests only.** Keep the chair powered off and disconnected. Measure the printed squares and calibrate each device. The software replay accepted all 3,600 camera pairs, including the full night recording. All three simulated six-pixel targets produced complete warnings. On-device distances and speaker performance remain unverified. Never use these cues to decide whether to move.

[Setup guide](docs/stereo.md) · [Print the calibration checkerboard (SVG)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-checkerboard.svg) · [Hear the kit prompts (MP3, 14 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-voice.mp3) · [Kit prompts (WAV)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-voice.wav) · [Test method](experiments/stereo/README.md) · [Release notes](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/stereo-bench-v2) · [Checksums](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-stereo.sha256)

**[Explore the indoor test results](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-results.html)** · **[Download the standalone replay kit (ZIP, 218 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-replay.zip)** · **[Hear the replay voice preview (MP3, 25 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/Recorded-cues.mp3)**

**Recorded examples only.** The [replay guide](experiments/indoor/README.md) covers the comma 3X and four. ViNT missed turns and Depth Anything V2 gave conflicting ranges. Never follow these cues for travel. [WAV preview](https://wheelchair-bot.github.io/Wheelchair-Bot/Recorded-cues.wav) · [Test details](experiments/indoor/FINDINGS.md)

**[Launch the live simulator](https://wheelchair-bot.github.io/Wheelchair-Bot/)** · **[Watch the promo video (38 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot.mp4)**

**[Download the standalone comma 3X and 4 testing kit (ZIP, 36 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-comma.zip)** · **[Hear the six camera prompts (WAV, 14 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/Comma-camera-prompts.wav)** · [Setup guide](docs/standalone.md)

**[Download the laptop and OAK-D Lite testing kit (ZIP, 1.3 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-bench.zip)** · **[Listen to five spoken warnings (WAV, 12 seconds)](https://wheelchair-bot.github.io/Wheelchair-Bot/bench-warnings.wav)**

**All kits are for stationary, unoccupied tests only.** Keep the chair off and disconnected. None has been validated for mobility.

Practice listening for turns and obstacle warnings in a virtual apartment. Pick a power chair, set a doorway width and hear the same short cues in a guided demo or while steering with the keyboard.

**The browser runs a simulation.** It cannot see your surroundings, warn about real obstacles or control a wheelchair. No chair or comma device is needed for practice.

**[Live depth and spoken warnings](docs/live-depth.md)** is a separate Python prototype for stationary, unoccupied bench tests. A Linux laptop hosts an OAK-D Lite. The laptop or an experimental comma 3X or four receiver processes depth and plays voice cues. Both chair setups require measurements. Physical operation remains unverified. Do not rely on it for mobility or connect it to chair controls.

**[Standalone stereo depth bench](docs/stereo.md)** pairs the two built-in forward cameras on a comma 3X or four and speaks estimated distance bands through its speaker. Use the [printable checkerboard](examples/stereo/board.svg) to calibrate each device. [Offline testing](experiments/stereo/README.md) used recorded images and simulated targets. Physical testing is pending. The kit cannot determine wheelchair clearance.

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
