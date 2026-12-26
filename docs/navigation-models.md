# Robot navigation models and camera warnings

**[Indoor replay results for ViNT and Depth Anything V2](../experiments/indoor/FINDINGS.md)** cover three minutes of comma robot footage. Turn predictions frequently disagreed with the recorded path, and changing the depth input size changed warning categories. The [offline test](../experiments/indoor/README.md) is separate from the live camera experiment.

The public comma robotics projects include an indoor driving experiment. I found no published results validating any of these systems for a power wheelchair or for independent low-vision mobility.

| Project | What it provides | Relevance here |
| --- | --- | --- |
| [bodyjim](https://github.com/commaai/bodyjim) and [teleoprtc](https://github.com/commaai/teleoprtc) | A Gymnasium interface and WebRTC transport for robot sensors, video and control. [Comma's introduction](https://blog.comma.ai/bodyjim/) describes its indoor challenge. | Useful for robot experimentation. The standalone warning mode needs neither remote control nor a WebRTC connection. |
| [commabody-gpt2](https://huggingface.co/commaai/commabody-gpt2) | A world model and robot policy trained with 194 minutes of data. The [roam example](https://github.com/commaai/bodyjim/blob/master/examples/roam.py) takes the body’s driver-camera view and wheel speeds. The [office experiment](https://blog.comma.ai/a-drive-in-the-office/) ran inference at 5 Hz on a separate RTX 3080. | The policy predicts robot actions. Its inputs, processing requirements and outputs do not fit a standalone spoken warning system. |
| [body_loop](https://github.com/geohot/body_loop) | A small learned policy trained on demonstrations of a particular office loop. | A useful reference for repeat routes. It offers no evidence for unfamiliar homes or wheelchair clearance. |
| [GNM, ViNT and NoMaD](https://github.com/robodhruv/visualnav-transformer) | Released navigation checkpoints with goal-conditioned navigation, visual route maps and exploration examples on mobile robots. | For a future experiment, replay a familiar route and evaluate landmark recognition and waypoint suggestions offline. Keep those suggestions separate from any movement decisions. |
| [Depth Anything V2 indoor metric models](https://github.com/DepthAnything/Depth-Anything-V2/tree/main/metric_depth) | Single-image estimates of indoor depth with pretrained weights. | Worth comparing against a calibrated depth sensor at measured distances. No evidence here establishes their accuracy near footrests, on drop-offs or across a fisheye lens. |

## Choice for the first standalone experiment

The [YOLOX-Nano ONNX release](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/demo/ONNXRuntime/README.md) is a compact object detector. It can report visible objects without wheel speeds or an external computer. It cannot plan a route. The [openpilot camera configurations](https://github.com/commaai/openpilot/blob/master/openpilot/common/transformations/camera.py) describe different forward optics. This experiment uses only one camera at a time and makes no stereo or distance claims.

The [VisionIPC client](https://github.com/commaai/msgq/blob/master/msgq/visionipc/visionipc_py.cc) receives the newest NV12 buffer. The [camera publisher](https://github.com/commaai/openpilot/blob/master/openpilot/system/camerad/cameras/camera_common.cc) supplies frame identifiers and capture timestamps. The worker samples padded luma and chroma planes into a 416 × 416 model input. It checks exposure, frame identity and freeze conditions. A separate process watches for a stall and rejects results over 600 ms old. The time limit is a bench parameter.

The detector selects one box by confidence and size, ignoring small and high detections. It reports a region after two successive matching observations. No object identity is spoken. Region selection can be wrong, especially when several objects overlap. Reflections, low contrast and an obscured lens can all go unrecognized.

## Evidence and limits

- A diagnostic replay used 194 decodable frames at the beginning of the first robot camera segment from the public [commabody dataset](https://huggingface.co/datasets/commaai/commabody). This is a robot-facing scene from its driver camera. It does not reproduce the two device road-camera optics. A very dark initial view led to false person predictions. A draped stand was often missed and later labelled as a person. These findings prompted a central brightness check and neutral object wording. This is an illustrative failure case, not an accuracy study.
- A local VisionIPC publisher delivered padded frames on both forward stream IDs using the [detector project's reference image](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/assets/dog.jpg). Both produced an “Object ahead” cue on virtual audio. Under Linux ARM64 emulation, CPython 3.11 and 3.12 each ran the packaged ONNX Runtime on this example. No frame rate or acoustic performance was measured on comma hardware.
- The next test needs an unoccupied stationary setup on each model. Check exposure changes, camera shutdown, elapsed capture-to-audio time, missed hazards and false alerts in the actual surroundings. The standalone guide (`README.md` in the ZIP or `docs/standalone.md` in the repository) covers installation and startup.

## Build the offline package

Use a Linux development environment with Python 3.11 or 3.12, NumPy and pip. The build verifies hashes for the upstream detector, license and [ARM64 runtimes](https://pypi.org/project/onnxruntime/1.23.2/). It leaves all external binaries under `dist`. It never downloads code during a camera session.

```sh
mkdir -p dist/arm
curl -fL https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_nano.onnx -o dist/arm/yolox_nano.onnx
curl -fL https://raw.githubusercontent.com/Megvii-BaseDetection/YOLOX/0.1.1rc0/LICENSE -o dist/arm/LICENSE-YOLOX
for abi in 311 312; do
  python -m pip download --only-binary=:all: --no-deps --platform manylinux_2_28_aarch64 \
    --python-version "$abi" --implementation cp --abi "cp$abi" --dest dist/arm onnxruntime==1.23.2
done
python scripts/build_native.py dist/arm
unzip -t dist/Wheelchair-Bot-comma.zip
```
