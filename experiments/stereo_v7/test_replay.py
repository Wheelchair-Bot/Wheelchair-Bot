"""Reproduce each v7 decision, complete phrase and reference comparison."""

import csv
import json
import shutil
import wave
from collections import Counter

import pytest

from experiments.stereo_v4 import replay as v4
from experiments.stereo_v4.report import check_audio
from experiments.stereo_v5 import replay as v5
from experiments.stereo_v6 import replay as v6
from wheelchair.live import stereo
from wheelchair.live.speech import RATE, load_clip

from .replay import RESULTS, run, warnings
from .report import build
from .stress import recording, simulate


@pytest.fixture(scope="module")
def replayed(tmp_path_factory):
    folder = tmp_path_factory.mktemp("study")
    for name in v5.SCENES:
        shutil.copyfile(RESULTS / f"{name}.csv", folder / f"{name}.csv")
    groups, diagnoses, preview = run(folder, folder)
    return folder, groups["all"], diagnoses, preview


def test_preserves_prior_warnings_and_gains_four_complete_phrases(replayed):
    folder, reports, diagnoses, preview = replayed
    for name in (
        "summary.json",
        "comparison.json",
        "diagnosis.csv",
        "session.csv",
        "warnings.csv",
        "decisions.csv",
    ):
        assert (folder / name).read_bytes() == (RESULTS / name).read_bytes()
    before = json.loads((v6.RESULTS / "summary.json").read_text())
    after = json.loads((folder / "summary.json").read_text())
    assert reports["v7"]["all"]["pairs"] == 22688
    assert len(after["scenes"]) == 36
    assert Counter(d["outcome"] for d in diagnoses if d["version"] == "v7") == {
        "warned": 23,
        "other_held": 8,
        "close_held": 2,
        "dark": 3,
    }
    speech = reports["v7"]["speech"]
    assert speech["starts"] == speech["finished"] == speech["matching_onset"] == 55
    assert speech["matched"] == 51
    gains = set()
    for prev, current in zip(before["scenes"], after["scenes"], strict=True):
        name = current["name"]
        assert prev["name"] == name
        check_audio(folder / "audio" / f"{name}.wav", current)
        assert all(e["complete"] for e in current["events"])
        if warnings(prev):
            assert [e["cue"] for e in warnings(prev)] == [e["cue"] for e in warnings(current)]
        elif warnings(current):
            assert len(warnings(current)) == 1
            assert warnings(current)[0]["same_band_throughout"]
            gains.add(name)
    assert (
        gains
        == {p["name"] for p in preview}
        == {
            "cables_3",
            "mannequin_4",
            "mannequin_5",
            "table_local_light_changes",
        }
    )


def test_checkout_viewer_matches_rebuilt_audio(replayed, tmp_path):
    folder, _, _, _ = replayed
    media = RESULTS.parents[2] / "media"
    # The checkout shares the original 36 tracks with the v6 viewer.
    shutil.copytree(media / "stereo-v6/audio", tmp_path / "stereo-v6/audio")
    target = tmp_path / "stereo-v7"
    build(folder, folder, checkout=target)
    paths = [p.relative_to(target) for p in target.rglob("*") if p.is_file()]
    assert len(paths) == 38
    for path in paths:
        assert (target / path).read_bytes() == (media / "stereo-v7" / path).read_bytes()


def test_preview_pcm_is_the_original_sequence_of_new_warnings(replayed):
    folder, _, _, clips = replayed
    with wave.open(str(folder / "new-warnings.wav")) as wav:
        pcm = wav.readframes(wav.getnframes())
    parts = []
    for i, entry in enumerate(clips):
        assert abs(RATE * entry["start"] - (len(b"".join(parts)) + i * RATE) / 2) < 3
        with wave.open(str(folder / "audio" / (entry["name"] + ".wav"))) as wav:
            audio = wav.readframes(wav.getnframes())
        source = next(key for key, words in stereo.WORDS.items() if entry["words"].endswith(words))
        prompt = load_clip(stereo.StereoAlerts.CLIP_NAMES[source])
        pos = audio.index(prompt)
        assert abs(pos / 2 - RATE * entry["source_s"]) < 3
        parts.append(prompt if i else audio[: pos + len(prompt)])
    assert pcm == bytes(RATE).join(parts)
    assert pcm.startswith(load_clip(stereo.OPENING))


def test_same_frames_improve_both_edges_without_losing_correct_bands(replayed):
    folder, reports, _, _ = replayed
    correct = []
    for version, source in (("v6", v6.RESULTS), ("v7", folder)):
        data = {n: v4.load(n, source) for n in v5.SCENES}
        v4.restore_sessions(data, source)
        correct.append(
            {
                (name, r["index"])
                for name, rows in data.items()
                for r in rows
                if r["stable_mm"] and v5.band(r["stable_mm"]) == v5.band(r["nearest_mm"])
            }
        )
        for side, count in (("left", 452), ("right", 492), ("either", 790)):
            assert sum(reports[version]["edge_outcomes"][side].values()) == count
    assert correct[0] < correct[1] and len(correct[1] - correct[0]) == 17
    for side in ("dim_left", "dim_right"):
        for metric in ("located", "supported"):
            assert reports["v7"]["edges"][side][metric] > reports["v6"]["edges"][side][metric]
    assert reports["v7"]["close_errors"] == {"too_far": 38, "too_close": 156}


@pytest.mark.parametrize(
    "observations,scheduler,expected,matched",
    [
        (v6.RESULTS, stereo.StereoAlerts, RESULTS, 50),
        (RESULTS, v4.V6Alerts, v6.RESULTS, 43),
    ],
)
def test_swap_detector_and_speech_to_identify_source_of_gains(
    tmp_path, observations, scheduler, expected, matched
):
    scenes = json.loads((expected / "summary.json").read_text())["scenes"]
    agreements = 0
    for scene in scenes:
        name = scene["name"]
        result = v5.trace(name, v4.load(name, observations), tmp_path, scheduler=scheduler)
        events = warnings(result)
        assert [e["cue"] for e in events] == [e["cue"] for e in warnings(scene)]
        assert all(e["complete"] for e in events)
        agreements += sum(e["same_band_throughout"] for e in events)
    assert agreements == matched


def test_reference_measurements_do_not_control_timing(tmp_path):
    name = "table_local_light_changes"
    rows = v4.load(name, RESULTS)
    for r in rows:
        for key in ("nearest_mm", "patch_mm", *v4.EDGE_FIELDS):
            r[key] = None
    after = v5.trace(name, rows, tmp_path, scheduler=stereo.StereoAlerts)
    assert [e["index"] for e in warnings(after)] == [307]
    assert not warnings(after)[0]["same_band_throughout"]


def test_age_and_output_delay_are_checked_on_the_real_clock(replayed):
    folder, _, _, preview = replayed
    data = {n: v4.load(n, folder) for n in v5.SCENES}
    v4.restore_sessions(data, folder)
    scheduler = stereo.StereoAlerts
    clips = {k: load_clip(scheduler.CLIP_NAMES.get(k, k)) for k in stereo.WORDS}
    for entry in preview:
        row = recording(data[entry["name"]])
        for age, delay in [(0, 0), (20, 20), (30, 40), (50, 50)]:
            result = simulate(row, scheduler, clips, age, delay, 0, 0)
            assert result["starts"] == result["throughout"] == 1
            assert result["cuts"] == 0
        assert simulate(row, scheduler, clips, 100, 100, 0, 0)["silent"]
    with (RESULTS / "stress.csv").open() as stream:
        trials = list(csv.DictReader(stream))
    assert len(trials) == 34
    for trial in trials:
        assert int(trial["runs"]) == 36 * int(trial["phases"])
