"""Check all replay outputs offline from saved observations and production clips."""

import csv
import json
import wave

import pytest

from experiments.indoor_stereo.replay import RANGE_CUES, band
from wheelchair.live.speech import RATE, load_clip

from .measure import RESULTS, SCENES
from .replay import archive, comparison, load, restore_sessions, scene, summarize


@pytest.fixture(scope="module")
def report():
    return json.loads((RESULTS / "summary.json").read_text())


@pytest.mark.parametrize("name", SCENES)
def test_recorded_session(name, report, tmp_path):
    expected = next(s for s in report["scenes"] if s["name"] == name)
    rows = load(name)
    actual = scene(name, rows, tmp_path)
    assert actual == expected
    assert all(r["stable_mm"] is None for r in rows if r["gate"] != "live")
    assert all(r["raw_mm"] is not None for r in rows if r["stable_mm"] is not None)
    if actual["stop_s"] is not None:
        stop = next(i for i, r in enumerate(rows) if r["gate"] == "stop")
        assert all(r["gate"] == "stopped" for r in rows[stop + 1 :])
    for group in actual["edges"].values():
        assert group["active"] + group["stopped"] <= group["pairs"]
        assert group["supported"] <= group["located"] <= group["near"] <= group["stable"]
        assert group["stable"] <= group["active"]

    with wave.open(str(tmp_path / (name + ".wav")), "rb") as wav:
        assert wav.getparams()[:3] == (1, 2, RATE)
        for event in actual["events"]:
            if event["cue"] not in RANGE_CUES:
                continue
            row = rows[event["index"]]
            assert row["gate"] == "live"
            assert band(row["stable_mm"]) == event["band"] == RANGE_CUES[event["cue"]]
            wav.setpos(round(row["elapsed_ns"] * RATE / 1e9))
            actual_pcm = wav.readframes(event["samples"])
            clip = load_clip(event["cue"])
            assert actual_pcm == clip[: 2 * event["samples"]]
            assert (actual_pcm == clip) == event["complete"]
            if not event["complete"]:
                cutoff = rows[event["cut_index"]]
                assert wav.tell() == round(cutoff["elapsed_ns"] * RATE / 1e9)
                assert event["omitted_ms"] > 0 and event["reason"]


def test_reports_compare_identical_pairs_and_count_every_warning(report):
    data = {name: load(name) for name in SCENES}
    restore_sessions(data, RESULTS)
    assert set(data) == {s["name"] for s in report["scenes"]}
    assert len(report["scenes"]) == len(SCENES) == 36
    assert summarize(report["scenes"], data) == report
    groups = comparison(report["scenes"], data)
    assert groups == json.loads((RESULTS / "comparison.json").read_text())
    for name, pairs, starts, finished in (
        ("first14", 7552, 26, 26),
        ("additional22", 15136, 17, 7),
        ("all", 22688, 43, 33),
    ):
        old, new = groups[name]["v3"], groups[name]["v4"]
        assert old["all"]["pairs"] == new["all"]["pairs"] == pairs
        assert old["speech"]["starts"] == starts
        assert old["speech"]["finished"] == finished
        for side in old["edges"]:
            assert old["edges"][side]["pairs"] == new["edges"][side]["pairs"]
        for run in (old, new):
            counts = run["continuity"]
            assert counts["close_first"] == (
                counts["close_both"] + counts["close_then_missing"] + counts["close_then_farther"]
            )
            speech = run["speech"]
            assert speech["finished"] + sum(speech["interruptions"].values()) == speech["starts"]
    old = groups["additional22"]["v3"]
    assert old["edges"]["dim_left"]["located"] == 1
    assert old["edges"]["dim_right"]["located"] == 17
    assert old["dim_both"]["pairs"] == 132
    baseline, updated = groups["all"]["v3"], groups["all"]["v4"]
    assert updated["speech"]["finished"] == updated["speech"]["starts"] == 46
    assert updated["speech"]["matched"] == 37
    assert updated["speech"]["dim_finished"] == 9
    assert updated["speech"]["sessions"] == 15
    assert all(e["complete"] for s in report["scenes"] for e in s["events"])
    for side in ("dim_left", "dim_right"):
        for key in ("supported", "located"):
            assert updated["edges"][side][key] > baseline["edges"][side][key]
    assert updated["continuity"]["close_both"] > baseline["continuity"]["close_both"]
    assert updated["close_errors"] == {"too_far": 44, "too_close": 151}
    with (RESULTS / "warnings.csv").open() as stream:
        events = list(csv.DictReader(stream))
    assert [(e["name"], int(e["index"]), e["complete"]) for e in events] == [
        (s["name"], e["index"], str(e["complete"]))
        for s in report["scenes"]
        for e in s["events"]
        if "index" in e
    ]
    data["plant_2"][0]["left_mm"] = -1
    with pytest.raises(ValueError, match="Reference or input changed"):
        archive(data)


def test_scoring_cannot_drive_speech(tmp_path):
    name = "foreground_occlusion"
    rows = load(name)
    scene(name, rows, tmp_path)
    wav = tmp_path / (name + ".wav")
    original = wav.read_bytes()
    for row in rows:
        for key in ("nearest_mm", "left_mm", "right_mm", "patch_mm", "fixed_right_mm"):
            row[key] = None
    missing = scene(name, rows, tmp_path)
    assert missing["compared"] == 0
    assert wav.read_bytes() == original
