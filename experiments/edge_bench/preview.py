"""Export short samples of actual replay output, a transcript and video captions."""

import hashlib
import subprocess
import wave
from pathlib import Path

ROOT = Path("dist/edge-bench")
RATE = 48_000
BYTES_PER_MS = 2 * RATE // 1000
PCM_SHA256 = {
    "foreground_occlusion": "6ae79589379aa78405b1da027909e6e874cfa6c25e02e7059f92b7064ea9b653",
    "mannequin_face_2": "f07ff72bf4015f2ada9314fd4911aa21973a8080781d0de9728d25f80286a9b3",
}
PREVIEW_SHA256 = "82f82df6d8078cdbc15e5166d3334d40efe0804486fe91e088010282a3b0a9ba"

TRANSCRIPT = """Wheelchair Bot · Indoor stereo warning previews
Offline software replay for stationary tests only. Never rely on these sounds or
silence for travel. Times below refer to the combined preview. The three
excerpts keep the original pauses and interruptions within each recording.

00:00.000   Foreground occlusion, from 0.00 to 5.20 seconds
00:00.000   Stereo test only.
00:02.101   Distance unavailable.
00:04.276   Close.

00:05.200   Mannequin face 2, from 2.10 to 4.70 seconds
00:05.607   Half a meter to one meter.

00:07.800   Foreground occlusion, from 14.50 seconds to the end
00:08.230   [Faint fragment. The second “Close” cuts off after 37 milliseconds.]
00:08.267   [Silence]
00:09.925   Stereo test finished.

The final fragment may be hard to hear. Only 7 of 17 distance warnings played
to completion across the 22 recordings. These examples include two complete
warnings and one interruption.
"""

# Keep brief captions on screen long enough to read, above the distance labels.
CAPTIONS = """WEBVTT

00:00:00.000 --> 00:00:01.682 line:12%
Stereo test only.

00:00:02.101 --> 00:00:03.981 line:12%
Distance unavailable.

00:00:04.276 --> 00:00:05.600 line:12%
Close.

00:00:05.751 --> 00:00:07.631 line:12%
Distance unavailable.

00:00:14.930 --> 00:00:16.610 line:12%
[Faint fragment, cut off after 37 ms]

00:00:16.625 --> 00:00:18.725 line:12%
Stereo test finished.
"""


def read_pcm(root, name):
    path = root / "audio" / f"{name}.wav"
    with wave.open(str(path), "rb") as source:
        if source.getparams()[:3] != (1, 2, RATE):
            raise ValueError(f"Expected mono 16-bit 48 kHz audio in {path}")
        data = source.readframes(source.getnframes())
    if hashlib.sha256(data).hexdigest() != PCM_SHA256[name]:
        raise ValueError(f"{name} changed. Review the transcript and captions.")
    return data


def write_wav(path, data):
    with wave.open(str(path), "wb") as dest:
        dest.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        dest.writeframes(data)


def build(root=ROOT):
    """Use exact PCM slices. Only the combined MP3 undergoes lossy encoding."""
    foreground = read_pcm(root, "foreground_occlusion")
    mannequin = read_pcm(root, "mannequin_face_2")
    clips = {
        "preview-close.wav": foreground[: 5200 * BYTES_PER_MS],
        "preview-range.wav": mannequin[2100 * BYTES_PER_MS : 4700 * BYTES_PER_MS],
        "preview-cutoff.wav": foreground[14500 * BYTES_PER_MS :],
    }
    combined = b"".join(clips.values())
    if hashlib.sha256(combined).hexdigest() != PREVIEW_SHA256:
        raise ValueError("Preview changed. Review the excerpts and transcript.")
    output = root / "web"
    output.mkdir(parents=True, exist_ok=True)
    for name, data in clips.items():
        write_wav(output / name, data)
    preview = output / "warnings-preview.wav"
    write_wav(preview, combined)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(preview),
            "-map_metadata",
            "-1",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(preview.with_suffix(".mp3")),
        ],
        check=True,
    )
    preview.with_suffix(".txt").write_text(TRANSCRIPT, encoding="utf-8")
    (output / "foreground-occlusion.vtt").write_text(CAPTIONS, encoding="utf-8")


if __name__ == "__main__":
    build()
