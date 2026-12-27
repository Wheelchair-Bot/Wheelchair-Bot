"""Offline regression checks on the recorded observations, without scene downloads."""

import json
import wave

import numpy as np
import pytest

from experiments.indoor_stereo.compare import count, frames, group
from experiments.indoor_stereo.eth3d import nearest, patch
from experiments.indoor_stereo.replay import OUT, RANGE_CUES, band, load, run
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
            original = load_clip(event["cue"])
            assert event["complete"] and 2 * event["samples"] == len(original)
            if event["cue"] not in RANGE_CUES:
                continue
            row = rows[event["index"]]
            assert row["gate"] == "live"
            assert band(row["stable_mm"]) == event["band"] == RANGE_CUES[event["cue"]]
            wav.setpos(round(row["elapsed_ns"] * RATE / 1e9))
            sample = wav.readframes(event["samples"])
            assert sample == original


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


def test_coverage_uses_all_measured_pairs_and_counts_speech_separately():
    report = json.loads((OUT / "comparison.json").read_text())
    observations = frames(OUT)
    assert len(observations) == report["pairs"] == BASELINE["all"]["pairs"]
    starts = {
        (s["name"], e["index"]) for s in BASELINE["scenes"] for e in s["events"] if "index" in e
    }
    for key, result in report["groups"].items():
        subset = {i: r for i, r in observations.items() if key in group(r)}
        assert count(list(subset.values())) == result["after"]
        assert result["before"]["measured"] == len(subset)
        assert report["after"]["starts_by_group"][key] == len(starts.intersection(subset))
    for threshold in ("1m", "50cm"):
        groups = report["groups"]
        left, right, total = (
            groups[f"{side}_under_{threshold}"]["after"] for side in ("left", "right", "edge")
        )
        assert all(left[key] + right[key] == total[key] for key in total)
