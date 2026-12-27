"""Checks use recorded observations and local WAVs. No test imagery enters the real runs."""

import csv
import json
import wave
from collections import Counter

import numpy as np
import pytest

from experiments.indoor_stereo.measure import SCENES as OLD
from experiments.indoor_stereo.replay import RANGE_CUES, band
from wheelchair.live.speech import RATE, load_clip

from .measure import RESULTS, SCENES, edges, project
from .replay import aggregate, load, scene

REPORT = json.loads((RESULTS / "summary.json").read_text())


def test_projection_keeps_only_visible_points_and_leaves_holes():
    z = np.zeros((2, 400), np.float32)
    z[1, 230] = 400
    z[1, 270] = 800  # same pixel in camera 2, farther from the rig
    z[1, 350] = 400  # outside that image
    z[0, 230] = 500
    shared = z > 0
    shared[0] = False
    projected = project(z, shared, 32000)
    assert projected[1, 310] == 400
    assert np.count_nonzero(projected) == 1


def test_scoring_opposite_edges_does_not_reflect_a_camera():
    z = np.zeros((240, 400), np.float32)
    z[96:112, 48:64] = 400
    z[96:112, 256:272] = 400
    row = dict(x=264, raw_mm=400)
    edges(row, z, z > 0, 32000)
    assert row["left_x"] == 56 and row["right_x"] == 344
    assert row["match_x2"] == 344 and row["fixed_right_mm"] is None


@pytest.mark.parametrize("expected", REPORT["scenes"], ids=lambda s: s["name"])
def test_event_and_measurement_integrity(expected, tmp_path):
    name = expected["name"]
    rows = load(name)
    actual = scene(name, rows, tmp_path)
    assert actual == expected
    assert all(not r["stable_mm"] for r in rows if r["gate"] != "live")
    for group in actual["edges"].values():
        assert (
            group["supported"]
            <= group["located"]
            <= group["near"]
            <= group["stable"]
            <= group["active"]
            <= group["pairs"]
        )
    with wave.open(str(tmp_path / (name + ".wav")), "rb") as wav:
        assert wav.getparams()[:3] == (1, 2, RATE)
        for e in actual["events"]:
            if e["cue"] not in RANGE_CUES:
                continue
            onset = rows[e["index"]]
            assert band(onset["stable_mm"]) == e["band"] == RANGE_CUES[e["cue"]]
            wav.setpos(round(onset["elapsed_ns"] * RATE / 1e9))
            played = wav.readframes(e["samples"])
            clip = load_clip(e["cue"])
            assert played == clip[: 2 * e["samples"]]
            assert (played == clip) == e["complete"]
            if not e["complete"]:
                assert wav.tell() == round(rows[e["cut_index"]]["elapsed_ns"] * RATE / 1e9)
                assert e["reason"] and e["omitted_ms"] > 0


def test_independent_depth_cannot_change_speech(tmp_path):
    name = "foreground_occlusion"
    rows = load(name)
    scene(name, rows, tmp_path)
    wav = tmp_path / (name + ".wav")
    original = wav.read_bytes()
    for r in rows:
        for k in ("nearest_mm", "left_mm", "right_mm", "fixed_right_mm", "patch_mm"):
            r[k] = None
    missing = scene(name, rows, tmp_path)
    assert missing["compared"] == 0
    assert original == wav.read_bytes()


def test_totals_and_no_reused_recordings():
    assert not set(SCENES).intersection(OLD)
    assert len(SCENES) == len(REPORT["scenes"])
    data = {name: load(name) for name in SCENES}
    assert sum(map(len, data.values())) == 15136
    with (RESULTS / "session.csv").open() as stream:
        seen = Counter()
        for entry in csv.DictReader(stream):
            name = entry["name"]
            assert seen[name] == int(entry["index"])
            row = data[name][seen[name]]
            seen[name] += 1
            row["gate"] = entry["gate"]
            row["stable_mm"] = int(entry["stable_mm"]) if entry["stable_mm"] else None
    assert seen == {k: len(v) for k, v in data.items()}
    assert aggregate(REPORT["scenes"], data) == REPORT
    both, either = REPORT["dim_both"], REPORT["dim_either"]
    sides = sum(REPORT["edges"][k]["pairs"] for k in ("dim_left", "dim_right"))
    assert sides == both["pairs"] + either["pairs"]
    assert both["pairs"] == 132 and both["starts"] == 0
    assert both["playing"] == 1 and both["finished"] == 0
