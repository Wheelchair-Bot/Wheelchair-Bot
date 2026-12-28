"""Verify the published transcript against the unedited v3 and v4 speech samples."""

import shutil
import subprocess
import wave

import pytest

from experiments.edge_bench import replay as previous
from experiments.indoor_stereo.replay import WORDS
from wheelchair.live.speech import RATE, load_clip

from . import preview, replay


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="Preview encoding requires FFmpeg")
def test_preview_keeps_the_interruption_and_all_original_pauses(tmp_path):
    previous.scene("plant_2", previous.load("plant_2"), tmp_path / "baseline")
    for name in ("plant_2", "trashbin", "boxes", "foreground_occlusion"):
        replay.scene(name, replay.load(name), tmp_path / "audio")
    preview.build(tmp_path)
    output = tmp_path / "preview"

    def read(name):
        with wave.open(str(output / name), "rb") as source:
            assert source.getparams()[:3] == (1, 2, RATE)
            return source.readframes(source.getnframes())

    pcm = read("warnings-preview.wav")
    parts = ("preview-before.wav", "preview-after.wav", "preview-ranges.wav")
    assert pcm == b"".join(read(name) for name in parts)
    transcript = (output / "warnings-preview.txt").read_text(encoding="utf-8")
    cursor = 0
    for cue in (
        "stereoTest",
        "cut",
        "stereoTest",
        "stereoClose",
        "stereoMid",
        "stereoFar",
        "noDepth",
    ):
        if cue == "cut":
            clip = load_clip("stereoClose")[: 2 * 5308]
            words = "[The beginning of “Close” cuts off after 111 milliseconds.]"
        else:
            clip = load_clip(cue)
            words = WORDS[cue]
        start = pcm.index(clip, cursor)
        assert start % 2 == 0 and not any(pcm[cursor:start])
        assert f"00:{start / (2 * RATE):06.3f}   {words}" in transcript
        cursor = start + len(clip)
    assert not any(pcm[cursor:])
    decoded = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(output / "warnings-preview.mp3"),
            "-f",
            "s16le",
            "-",
        ]
    )
    assert len(decoded) == len(pcm) == 12 * 2 * RATE
