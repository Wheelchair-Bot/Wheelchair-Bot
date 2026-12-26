"""Offline regression checks on the recorded observations, without scene downloads."""

import json
import wave

import numpy as np
import pytest

from experiments.indoor_stereo.eth3d import nearest, patch
from experiments.indoor_stereo.replay import OUT, RANGES, band, load, run
from wheelchair.live.speech import RATE, load_clip
from wheelchair.live.stereo_depth import Surface

BASELINE = json.loads((OUT / "summary.json").read_text())


@pytest.mark.parametrize("scene", BASELINE["scenes"], ids=lambda s: s["name"])
def test_recording(scene, tmp_path):
    rows = load(scene["name"])
    actual = run(scene["name"], rows, tmp_path)
    assert actual == scene
    assert actual["same"] + actual["farther"] + actual["closer"] == actual["compared"]
    assert actual["compared"] <= actual["active"] <= actual["measured"]
    if actual["status"] == "stopped":
        stop = next(i for i, r in enumerate(rows) if r["gate"] == "stop")
        assert not any(r["stable_mm"] for r in rows[stop:])
    with wave.open(str(tmp_path / (scene["name"] + ".wav")), "rb") as wav:
        assert wav.getframerate() == RATE
        for event in actual["events"]:
            if event["cue"] not in RANGES:
                continue
            row = rows[event["index"]]
            assert row["gate"] == "live"
            assert band(row["stable_mm"]) == event["cue"]
            wav.setpos(round(row["elapsed_ns"] * RATE / 1e9))
            sample = wav.readframes(event["samples"])
            original = load_clip(event["cue"])
            assert sample == original[: len(sample)]
            assert (sample == original) == event["complete"]


def test_reference_cannot_change_warning_timing(tmp_path):
    name = "desk_3"
    rows = load(name)
    baseline = run(name, rows, tmp_path)
    original = (tmp_path / (name + ".wav")).read_bytes()
    for row in rows:
        row["nearest_mm"] = row["patch_mm"] = None
    unknown = run(name, rows, tmp_path)
    assert original == (tmp_path / (name + ".wav")).read_bytes()
    assert unknown["compared"] == unknown["scored"] == 0
    assert unknown["stable"] == baseline["stable"] > 0


def test_dropouts_and_missing_references():
    # Scalar depth statistics only. No test images enter the detection pipeline.
    z = np.full((16, 16), 600.0)
    shared = np.ones_like(z, dtype=bool)
    shared[:4] = False
    z[4, 0:2] = [400, 800]
    assert nearest(z, shared) == (None, None, None)
    z[4, 0:2] = 600
    assert nearest(z, shared) == (600, 8, 8)
    z[7, 7:10] = 0
    assert patch(z, Surface(600, 8, 8)) is None
