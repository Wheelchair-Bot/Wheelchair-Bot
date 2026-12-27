"""Build a timed listening comparison after the v4 replay and offline report."""

import hashlib
import subprocess
import wave
from pathlib import Path

ROOT = Path("dist/stereo-v4")
RATE = 48_000
PCM_SHA256 = "c226b6c333de64bfe413881e682ed6b36d5b9bf85ce83e0ed24dbd561ee1d639"

TRANSCRIPT = """Wheelchair Bot · Indoor stereo warning comparison · 12 seconds

Software replay for stationary bench tests only. Do not rely on speech or
silence to decide whether to move. Times refer to the combined preview.
Each excerpt keeps the original timing and any interruption.

00:00.000   Plant 2 in dim light, v3, first 2.60 seconds
00:00.000   Stereo test only.
00:02.101   [The beginning of “Close” cuts off after 111 milliseconds.]
00:02.212   [Silence]

00:02.600   Plant 2 in dim light, v4, first 2.60 seconds
00:02.600   Stereo test only.
00:04.296   Close.

00:05.200   Trashbin, v4, from 4.00 to 6.40 seconds
00:05.476   Half a meter to one meter.

00:07.600   Boxes, v4, from 32.90 to 35.00 seconds
00:07.877   One to two meters.

00:09.700   Foreground occlusion, v4, from 5.35 to 7.65 seconds
00:10.101   Distance unavailable.

In Plant 2, the updated word lasted 457 milliseconds. The nearest measured
surface briefly changed distance bands while the word played.
Across 36 ETH3D replays, all 46 v4 distance warnings finished. Only 37
agreed with the nearest measured band throughout. In 21 recordings, v4
gave no distance warning. No physical comma or wheelchair was tested.
"""


def excerpt(path, start_ms, end_ms):
    """Read a mono PCM slice without changing the level or removing silence."""
    with wave.open(str(path), "rb") as source:
        if source.getparams()[:3] != (1, 2, RATE) or source.getnframes() < end_ms * RATE // 1000:
            raise ValueError(f"Expected a complete mono 16-bit 48 kHz track in {path}")
        source.setpos(start_ms * RATE // 1000)
        return source.readframes((end_ms - start_ms) * RATE // 1000)


def build(root=ROOT):
    audio = root / "audio"
    clips = {
        "preview-before.wav": excerpt(root / "baseline/plant_2.wav", 0, 2600),
        "preview-after.wav": excerpt(audio / "plant_2.wav", 0, 2600),
        "preview-ranges.wav": (
            excerpt(audio / "trashbin.wav", 4000, 6400)
            + excerpt(audio / "boxes.wav", 32900, 35000)
            + excerpt(audio / "foreground_occlusion.wav", 5350, 7650)
        ),
    }
    combined = b"".join(clips.values())
    if hashlib.sha256(combined).hexdigest() != PCM_SHA256:
        raise ValueError("Replay changed. Review the excerpts and timed transcript.")
    clips["warnings-preview.wav"] = combined
    output = root / "preview"
    output.mkdir(exist_ok=True, parents=True)
    for name, pcm in clips.items():
        with wave.open(str(output / name), "wb") as dest:
            dest.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            dest.writeframes(pcm)
    # Only the compact listening copy uses lossy encoding.
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(output / "warnings-preview.wav"),
            "-map_metadata",
            "-1",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(output / "warnings-preview.mp3"),
        ],
        check=True,
    )
    (output / "warnings-preview.txt").write_text(TRANSCRIPT, encoding="utf-8")


if __name__ == "__main__":
    build()
