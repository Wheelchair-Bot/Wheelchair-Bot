"""Build a 11.75 s listening preview from the WAVs produced by the indoor replay."""

import hashlib
import subprocess
import wave
from pathlib import Path

ROOT = Path("dist/indoor-stereo")
RATE = 48000
# Milliseconds of the recording, including the original gaps between words.
EXCERPTS = (
    ("desk_3", 0, 7200),
    ("boxes", 2900, 5350),
    ("terrains_67", 3100, 5200),
)
PCM_SHA256 = "c0910214c0b2e05c76644114dbd6eef54060eaff8db1c20fe6ed6c7c3c5ecd5d"


def build(root=ROOT):
    """Keep the original gaps and cancellations. Join only between recordings."""
    pcm = bytearray()
    for name, start, end in EXCERPTS:
        path = root / "audio" / f"{name}.wav"
        with wave.open(str(path), "rb") as source:
            if source.getparams()[:3] != (1, 2, RATE):
                raise ValueError(f"Expected mono 16-bit 48 kHz audio in {path}")
            source.setpos(start * RATE // 1000)
            pcm.extend(source.readframes((end - start) * RATE // 1000))

    if hashlib.sha256(pcm).hexdigest() != PCM_SHA256:
        raise ValueError("Replay changed. Review the excerpts and transcript before publishing.")

    output = root / "pages" / "Indoor-stereo-preview.wav"
    output.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output), "wb") as dest:
        dest.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        dest.writeframes(pcm)

    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(output),
            "-map_metadata",
            "-1",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "96k",
            str(output.with_suffix(".mp3")),
        ],
        check=True,
    )


if __name__ == "__main__":
    build()
