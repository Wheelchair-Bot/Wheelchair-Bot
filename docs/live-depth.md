# Live depth and spoken warnings

For the experimental laptop-free mode using a built-in forward camera and speaker, see [Standalone comma camera test](standalone.md). That mode does not estimate distance.

**Stationary, unoccupied bench testing only.** Keep the chair powered off and separate from this equipment. Never follow the prompts while moving a chair. Silence does not mean a path is clear. The program has no steering, braking, joystick, motor or wheelchair electrical connection.

An OAK-D Lite on a Linux laptop supplies live stereo depth. By default the laptop detects obstacles and plays the same English voice used in the simulator. With `--comma HOST`, a comma 3X or comma four runs the detector and plays the warnings while the laptop continues to host the OAK. Both paths need the external camera for live input. The [browser simulator](https://wheelchair-bot.github.io/Wheelchair-Bot/simulator.html) and [camera timing replay](comma.md) remain separate.

**Validation so far** covers synthetic panels, depth frames made with the DepthAI SDK, program-to-program streaming, loss handling, emulated device identities and virtual audio output. Physical stereo capture, measurements on either chair, speech audibility and operation on actual comma hardware remain unverified.

## 1. Listen on the laptop

Use Python 3.11 on Linux. From the repository root run

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[live]'
wheelchair-live demo --chair navigator_pro
wheelchair-live demo --chair pw_999ul
```

Each run feeds synthetic depth panels through the detector for about ten seconds. Listen for “Obstacle ahead”, “Close on your left”, “Close on your right” and “Stop. Path blocked.” Adjust the speaker volume while stationary. If the output breaks up, is muted or is hard to understand, stop the test.

Speech plays locally via sounddevice and PortAudio (on Ubuntu, `libportaudio2`). When that library cannot load, Linux can use `aplay` from `alsa-utils`. The demo accepts `--text-only` to diagnose the detector separately. Live mode requires audio. The five 48 kHz mono WAV files in [the package](../src/wheelchair/live/audio) are trimmed PCM conversions of the [practice recordings](../sim/audio).

## 2. Measure each setup

Use a stationary stand, a flat floor and a level, forward-facing stereo pair. Point the camera straight along the chair's centreline, with no sideways tilt. It can tilt down. Keep it clear of footrests, clothing, hands, controls and transfers. Measure from the **left stereo optical centre** (CAM_B on the OAK-D Lite). Recheck the angles and offsets after any change, including folding or moving the camera.

```sh
cp examples/depth/navigator_pro.json navigator.mount.json
cp examples/depth/pw_999ul.json foldawheel.mount.json
```

Replace every `null` in each copy with the measured number. The files intentionally contain no assumed physical mounting positions. Files ending in `.mount.json` are ignored by Git.

| Field | How to measure |
| --- | --- |
| `chair` | Keep the matching template identifier |
| `width_mm` | Full outside width including protruding accessories. Use the wider of this and the [published width](wheelchair-support.md), rounding up. Minimum whole millimetres are 610 for the Navigator PRO and 590 for the PW-999UL. |
| `height_mm` | Height of the optical centre above the floor in mm |
| `setback_mm` | Horizontal distance in mm from that centre to the foremost point including projected shoe or footrest position. The lens must be at or behind this point. |
| `right_mm` | Offset of that centre from the middle of the width in mm. Positive is the rider's right and negative is left. |
| `pitch_down_deg` | Measured angle below horizontal in degrees. Level is zero. |

The selected file determines the chair. There is no automatic mount identification. Verify the name on screen and remeasure both configurations individually. Bounds checks cannot establish that a measurement is correct.

## 3. Check live USB depth

Use one USB [OAK-D Lite](https://docs.luxonis.com/hardware/products/OAK-D%20Lite) with user-level USB access. Choose the matching command and use Ctrl+C to end a session. Loss of the sender, including shutdown, can trigger the loss prompt.

```sh
wheelchair-live oak --mount navigator.mount.json
wheelchair-live oak --mount foldawheel.mount.json
```

Use a large, textured cardboard box on a level indoor test area. Move the **box** while the rig stays fixed. Compare the reported millimetres against a tape measure from the marked front edge. Check centre, left, right, outside the width, both front corners and close to the footrests. Document blind areas. A tabletop demonstration alone cannot establish floor coverage.

Test an empty scene, soft items, narrow legs, low objects, changes of lighting and textured versus blank surfaces. Check for false or missed warnings. Interrupt the feed and verify that “Stop. Camera data lost.” replaces ongoing speech and the session exits with an error. Check a covered sensor too. Some obstructions may yield plausible but wrong measurements. A dead speaker, locked computer or unpowered receiver cannot announce failure. Keep an independent observer present.

## 4. Use a comma 3X or comma four as the receiver

Use an isolated bench device disconnected from any vehicle or wheelchair. This mode requires a laptop, USB OAK, a trusted local network and a reachable comma with Python 3.9+, NumPy and working audio. It uses no openpilot driving process, built-in road camera or CAN interface. It neither changes startup services nor installs a fork of openpilot. Direct USB camera hosting on a comma is unverified.

Follow [comma's SSH setup](https://docs.comma.ai/how-to/connect-to-comma/) for your own device. Confirm the SSH host key independently on the initial connection. Use the local hostname or IPv4 address in place of `comma-bench.local`. The launcher requires an already trusted host key and key-based login. It does not forward the SSH agent.

```sh
python scripts/build_live.py
HOST=comma-bench.local
ssh "comma@$HOST" 'python3 -c "import numpy, sounddevice as sd; print(sd.query_devices())"'
scp dist/wheelchair-live.pyz "comma@$HOST:wheelchair-live.pyz"
wheelchair-live demo --chair navigator_pro --comma "$HOST"
wheelchair-live demo --chair pw_999ul --comma "$HOST"
```

The archive bundles the code, chair catalog and recordings. DepthAI runs on the laptop. The receiver reads the [device tree model](https://github.com/commaai/openpilot/blob/master/openpilot/common/hardware/comma/hardware.py) and accepts only `tizi` (3X) or `mici` (four). Verify the device label and that sound comes from its speaker. If Python modules or audio are unavailable, resolve that in the device's development environment before testing. Keep the laptop and receiver on the same build.

With the corresponding measured file, run one live bench session at a time.

```sh
wheelchair-live oak --mount navigator.mount.json --comma "$HOST"
wheelchair-live oak --mount foldawheel.mount.json --comma "$HOST"
```

Repeat the stationary box and loss tests. Test Wi-Fi interruption and listen on the receiver itself. If warnings are missing, delayed, confusing or frequent enough to mask speech, stop. Do not use the setup for independent mobility.

## What the detector measures

- [DepthAI StereoDepth](https://docs.luxonis.com/software-v3/depthai/depthai-components/nodes/stereo_depth/) uses a 640 × 400 stereo pair at a requested 20 fps, left-right consistency checks, extended disparity and rectified-left depth in mm. The newest frame is sampled on a 160 × 100 grid with adjusted camera intrinsics. The laptop sends only sampled depth, timing, geometry and calibration to the receiver over process pipes or SSH. Depth can reveal room layout. No images, microphone input, maps or recordings are saved by this tool.
- [The detector](../src/wheelchair/live/depth.py) projects samples into the measured chair coordinates. Each candidate needs five similar returns in a 3 × 3 patch. It considers surfaces 60–1,800 mm above the floor and within half the measured width plus 100 mm per side. It classifies the closest cluster as left, ahead or right. Distance is forward clearance measured from the front edge.
- **Bench parameters only.** A surface within 1,500 mm triggers a direction cue. At 550 mm or closer, “Stop. Path blocked.” interrupts a direction cue. The speaker rate-limits repetition. No cue establishes safe speed, stopping distance, navigability or permission to move.
- A missing sector, invalid calibration, nonincreasing frame ID, backwards timestamp, long gap, identical depth for one second or stream failure terminates the session. A sector needs at least 15% supported returns in each of three central image regions. This coarse check cannot guarantee complete coverage. The receiver allows 30 seconds for camera startup. Thereafter it requests one frame at a time and rejects a source age plus request and processing time over 350 ms. The printed age bound excludes audio output and the listener's response.
- Glass, reflective surfaces, low light, low texture, small objects and things very near the lens may be missed. Floor rejection can fail on slopes or incorrect tilt. This covers only a straight forward region. There is no object recognition, rear or turning coverage, stair or drop-off detection, route guidance or automatic intervention.

Before considering any occupied evaluation, involve a qualified wheelchair service, powered-mobility occupational therapist and low-vision mobility specialist. Independently assess mount stability, blind spots, actual alert latency, reaction time and stopping behaviour on **each** chair. See the [WHO wheelchair provision guidelines](https://www.who.int/publications/i/item/9789240074521) and [NEI vision rehabilitation guidance](https://www.nei.nih.gov/eye-health-information/vision-rehabilitation).
