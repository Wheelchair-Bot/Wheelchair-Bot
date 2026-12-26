"""Standalone AGNOS camera bench. Never imports a vehicle or robot control API."""

from __future__ import annotations

import multiprocessing
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from wheelchair.wheelchairs.profiles import PROFILES

from .depth import SensorError
from .speech import Speaker
from .vision import CAMERA_WORDS, CameraDetector, Detection, ExposureError

# openpilot/cereal/visionipc.py. No cabin stream in the allowlist.
ROAD_STREAMS = {"wide": 2, "narrow": 0}
FRAME_LIMIT_NS = 600_000_000  # Bench expiry policy, not a reaction-time guarantee.


def boot_ns() -> int:
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)


def offroad(params):
    if not params.get_bool("IsOffroad"):
        raise SensorError("This test requires an isolated offroad device")


def camera_env(camera: str) -> dict[str, str]:
    env = os.environ.copy()
    for name in ("DISABLE_WIDE_ROAD", "DISABLE_ROAD", "LOG_RAW_FRAMES", "DEBUG_FRAMES"):
        env.pop(name, None)
    env["DISABLE_DRIVER"] = "1"
    if camera != "stereo":
        env["DISABLE_ROAD" if camera == "wide" else "DISABLE_WIDE_ROAD"] = "1"
    return env


@contextmanager
def camera_session(params, camera: str, start_camera: bool):
    """Leave existing publishers untouched. Reap only the bench child we started."""
    from msgq.visionipc import VisionIpcClient

    offroad(params)
    available = VisionIpcClient.available_streams("camerad", False)
    child = None
    if start_camera:
        if available:
            raise SensorError("Camera service already active. Omit --start-camera to attach")
        root = Path("/data/openpilot")
        binary = root / "openpilot/system/camerad/camerad"
        if not binary.is_file():
            binary = root / "system/camerad/camerad"
        child = subprocess.Popen(
            [str(binary)], cwd=binary.parent, env=camera_env(camera), stdin=subprocess.DEVNULL
        )
    else:
        required = set(ROAD_STREAMS.values()) if camera == "stereo" else {ROAD_STREAMS[camera]}
        if not required.issubset(available):
            raise SensorError("A requested camera is offline. See --start-camera instructions")
    try:
        yield
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def read_frame(client, detector: CameraDetector):
    buf = client.recv(200)
    if buf is None:
        return None
    sequence, stamp = client.frame_id, client.timestamp_sof
    # camerad sends frame_id and the two timestamps. The optional VisionIPC
    # "valid" member isn't set by the publisher. Check the actual frame instead.
    if not 0 < stamp <= client.timestamp_eof <= boot_ns() or boot_ns() - stamp > FRAME_LIMIT_NS:
        raise SensorError("Bad or expired camera timestamps")
    if buf.frame_id != sequence:
        raise SensorError("Camera buffer already recycled")
    detection = detector.observe(buf, stamp)
    if buf.frame_id != sequence:
        raise SensorError("Camera buffer changed during inference")
    return sequence, stamp, detection


def camera_worker(pipe, camera: str, model: Path, service="camerad"):
    """Keep native inference and blocking camera calls out of the audio watchdog."""
    try:
        from msgq.visionipc import VisionIpcClient

        detector = CameraDetector(model)
        client = VisionIpcClient(service, ROAD_STREAMS[camera], True)
        deadline = time.monotonic() + 8
        while not client.connect(False):
            if time.monotonic() >= deadline:
                raise SensorError("No forward camera stream")
            time.sleep(0.1)
        exposure_deadline = time.monotonic() + 2
        while True:
            try:
                result = read_frame(client, detector)
            except ExposureError:
                if time.monotonic() < exposure_deadline:
                    continue
                raise
            if result is not None:
                exposure_deadline = 0
                pipe.send(result)
    except Exception as error:
        pipe.send(str(error) or type(error).__name__)
    finally:
        pipe.close()


class CameraAlerts:
    """Require matching image regions in successive samples. Never queue speech."""

    def __init__(self):
        self.sequence = -1
        self.stamp = 0
        self.previous = None

    def update(self, speaker: Speaker, sequence: int, stamp: int, detection: Detection | None):
        now = boot_ns()
        if (
            sequence <= self.sequence
            or stamp <= self.stamp
            or not 0 <= now - stamp <= FRAME_LIMIT_NS
            or (self.stamp and stamp - self.stamp > FRAME_LIMIT_NS)
        ):
            raise SensorError("Stale or out-of-order camera results")
        self.sequence, self.stamp = sequence, stamp
        speaker.check()
        cue = detection.cue if detection else None
        if cue and cue == self.previous:
            cooldown = 4.0 if speaker.last == cue else 2.3
            if now / 1e9 - speaker.last_at >= cooldown:
                speaker.say(cue, now / 1e9)
        self.previous = cue


def monitor(reader, params, speaker: Speaker, seconds: int):
    alerts = CameraAlerts()
    startup_deadline = boot_ns() + 20_000_000_000
    stop_at = 0
    report_at = 0
    while not stop_at or boot_ns() < stop_at:
        offroad(params)
        if not reader.poll(FRAME_LIMIT_NS / 1e9):
            if not stop_at and boot_ns() < startup_deadline:
                continue
            raise SensorError("Camera or inference timed out")
        message = reader.recv()
        if isinstance(message, str):
            raise SensorError(message)
        offroad(params)
        alerts.update(speaker, *message)
        now = boot_ns()
        if not stop_at:
            stop_at = now + seconds * 1_000_000_000
        if now >= report_at:
            age_ms = (now - alerts.stamp) / 1e6
            detail = alerts.previous or "no selected object"
            print(f"Frame {alerts.sequence} · {detail} · age {age_ms:.0f} ms", flush=True)
            report_at = now + 1_000_000_000


def run_native(args, device: str):
    from openpilot.common.params import Params

    # Never play even the introduction over a running driving session.
    params = Params()
    offroad(params)
    print(f"{device} · {PROFILES[args.chair].name} · {args.camera} camera", flush=True)
    print("Stationary test. Image location only. Silence gives no clearance.", flush=True)
    ctx = multiprocessing.get_context("spawn")
    with Speaker(words=CAMERA_WORDS) as speaker:
        speaker.say("testOnly", boot_ns() / 1e9)
        try:
            with camera_session(params, args.camera, args.start_camera):
                reader, writer = ctx.Pipe(duplex=False)
                worker = ctx.Process(target=camera_worker, args=(writer, args.camera, args.model))
                worker.start()
                writer.close()
                try:
                    monitor(reader, params, speaker, args.seconds)
                except (Exception, KeyboardInterrupt):
                    # Fault speech takes priority over waiting for native cleanup.
                    speaker.say("unavailable", boot_ns() / 1e9)
                    raise
                finally:
                    reader.close()
                    if worker.is_alive():
                        worker.terminate()
                    worker.join(timeout=1)
                    if worker.is_alive():
                        worker.kill()
                        worker.join()
        except (Exception, KeyboardInterrupt):
            if speaker.last != "unavailable":
                speaker.say("unavailable", boot_ns() / 1e9)
            speaker.finish()
            raise
        speaker.say("finished", boot_ns() / 1e9)
        speaker.finish()
