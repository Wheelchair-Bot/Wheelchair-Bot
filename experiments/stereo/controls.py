"""Controlled warning tests on road backgrounds. No physical calibration is created.

Every distance in this script belongs to the demo's virtual rig. Do not run
against live camera streams. An injected target is an artificial image patch,
never a label or inferred distance for anything in the source recording.
"""

from __future__ import annotations

import argparse
import io
import json
import wave
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import cv2
import numpy as np
from correspondence import warp

from wheelchair.live import cli, stereo
from wheelchair.live.speech import RATE, Speaker
from wheelchair.live.stereo_depth import StereoDepth

SCENES = {
    "background": (0, 0),
    "textured_400": (30, 80),
    "textured_750": (16, 80),
    "textured_1500": (8, 80),
    "plain_400": (30, 80),
    "thin_400": (30, 6),
    "occluded_400": (30, 80),
}
START, END = 891, 951


def missing_calibration():
    """Use the real CLI with an absent file and isolated device metadata."""
    params = SimpleNamespace(
        Params=lambda: SimpleNamespace(get_bool=lambda name: name == "IsOffroad")
    )
    output = io.StringIO()
    with TemporaryDirectory() as tmp:
        with (
            patch.dict("sys.modules", {"openpilot.common.params": params}),
            patch.object(stereo, "unit_id", return_value="test"),
            patch.object(cli, "device_name", return_value="offline"),
            patch.object(stereo, "camera_session", Mock()) as camera,
            patch.object(stereo, "Speaker", Mock()) as speaker,
            redirect_stderr(output),
        ):
            status = cli.main(
                [
                    "stereo",
                    "run",
                    "--chair",
                    "pw_999ul",
                    "--calibration",
                    str(Path(tmp) / "absent.stereo"),
                ]
            )
    if status != 1 or "absent.stereo" not in output.getvalue() or camera.called or speaker.called:
        raise AssertionError("Unexpected missing-calibration behavior")
    return {"status": status, "camera_opened": camera.called, "speaker_opened": speaker.called}


def scene(name, a, b):
    disparity, width = SCENES[name]
    if not width:
        return a, b
    rng = np.random.default_rng(1234)
    tile = rng.integers(40, 210, (80, width), dtype=np.uint8)
    if name.startswith("plain"):
        tile.fill(128)
    a, b = a.copy(), b.copy()
    start = 200 - width // 2
    a[96:176, start : start + width] = tile
    if not name.startswith("occluded"):
        b[96:176, start - disparity : start - disparity + width] = tile
    return a, b


def replay(name, images, stamps, output):
    matcher = StereoDepth(stereo._SyntheticRig())
    alerts = stereo.StereoAlerts()
    speaker = Speaker(text_only=True, words=stereo.WORDS, clip_names=alerts.CLIP_NAMES)
    stable, events, pcm = [], [], bytearray()
    # Start after the introduction would have ended. Advance the software
    # audio callback at the recorded cadence instead of using wall-clock time.
    previous = stamps[0]
    with patch.object(stereo, "boot_ns") as now:
        for i, (pair, stamp) in enumerate(zip(images, stamps)):
            frames = round((int(stamp) - int(previous)) * RATE / 1e9)
            chunk = bytearray(frames * 2)
            speaker.render(chunk, frames, None, None)
            pcm.extend(chunk)
            previous = stamp
            last = speaker.last_at
            result = matcher.observe(*scene(name, *pair))
            now.return_value = int(stamp)
            mm = alerts.update(speaker, i, int(stamp), result)
            if mm is not None:
                stable.append(mm)
            if speaker.last_at != last:
                events.append([i, speaker.last, len(pcm)])
    complete = [
        cue
        for _, cue, offset in events
        if pcm[offset : offset + len(speaker.clips[cue])] == speaker.clips[cue]
    ]
    if output:
        with wave.open(str(output), "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            wav.writeframes(pcm)
    return dict(
        stable=len(stable),
        frames=len(stamps),
        median_virtual_mm=float(np.median(stable)) if stable else None,
        started=[[i, c] for i, c, _ in events],
        complete=complete,
    )


def run(folder):
    cv2.setNumThreads(1)
    views = np.load(folder / "views.npy", mmap_mode="r")
    transform = np.load(folder / "registration.npy")
    meta = np.load(folder / "timing.npz")
    if not meta["exposed"][START:END].all():
        raise ValueError("The control window must pass both exposure checks")
    images = [(a, warp(b, transform)) for a, b in views[:, START:END].transpose(1, 0, 2, 3)]
    results = {}
    for name in SCENES:
        results[name] = replay(name, images, meta["stamps"][START:END], folder / (name + ".wav"))
    results["missing_calibration"] = missing_calibration()
    print(folder.name, results, flush=True)
    (folder / "controls.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    run(parser.parse_args().folder)
