"""Run both models on fixed, recorded inputs. No live camera or control API."""

import argparse
import hashlib
import json
import shutil
import subprocess
import time
import wave
from pathlib import Path

import numpy as np
from indoor_models import band, depth, direction, exposed, route, session

ROOT = Path(__file__).resolve().parent
# Deliberately selected examples for coverage. These are not the evaluation set.
EXAMPLES = ((2, 945), (0, 860), (1, 1085), (2, 150), (0, 360), (2, 540))
WORDS = {
    "intro": "Recorded test only. Do not use for travel.",
    "under1": "Center depth estimate under one meter.",
    "under2": "Center depth estimate under two meters.",
    "left": "Model predicts a left turn.",
    "right": "Model predicts a right turn.",
    "straight": "Model predicts straight ahead.",
    "uncertain": "Depth and direction uncertain.",
    "done": "Recorded test finished.",
}


def device_guard():
    board = (
        Path("/sys/firmware/devicetree/base/model").read_text().strip("\0\n ").split("comma ")[-1]
    )
    if board not in ("tizi", "mici"):
        raise RuntimeError("Speaker playback requires a comma 3X or four")
    from openpilot.common.params import Params

    params = Params()

    def check():
        if not params.get_bool("IsOffroad"):
            raise RuntimeError("Use only a stationary, isolated offroad device")

    check()
    return check


def verify():
    files = json.loads((ROOT / "manifest.json").read_text())
    for name in ["edge.onnx", "vint.onnx", "recording.npz", *[f"voice/{k}.wav" for k in WORDS]]:
        with (ROOT / name).open("rb") as src:
            if hashlib.file_digest(src, "sha256").hexdigest() != files[name]:
                raise ValueError(f"Check the package contents for {name}")


def sample(data, index):
    history = data[f"h{index}"]
    goal = data[f"g{index}"]
    image = data[f"d{index}"]
    if image.shape != (168, 266, 3) or image.dtype != np.float32:
        raise ValueError("Invalid depth frame")
    if history.dtype != np.uint8 or goal.dtype != np.uint8:
        raise ValueError("Invalid route frames")
    if not all(exposed(f) for f in [*history, goal, image]):
        raise ValueError("Unusable recorded image")
    return image, history, goal


def choose(meters, bearing, recorded):
    # Diagnostic playback can compare predictions with past telemetry. No
    # equivalent future-motion check would be available for a live camera.
    label = band(meters)
    predicted = direction(bearing)
    if label != "no_cue":
        return label
    return predicted if predicted == recorded else "uncertain"


def speak(cue, guard, output):
    print("Replay · " + WORDS[cue], flush=True)
    path = ROOT / "voice" / (cue + ".wav")
    with wave.open(str(path), "rb") as wav:
        if wav.getparams()[:3] != (1, 2, 48000):
            raise ValueError("Unexpected PCM format")
        samples = wav.readframes(wav.getnframes())
    if output:
        output.writeframes(samples + bytes(24000))
    if guard:
        guard()
        try:
            import sounddevice as sd
        except (ImportError, OSError):
            if not shutil.which("aplay"):
                raise
            subprocess.run(["aplay", "-q", str(path)], check=True, timeout=8)
        else:
            sd.play(np.frombuffer(samples, dtype="<i2"), 48000, blocking=True)


def run(data, count, guard, output):
    start = time.perf_counter()
    edge = session(ROOT / "edge.onnx")
    vint = session(ROOT / "vint.onnx")
    print(f"Loaded models in {time.perf_counter()-start:.2f} s.", flush=True)
    speak("intro", guard, output)
    times = []
    for index, (s, i) in enumerate(EXAMPLES[:count]):
        if guard:
            guard()
        image, history, goal = sample(data, index)
        meters, ms = depth(edge, image)
        bearing, _, vs = route(vint, history, goal)
        recorded = str(data[f"r{index}"].item())
        cue = choose(meters, bearing, recorded)
        print(
            f"Segment {s} frame {i} · center {meters:.3f} m · ViNT {bearing:+.2f}° "
            f"({direction(bearing)}) · recorded path {recorded} · depth {ms:.1f} ms "
            f"· ViNT {vs:.1f} ms",
            flush=True,
        )
        times.append(ms + vs)
        speak(cue, guard, output)
    speak("done", guard, output)
    print(
        f"{count} samples. Model calls plus normalization only, median {np.median(times):.1f} ms, "
        f"max {max(times):.1f} ms. Excludes capture, resize, file I/O and speech."
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--speaker", action="store_true", help="Play on an isolated offroad comma")
    mode.add_argument("--render", type=Path, help="Save the recorded experiment audio to WAV")
    p.add_argument("--count", type=int, choices=range(1, len(EXAMPLES) + 1), default=len(EXAMPLES))
    args = p.parse_args()
    guard = device_guard() if args.speaker else None
    print("Fixed recorded inputs only. No mobility guidance.", flush=True)
    verify()
    with np.load(ROOT / "recording.npz", allow_pickle=False) as data:
        if args.render:
            with args.render.open("xb") as out, wave.open(out, "wb") as wav:
                wav.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                run(data, args.count, None, wav)
        else:
            run(data, args.count, guard, None)


if __name__ == "__main__":
    main()
