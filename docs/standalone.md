# Wheelchair Bot on a comma 3X or four

**Stationary, unoccupied bench experiment only.** Keep the device away from vehicles and powered chairs. Use external bench power and keep the chair off. Never use these cues to decide whether to move. The system cannot detect every obstacle or tell you when the path is clear.

This test uses one built-in forward camera and the built-in speaker. The wide camera is the default. Narrow is an alternative. The app processes video locally without a laptop, depth camera, network service, robot or joystick. The camera worker sends only observations to a local speech process. There is no route planning, steering, braking or video storage by this app.

For a separate experiment using both forward cameras, see the stereo calibration and testing guide in `docs/stereo.md` in the source checkout. It requires the stereo kit and a printed calibration target.

## Launch a short test

1. Use a development device running a compatible AGNOS and openpilot build. It needs the native `camerad` binary, the device's own `msgq.visionipc` and `openpilot.common.params`, NumPy, and working local audio. The kit includes the detector and Linux ARM64 ONNX Runtime for CPython 3.11 and 3.12. It does not replace openpilot or change startup services.
2. Transfer `Wheelchair-Bot-comma.zip` to the device's home folder with an SFTP client, for example from a phone. Use [comma's SSH instructions](https://docs.comma.ai/how-to/connect-to-comma/) and your own verified device. The initial transfer and command can be done from the same phone.
3. In a shell on the comma, unpack once into a fresh directory. Keep the device stationary with the **rear of its screen facing the scene**. Adjust the speaker to a comfortable volume.

```sh
python3 -m zipfile -e Wheelchair-Bot-comma.zip camera-test
cd camera-test/Wheelchair-Bot-comma
sh run.sh --chair navigator_pro --start-camera --seconds 60
```

For the Foldawheel run

```sh
sh run.sh --chair pw_999ul --start-camera --seconds 60
```

`--chair` labels which setup you are testing. The camera-only detector has no measured geometry. Its thresholds are identical for both chairs. Use the correct profile when recording results, including differences in camera location and obstructions.

- The launcher only accepts a 3X (`tizi`) or four (`mici`) with the offroad flag set. [The camera service](https://github.com/commaai/openpilot/blob/master/openpilot/system/camerad/cameras/hw.h) can start separately. The launcher requests the cabin camera and unused road camera be disabled. It stops only its own camera process. If an authorized camera service already runs, omit `--start-camera` to read the selected forward stream. This app never subscribes to the cabin stream.
- Add `--camera narrow` to test a separate narrow-camera session. This does not combine the two cameras into a depth sensor. Test each camera separately. End a foreground run with Ctrl+C.
- To disconnect the terminal after setup, first verify foreground audio. For a single timed session on the isolated device, run `nohup sh run.sh --chair navigator_pro --start-camera --seconds 60 </dev/null >bench.log 2>&1 &` from the extracted directory. This writes text diagnostics. A new session requires an explicit launch.
- If dependencies, audio, model verification or device checks fail, stop and diagnose them on the bench. Do not override the offroad check or stop another camera service. Some software builds may not expose these APIs or may power down while idle.

## What to listen for

The ZIP includes a 14-second `Comma-camera-prompts.wav` sample to play on a phone or computer. It contains all six phrases, including the two possible endings.

A test begins with “Camera test only.” Move a large chair or person across the camera view, keeping the rig still. Listen for “Object on the left”, “Object ahead” or “Object on the right”. These are image positions. They do not imply a measured distance, urgency or a safe direction. Speech is rate-limited and reports only one selected object. The program ends with “Camera test finished” or reports “Camera warnings unavailable” on a detected fault if audio still works. A dead speaker or power loss can be silent.

The model checks selected common object categories. **It missed a narrow stand and confused it with a person in public office footage.** It cannot reliably cover walls, curbs, stairs, holes, glass, thin poles, small or low objects, blind spots, side approaches or reversing. Empty output has no safety meaning. Lighting, strong shadows, mounting angle and lens distortion can change the results.

No physical comma device, chair or human use has been validated. Before any consideration of an occupied evaluation, involve a qualified powered-mobility and low-vision team. See the [WHO wheelchair provision guidelines](https://www.who.int/publications/i/item/9789240074521).

The [navigation model review](navigation-models.md) describes the office footage, the detector and other robot models.
