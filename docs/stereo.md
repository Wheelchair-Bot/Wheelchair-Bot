# Standalone stereo depth bench

**Stationary, unoccupied experiment only.** Use separate bench power away from vehicles. Keep any chair switched off and disconnected. Keep the camera fixed and move the test targets. Never use a reading or silence to decide whether to move. No physical comma or chair has been validated.

The comma 3X and comma four can be tested with both built-in forward cameras and the local speaker. After transferring the kit, processing stays on the comma. No laptop, external depth camera, cloud service or model weights are needed. This mode has no route, steering, braking or joystick interface.

## 1. Check the kit and speaker

Use an isolated development device with compatible AGNOS, Linux ARM64, glibc 2.28 or later, CPython 3.11 or 3.12, and the device's own openpilot installation. You need working camera synchronization, `camerad`, `msgq.visionipc` compatible with NumPy 2, `openpilot.common.params` and local 48 kHz mono playback through sounddevice with PortAudio or ALSA `aplay`. The kit includes OpenCV and NumPy in a private directory. It does not install services or change firmware.

Transfer `Wheelchair-Bot-stereo.zip` to the device home directory, for example by SFTP from a phone. Use [comma's connection guide](https://docs.comma.ai/how-to/connect-to-comma/) on your own verified device. Unpack into a new directory and run the synthetic speaker check at a comfortable volume.

```sh
python3 -m zipfile -e Wheelchair-Bot-stereo.zip stereo-test
cd stereo-test/Wheelchair-Bot-stereo
sh run.sh demo
```

Expect three simulated ranges (400, 750 and 1500 mm), then an unavailable result. The included `Stereo-voice.wav` contains all seven prompts, including the short “Close” cue. Confirm that speech comes from the device speaker. Stop if it cuts out or plays elsewhere. The demo opens no cameras. Only the synthetic demo permits `--text-only`.

## 2. Calibrate each physical device

Print `examples/stereo/board.svg` from the ZIP in landscape at actual size. The target is 10 by 7 squares with a white margin, giving 9 by 6 inner corners. Mount it flat. Measure the printed grid across ten squares and divide by ten. Check the vertical spacing too. Reprint if stretched. The example assumes **24 mm per square**. Substitute the measured value, including decimals. A wrong value scales every estimate and can pass the fit checks.

```sh
sh run.sh calibrate --square-mm 24 --start-camera --seconds 300
```

- Use both lenses on the back of the screen. Keep the whole board in both views, well lit without glare. Hold it still until a pose is captured. The app tries again about every two seconds.
- Collect 16 distinct poses. Move the board across the central area and toward all four corners of the narrow view. Vary distance and tilt in both axes throughout the sequence. Try a closer pose if the wide lens cannot resolve the squares. Repeated poses are ignored.
- The fit uses 12 poses. Every fourth pose is reserved to check alignment and disparity. If rejected, retake the series. Rejection can also indicate an unsupported sensor, lens configuration or insufficient overlap. Never substitute a nominal lens spacing.
- A successful run writes `unit.stereo` containing corner coordinates, measured scale, image dimensions, a device identifier digest and a checksum. Keep it private. The app does not save camera frames. Recalibrate after changes to the lenses, sensor mode or camera software. To retain the old file, use a new `--calibration NAME.stereo` for both calibration and tests. Existing files are never overwritten.

For both camera commands, `--start-camera` starts only an idle camera service with the cabin stream disabled. If a compatible authorized service already supplies both forward streams, omit this flag. The app never reads the cabin stream or stops an existing publisher. It requires the device to report offroad and stops on camera or timing faults. If synchronization or offroad checks fail, leave the device isolated and investigate the build. Do not bypass the checks.

## 3. Compare with a tape measure

Place a large matte board with a nonrepeating, high-contrast texture square to the camera, filling the shared view. Remove other nearer surfaces from the view. Use a tape measure along the viewing axis from the narrow lens to the plane. Allow for uncertainty in the optical center. With a 750 mm reference, use the command for the chair setup being recorded.

```sh
sh run.sh run --chair navigator_pro --start-camera --seconds 30 --reference-mm 750
sh run.sh run --chair pw_999ul --start-camera --seconds 30 --reference-mm 750
```

The profile labels the Forcemech Navigator PRO or Foldawheel PW-999UL. **Depth starts at the camera.** The reference does not account for footrest position. Neither the chair footprint nor the floor is subtracted. The app reports one textured surface, which can be a floor, wall or background behind a missed object. The reference value is used only to score the estimates. Omit it for a scene with multiple surfaces. End a test with Ctrl+C.

| Estimated axial depth | Spoken prompt |
| --- | --- |
| 250 to under 500 mm | Close. / Under half a meter. |
| 500 to under 1000 mm | Half a meter to one meter. |
| 1000 to 2000 mm | One to two meters. |
| Sustained uncertainty or detected fault, when audio works | Distance unavailable. |

These are test bands. Actual measurable coverage can be much smaller. Three successive samples must agree within 10% in the same band. The first close warning after startup, a loss of tracking or a change from a farther band may use the shorter “Close.” A newly confirmed close reading can interrupt a farther warning. Steady readings can trigger the full numerical phrase. Repeats normally wait five seconds. Different bands normally wait 2.5 seconds.

A missing match immediately removes the estimate. Audio can continue through a gap shorter than 200 ms from the last confirmed sample, with up to another 100 ms to verify returning readings. Only the short word “Close” allows a brief jump to a different patch or small fluctuations around the 500 mm threshold. A confirmed band change, loss beyond the deadline or a detected camera fault cancels the old warning. A conflicting reading can interrupt a numerical phrase immediately.

The opening message is “Test only.” During the first 1.75 seconds, the scheduler holds numerical ranges and routine loss notices. A strong close return can use the first slot after the opening finishes. It needs three fresh uninterrupted matches. At 450 mm or more the patch must also stay in a small area and recent distances must stay below 485 mm. A median of 485–499 mm is tentative and needs more evidence. The shorter “Close” and the two longer-range phrases play 10–12% faster than the original clips. Check that the listener can understand every word.

The scheduler waits for the opening or unavailable notice to finish. A tentative return near the threshold may need 200 ms of support. If a recent close warning would repeat after a loss and three readings are receding at a median of 400 mm or more, the repeat waits for half a second of stable readings. A canceled warning can restart once from the beginning after fresh confirmation and at least half a second of stable readings. Warnings need enough time to finish before the planned end.

After a gap, numerical phrases normally require one second of steady measurements, or two seconds for distant or widely shifting patches. Three uninterrupted seconds in the far band can qualify if the most recent second and current patch are steady. After an unavailable message, a continuous one-second approach across 1 m can qualify with 250 ms of confirmed middle-band readings.

Before any close warning or interruption, three other patterns can qualify for earlier speech. After startup, a far reading must be moving away from the 1 m boundary and settling over half a second. After a loss notice, a far reading must hold within 1% for half a second, or a gentle approach in the middle band must span 250 ms with at least 200 ms of stability that began during the notice. These earlier numerical announcements require six or more same-band readings, the latest at most 50 ms old and no gap over 60 ms in the continuous sequence. Projected motion can block an announcement. The speaker only reports measured bands. Short gaps and power or audio loss can be silent.

Repeat with several independently measured distances and lighting conditions on **each** setup. Record the reference, stable sample fraction, median and 95th-percentile absolute errors, oldest result age, any missed or wrong bands and observed delay until audible speech. Error statistics exclude unavailable samples. Result age excludes speaker delay. No readings at all are a failed test. Check side edges, low targets and occlusion separately. The central overlap can miss footrest-height objects, drop-offs, steps, thin poles, glass, plain walls and repeating textures. No result establishes clearance.

## Implementation and rebuild

The [openpilot lens profiles](https://github.com/commaai/openpilot/blob/master/openpilot/common/transformations/camera.py) provide starting values for 1928 × 1208 and 1344 × 760 streams. The software pairs equal frame IDs and requires start times within [1.1 ms](https://github.com/commaai/openpilot/blob/master/openpilot/system/camerad/test/test_camerad.py). Frame starts alone cannot establish identical exposures. Bad geometry, repeated images, stale results or an interrupted stream stop the session. A separate process supervises the camera worker with a 600 ms freshness limit after startup.

Dim frames need contrast distributed across both views. If the central exposure check fails during monitoring, the reader also looks for structure in a wider crop. It checks the original midtones and requires detail in both directions across several blocks after averaging. If coarse averaging misses small features, a second check looks for corners with usable midtones and contrast in at least six dispersed blocks. If that check also fails, a finer 384 × 256 grid can qualify dim scenes that retain distributed detail after blurring. It requires real shadow texture, limited clipping and features across at least four rows and columns of blocks. The reader never enlarges a crop for that test. Each view must qualify independently. Passing only permits stereo matching. Glare, clipped shadows and noise can still make a view unusable. Calibration still uses only the central exposure check. When both rectified views are dim the matcher applies the same bounded contrast curve to both. This cannot recover missing detail. During monitoring, a rejected exposure is a missing observation. A rejected pair at least 600 ms after the last good pair ends the session. Frozen or unsynchronized cameras remain faults.

The matcher searches for close surfaces in the outer fifths of the two views at four-pixel intervals. For dim pairs, an additional search uses 14 × 14 patches at three-pixel intervals. At least 80% of the patch and 13 out of 16 central pixels must agree on disparity. It checks raw texture and a unique same-row match in both directions. It can replace an existing patch only with a distinctly closer one. If that search fails and there is no close estimate, the matcher checks gaps between grid positions one pixel apart. These candidates need at least 90% agreement and 15 out of 16 central pixels. Lower contrast patches must retain detail after blurring and pass a stronger correlation check in both directions. The original three-pixel grid also gets a half-pixel check when the disparity suggests it and the extra image column is valid. Only the region visible in both cameras can contribute. The speaker gives a distance band without a left or right instruction.

If the square patches miss a close surface in dim light, the matcher tries 8 × 24 and 10 × 18 patches in both orientations on both edges. These require 95% and 90% disparity agreement respectively, including 15 of 16 central pixels. A final check can sharpen 14 × 14 patches only where the full filter footprint is valid in both images. The unsharpened pair must still show a distinct match in both directions with correlation of at least 0.90. These checks cannot recover a target outside the stereo overlap.

The tracker can look for a previous 16 × 16 patch within 24 pixels on the next pair, at most 120 ms later. It remeasures the depth using both current images. A verified patch can shorten a current estimate. Only a close patch that is still close can fill a gap in the main search. The tracker discards its template after a missed observation, rejected exposure or long gap. It cannot recognize the object or establish that it is still the same one.

Only the observed central regions are rectified. The matcher uses [OpenCV StereoSGBM](https://docs.opencv.org/4.x/d2/d85/classcv_1_1StereoSGBM.html), a reverse match, local texture and correlation, neighboring support and an ambiguity check. Overlapping 16 × 16 patches extend the search toward both edges. The matcher discards artificial search borders and requires real image detail at the reported location in both views. For a close surface in dim light that looks similar across adjacent rows, the matcher checks the exact same row in each camera. This extra check requires stronger correlation, unique horizontal displacement and agreement in both directions. For a shift near half a pixel, it can check the same patch halfway between source columns. A surface visible in only one camera cannot supply stereo depth. To estimate depth, the matcher divides focal length in pixels times fitted lens separation in millimeters by disparity in pixels. Five pixels is the minimum accepted disparity. A separate search for upright textured strips requires at least 24 consistent disparity samples and three adjacent 4 × 16 pixel patches with unique matches in both directions. It checks those patches before smoothing to avoid blurring a thin target into its background. These are pixels on the rectified 400 × 240 grid. There is no guaranteed minimum detectable object size. This cannot identify an object or prove which surface is nearest in the real scene.

From the source checkout on a development machine, use Python 3.11 or 3.12. The build command downloads missing pinned ARM64 wheels and verifies their SHA-256 hashes. Subsequent builds can omit `--download` with the cache present.

```sh
python -m pip install -e ".[stereo,dev]"
python -m wheelchair.live stereo demo --text-only
python -m pytest src/tests/test_stereo*.py
python scripts/build_stereo.py --download
```

The output is `dist/Wheelchair-Bot-stereo.zip`. The single-camera and indoor replay kits are separate. The road replay includes digitally added targets. The separate ETH3D indoor replay uses original stereo pairs and infrared or laser measurements without added obstacles. They cannot establish on-device speed, actual lens spacing, accuracy, recognition of hazards or suitability for human use.
