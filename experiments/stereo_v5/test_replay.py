"""End-to-end replay checks using the saved observations and real speech samples."""

import csv
import json
import shutil
import wave
from collections import Counter, defaultdict

import pytest

from experiments.stereo_v4 import replay as v4
from experiments.stereo_v4.report import check_audio
from wheelchair.live.speech import RATE, load_clip

from .replay import REASONS, RESULTS, SCENES, compare, run, trace
from .report import preview


@pytest.fixture(scope="module")
def replayed(tmp_path_factory):
    folder = tmp_path_factory.mktemp("study")
    for name in SCENES:
        shutil.copyfile(RESULTS / f"{name}.csv", folder / f"{name}.csv")
    groups, diagnoses = run(folder, folder)
    return folder, groups["all"], diagnoses


def test_all_decisions_and_audio_reproduced(replayed):
    folder, reports, diagnoses = replayed
    for name in (
        "summary.json",
        "comparison.json",
        "session.csv",
        "warnings.csv",
        "decisions.csv",
        "diagnosis.csv",
    ):
        assert (folder / name).read_bytes() == (RESULTS / name).read_bytes()
    current = json.loads((folder / "summary.json").read_text())
    assert len(current["scenes"]) == 36
    for result in current["scenes"]:
        check_audio(folder / "audio" / (result["name"] + ".wav"), result)
        assert all(e["complete"] for e in result["events"])
    for row in diagnoses:
        assert sum(row[k] for k in REASONS if k != "spoken") + row["warnings"] == row["pairs"]
        assert row["close"] + row["middle"] + row["far"] == row["stable"]
        assert (
            row["close_inactive"]
            + row["close_no_match"]
            + row["close_unstable"]
            + (row["close_farther"] + row["close_correct"])
            == row["measured_close"]
        )
    with (folder / "decisions.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 22688
    for version, report in reports.items():
        assert report["all"]["pairs"] == len(rows)
        assert sum(r[version] == "spoken" for r in rows) == report["speech"]["starts"]


def test_preview_contains_the_five_new_warnings_intact(replayed):
    path = preview(replayed[0])
    with wave.open(str(path)) as clip:
        assert clip.getnframes() == RATE * 15150 // 1000
        samples = clip.readframes(clip.getnframes())
    for name in ("stereoTest", "stereoFar", "stereoMid"):
        assert samples.count(load_clip(name)) == 1
    assert samples.count(load_clip("stereoClose")) == 3


def test_explains_the_21_recordings(replayed):
    _, _, results = replayed
    silent = {d["name"]: d for d in results if d["version"] == "v4" and not d["warnings"]}
    assert Counter(d["outcome"] for d in silent.values()) == {
        "other_held": 15,
        "dark": 3,
        "close_held": 3,
    }
    assert sum(d["measured_close"] for d in silent.values()) == 1288
    assert sum(d["close_inactive"] for d in silent.values()) == 1167
    assert sum(d["close_correct"] for d in silent.values()) == 18
    assert silent["cables_3"]["near_opening"] == 8
    assert silent["cables_3"]["near_tentative"] == 1
    assert silent["plant_1"]["near_tentative"] == 2
    assert silent["mannequin_head"]["near_tentative"] == 8
    assert {n for n, r in silent.items() if not r["exposed"]} == {
        "sofa_dark_2",
        "boxes_dark",
        "plant_dark",
    }
    gained = {
        r["name"] for r in results if r["version"] == "v5" and r["warnings"] and r["name"] in silent
    }
    assert gained == {"desk_2", "mannequin_head", "plant_scene_1", "terrains_67"}


def test_losses_and_gains_on_unchanged_denominators(replayed):
    folder, reports, _ = replayed
    for version, report in reports.items():
        for k, n in (("left", 452), ("right", 492), ("either", 790)):
            assert sum(report["edge_outcomes"][k].values()) == n
        assert report["dim_both"]["pairs"] == 154
        assert report["all"]["by_band"]["stereoNear"]["measured"] == 4320
    before, after = reports["v4"], reports["v5"]
    for side in ("dim_left", "dim_right"):
        for check in ("located", "supported"):
            assert after["edges"][side][check] > before["edges"][side][check]
    assert after["edge_outcomes"]["either"]["blackout"] == 290
    assert after["close_errors"] == {"too_far": 45, "too_close": 156}
    assert after["speech"]["sessions"] == 19
    assert after["speech"]["finished"] == after["speech"]["starts"] == 51
    assert after["speech"]["matching_onset"] == 50
    assert after["speech"]["matched"] == 42

    def events(folder):
        grouped = defaultdict(list)
        with (folder / "warnings.csv").open() as stream:
            for row in csv.DictReader(stream):
                grouped[row["name"]].append(row)
        return grouped

    previous, current = events(v4.RESULTS), events(folder)
    assert previous.keys() <= current.keys()
    # The additional matches can shift the onset of an existing warning.
    shifted = 0
    for name, original in previous.items():
        for a, b in zip(original, current[name], strict=True):
            assert all(a[k] == b[k] for k in ("cue", "samples", "same_band_throughout"))
            assert abs(int(a["index"]) - int(b["index"])) <= 3
            shifted += a["index"] != b["index"]
    assert shifted == 5
    added = [r for name in current.keys() - previous.keys() for r in current[name]]
    assert len(added) == 5
    assert all(r["same_band_throughout"] == "True" for r in added)


def test_reference_change_detected_but_cannot_drive_speech(tmp_path):
    name = "mannequin_head"
    rows = v4.load(name, RESULTS)
    trace(name, rows, tmp_path)
    wav = tmp_path / f"{name}.wav"
    audio = wav.read_bytes()
    decisions = [r["decision"] for r in rows]
    for r in rows:
        r.pop("decision")
        for k in ("nearest_mm", "patch_mm", "left_mm", "right_mm", "fixed_right_mm"):
            r[k] = None
    with pytest.raises(ValueError, match="Inputs or references"):
        compare({name: v4.load(name)}, {name: rows})
    trace(name, rows, tmp_path)
    assert [r["decision"] for r in rows] == decisions
    assert wav.read_bytes() == audio
