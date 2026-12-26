"""Summarize the local replay. Embed only software audio, never camera frames or logs."""

import argparse
import base64
import hashlib
import json
import subprocess
import wave
from html import escape
from pathlib import Path

import numpy as np

TITLES = {
    "threex": "3X · daylight highway",
    "stop": "Four · daylight traffic",
    "four": "Four · night traffic",
}
FILES = ("summary", "capture", "pixels", "controls", "stress")
EXAMPLES = (
    ("threex", "textured_400", "3X · textured · 40 cm", "Under half a meter."),
    ("stop", "textured_750", "Four · textured · 75 cm", "Half a meter to one meter."),
    ("four", "textured_1500", "Four · textured · 1.5 m", "One to two meters."),
    ("stop", "plain_400", "Four · plain · 40 cm", "Distance unavailable."),
    ("threex", "thin_400", "3X · thin · 40 cm", "Under… [canceled]"),
    ("stop", "thin_400", "Four · thin · 40 cm", "Distance unavailable."),
    ("four", "thin_400", "Four at night · thin · 40 cm", "Under half a meter."),
)


def preview(root):
    """Prepend the kit's test notice and preserve the seven complete replay windows."""
    intro = Path(__file__).resolve().parents[2] / "src/wheelchair/live/audio/stereoTest.wav"
    output = root / "Stereo-replay.wav"
    with wave.open(str(output), "wb") as audio:
        audio.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        paths = [root / folder / (name + ".wav") for folder, name, *_ in EXAMPLES]
        for path in [intro, *paths]:
            with wave.open(str(path), "rb") as clip:
                if clip.getparams()[:3] != audio.getparams()[:3]:
                    raise ValueError(f"Unexpected audio format in {path}")
                audio.writeframes(clip.readframes(clip.getnframes()))
            if path == intro:
                audio.writeframes(bytes(48000 // 2 * 2))
    mp3 = output.with_suffix(".mp3")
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
            str(mp3),
        ],
        check=True,
    )
    return base64.b64encode(mp3.read_bytes()).decode()


def build(root):
    cases, cards, audio = {}, [], []
    for folder, title in TITLES.items():
        data = {k: json.loads((root / folder / (k + ".json")).read_text()) for k in FILES}
        timing = np.load(root / folder / "timing.npz")
        passed = timing["exposed"]
        bars = []
        for group in np.split(passed, 60):
            level = "all" if group.all() else "some" if group.any() else "none"
            bars.append(f'<i class="{level}" data-count="{int(group.sum())}"></i>')
        info = data["summary"]
        first = np.flatnonzero(passed)[0]
        stamps = timing["stamps"]
        info["first_exposed_s"] = round((int(stamps[first]) - int(stamps[0])) / 1e9, 3)
        cases[folder] = data
        cards.append(
            f'<article><h3>{escape(title)}</h3><b>{info["both_exposed"]:,} / 1,200</b> pairs'
            f' passed exposure · {info["max_skew_us"]:.1f} µs maximum start difference'
            f'<div class="timeline" aria-hidden="true">{"".join(bars)}</div></article>'
        )
    indoor = root / "indoor.json"
    reference = Path(__file__).with_name("results.json")
    cases["indoor_timing_only"] = (
        json.loads(indoor.read_text())
        if indoor.exists()
        else json.loads(reference.read_text())["indoor_timing_only"]
    )
    cases["example_sha256"] = {}
    for folder, name, title, words in EXAMPLES:
        clip = (root / folder / (name + ".wav")).read_bytes()
        cases["example_sha256"][f"{folder}/{name}.wav"] = hashlib.sha256(clip).hexdigest()
        b64 = base64.b64encode(clip).decode()
        audio.append(
            f'<article class="clip"><div><h3>{title}</h3>“{words}”</div>'
            f'<audio aria-label="{title}" controls preload="none" '
            f'src="data:audio/wav;base64,{b64}"></audio></article>'
        )
    output = root / "results.json"
    if reference.resolve() == output.resolve():
        raise ValueError("Choose a separate output directory")
    output.write_text(json.dumps(cases, indent=2) + "\n")
    # The narrative and transcripts describe a specific run. Never label a
    # changed result with the old interpretation, even if a cue merely started.
    if cases != json.loads(reference.read_text()):
        raise ValueError(
            f"Replay changed. Compare {output} with {reference} before rebuilding HTML."
        )
    document = Path(__file__).with_name("report.html").read_text()
    document = document.replace("<!--TIMING-->", "".join(cards)).replace(
        "<!--AUDIO-->", "".join(audio)
    )
    document = document.replace("{{PREVIEW}}", preview(root))
    (root / "Stereo-replay.html").write_text(document)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(parser.parse_args().root)
