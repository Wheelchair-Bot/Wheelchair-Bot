"""After replay and stress, run python -m experiments.stereo_v7.publish with FFmpeg."""

import hashlib
import json
import shutil
import subprocess
import wave
from pathlib import Path

from experiments.stereo_v5.replay import SCENES
from wheelchair.live import stereo
from wheelchair.live.speech import RATE, load_clip

from .replay import RESULTS, ROOT
from .report import build

MEDIA = Path("media/stereo-v7")
TABLES = ("comparison.json", "diagnosis.csv", "decisions.csv", "warnings.csv", "stress.csv")
# The preview includes both far warnings. The single far button plays the first.
EXCERPTS = (
    ("cables_3", "stereoClose", "preview-close.wav"),
    ("mannequin_5", "stereoFar", "preview-far.wav"),
    ("table_local_light_changes", "stereoMid", "preview-middle.wav"),
    ("mannequin_4", "stereoFar", None),
)


def read_pcm(path):
    with wave.open(str(path)) as wav:
        if wav.getparams()[:3] != (1, 2, RATE):
            raise ValueError(f"Expected mono 16-bit {RATE} Hz audio in {path}")
        return wav.readframes(wav.getnframes())


def excerpts(folder, timeline):
    """Verify the montage sample for sample against the four rendered replays."""
    parts = []
    lines = []
    for entry, (name, cue, filename) in zip(timeline, EXCERPTS, strict=True):
        pcm = read_pcm(folder / "audio" / f"{name}.wav")
        prompt = load_clip(stereo.StereoAlerts.CLIP_NAMES[cue])
        pos = pcm.index(prompt)
        if entry["name"] != name or abs(pos / 2 - entry["source_s"] * RATE) > 3:
            raise ValueError(f"Wrong recording or warning time for {name}")
        if parts:
            parts.append(bytes(RATE))  # Half a second between recordings.
        offset = sum(map(len, parts))
        start = offset / (2 * RATE)
        words = stereo.WORDS[cue]
        if not offset:
            lines.append(f"00:00.000   {stereo.WORDS[stereo.OPENING]}   ({entry['title']})")
            words = stereo.WORDS[stereo.OPENING] + " " + words
            start += pos / (2 * RATE)
        if entry["words"] != words or abs(offset / 2 - entry["start"] * RATE) > 3:
            raise ValueError(f"Preview transcript differs for {name}")
        lines.append(
            f"00:{start:06.3f}   {stereo.WORDS[cue]}   "
            f"({entry['title']}, original warning at {entry['source_s']:.3f} s)"
        )
        part = pcm[pos if offset else 0 : pos + len(prompt)]
        parts.append(part)
        if filename:
            with wave.open(str(folder / filename), "wb") as wav:
                wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                wav.writeframes(part)

    montage = b"".join(parts)
    if montage != read_pcm(folder / "new-warnings.wav"):
        raise ValueError("Preview no longer matches the four rendered warnings")
    seconds = len(montage) / (2 * RATE)
    lines.append(f"00:{seconds:06.3f}   [End]")
    (folder / "warnings-preview.txt").write_text(
        f"Wheelchair Bot v7 · Four new distance warnings · {seconds:.2f} seconds\n\n"
        "Stationary software replay only. No comma device, wheelchair or speaker was tested.\n"
        "Never use a warning or silence to decide whether to move.\n\n"
        "Times on the left refer to this preview. The four recordings are separate.\n\n"
        + "\n".join(lines)
        + "\n",
        encoding="utf-8",
    )


def publish(root=ROOT, results=RESULTS, folder=MEDIA):
    build(root, results, checkout=folder)
    excerpts(folder, json.loads((root / "preview.json").read_text()))
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(folder / "new-warnings.wav"),
            "-map_metadata",
            "-1",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(folder / "warnings-preview.mp3"),
        ],
        check=True,
    )
    for name in TABLES:
        shutil.copyfile(results / name, folder / name)
    # Allow only these outputs into Pages, even when a checkout contains local files.
    names = {
        "index.html",
        "new-warnings.wav",
        "warnings-preview.txt",
        "warnings-preview.mp3",
        *TABLES,
        *(f"audio/{scene}.wav" for scene in SCENES),
        *(name for _, _, name in EXCERPTS if name),
    }
    with (folder / "checksums.sha256").open("w") as manifest:
        for name in sorted(names):
            digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
            manifest.write(f"{digest}  {name}\n")


if __name__ == "__main__":
    publish()
