# comma camera timing replay

The [standalone camera test](standalone.md) consumes actual forward image buffers using VisionIPC. Read the [navigation model review](navigation-models.md) for its limitations.

For the separate OAK-D Lite pipeline with detection and speech on a laptop, comma 3X or comma four, see [Live depth and spoken warnings](live-depth.md). This page only describes the simulator timing adapter.

This is a receive-only timing experiment for a simulator. It does not process camera images, find objects, calculate routes in the real world, steer, brake, publish control messages or connect to wheelchair wiring. All obstacle warnings describe the virtual apartment.

## Listen without a device

Open [the simulator](../media/Wheelchair-Bot.html), select **comma camera replay** and choose **comma 3X** or **comma four**. Apply the change and play the demo. The samples use a synthetic 20 Hz stream with 13 missing IDs and a 700 ms interval between messages. The simulation stops about three seconds into the run. Choose **Off** to return to normal practice.

To test the full file path from the repository root, install the [Python tools](../README.md#development) and run either command.

```sh
wheelchair-comma --file examples/comma/tizi.jsonl > timing-3x.json
wheelchair-comma --file examples/comma/mici.jsonl > timing-four.json
```

Choose **Local timing file** in the same dialog, open the resulting JSON, check the device and gap summary, then select **Apply and reset**. The timeline begins on movement. Pausing freezes simulated time. A gap **at least 250 ms**, including silence at the end of a short recording, latches a simulated stop until reset or restart. The threshold is a fault-injection parameter. It does not establish a safe latency for any vehicle.

## Optional developer input

The [openpilot event schema](https://github.com/commaai/openpilot/blob/master/openpilot/cereal/log.capnp) identifies `tizi` as comma 3X and `mici` as comma four. The [service definitions](https://github.com/commaai/openpilot/blob/master/openpilot/cereal/services.py) list the narrow and wide road camera streams. A local decoded JSONL export can use `deviceState` or `initData` for identity, plus `narrowRoadCameraState` or the older `roadCameraState`. Pass `--wide` to use `wideRoadCameraState` instead.

Each synthetic [JSONL example](../examples/comma/mici.jsonl) contains one event per line. Selected events require `valid: true`, camera events need an integer frame ID and monotonic nanosecond timestamp. The exporter rejects conflicting devices, mixed narrow stream names, invalid selected events, duplicate or decreasing timestamps or IDs, fewer than two frames and segments over 5,000 frames or 180 seconds.

For a trusted local binary log, the optional reader uses [openpilot’s cereal schemas](https://github.com/commaai/openpilot/blob/8acf04083f23506c550aec6d19a8725c7c90a737/openpilot/cereal/__init__.py) via pycapnp. Use a matching openpilot development environment with opendbc and zstandard available. The reader accepts a single uncompressed, bzip2 or zstd segment up to 256 MiB before and after decompression. Use a short full-rate segment. A downsampled log can deliberately trigger the timeout. These examples run the standalone module from this repository while keeping openpilot importable.

```sh
python src/wheelchair/comma.py --file /path/to/local/rlog.zst > timing.json
python src/wheelchair/comma.py --file /path/to/local/rlog.zst --wide > wide.json
```

A separate bench-only mode briefly subscribes to existing local device and road camera state publishers. Only use it in a compatible development environment on an isolated, stationary bench with no vehicle or chair connected. It will neither start camera services nor enable openpilot.

```sh
python src/wheelchair/comma.py --bench-seconds 10 > timing.json
```

The output retains only format version, device family, selected camera, relative event times in milliseconds and skipped ID count. A skipped ID count is not a measurement of processing latency or proof that the image was usable. Raw logs can contain sensitive data. Keep them local, outside version control. The browser reads only the timing JSON, up to 256,000 bytes.

## Validation boundary

JSONL conversion, privacy filtering, malformed inputs, timeout behavior, browser import and synthetic scenarios have automated tests. The optional [schema check](../scripts/check_cereal_replay.py) generated synthetic binary events and round-tripped both cameras and both device types in all three encodings using [openpilot revision 8acf040](https://github.com/commaai/openpilot/tree/8acf04083f23506c550aec6d19a8725c7c90a737/openpilot/cereal), opendbc 0.3.1, pycapnp 2.3.0 and zstandard 0.26.0. To repeat it from the repository root with the same dependencies and openpilot importable, run `PYTHONPATH="$PWD/src:$PYTHONPATH" python scripts/check_cereal_replay.py`.

Local subscriptions were tested with stand-ins. No real comma device, real recording, wheelchair electronics or physical alert performance was tested. The [automotive compatibility list](https://comma.ai/vehicles) is separate from [wheelchair geometry](wheelchair-support.md). Do not install this project as driving software.

[Why the camera and LiDAR detector is unsuitable for this task](autonomous-driving-review.md)
