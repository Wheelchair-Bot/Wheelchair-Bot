"""Reproduce the 36 sessions and distinguish retrospective starts from real warnings."""

import json
import shutil
from collections import Counter

import pytest

from experiments.edge_bench.replay import close
from experiments.stereo_v4 import replay as v4
from experiments.stereo_v4.preview import excerpt
from experiments.stereo_v4.report import check_audio
from experiments.stereo_v5 import replay as v5
from experiments.stereo_v5.report import preview

from .replay import ARCHIVE, RESULTS, run, windows


@pytest.fixture(scope="module")
def replayed(tmp_path_factory):
    folder = tmp_path_factory.mktemp("stereo_v6")
    for name in v5.SCENES:
        shutil.copyfile(RESULTS / f"{name}.csv", folder / f"{name}.csv")
    groups, diagnoses, silent = run(folder, folder)
    return folder, groups["all"], diagnoses, silent


def test_reproduces_every_pair_and_audio_clip(replayed):
    folder, reports, _, _ = replayed
    for name in (
        "summary.json",
        "comparison.json",
        "session.csv",
        "warnings.csv",
        "decisions.csv",
        "diagnosis.csv",
        "silence.csv",
    ):
        assert (folder / name).read_bytes() == (RESULTS / name).read_bytes()
    assert (folder / "warnings.csv").read_bytes() == (v5.RESULTS / "warnings.csv").read_bytes()
    scenes = json.loads((folder / "summary.json").read_text())["scenes"]
    assert len(scenes) == 36
    for scene in scenes:
        check_audio(folder / "audio" / (scene["name"] + ".wav"), scene)
        assert all(e["complete"] for e in scene["events"])
    speech = reports["v6"]["speech"]
    assert speech == reports["v5"]["speech"]
    assert speech["sessions"] == 19
    assert speech["starts"] == speech["finished"] == 51
    assert speech["matching_onset"] == 50 and speech["matched"] == 42


def test_published_previews_match_the_v6_replay(replayed):
    folder, _, _, _ = replayed
    published = ARCHIVE.parents[1] / "stereo-v6"
    combined = preview(folder, "warnings-preview.wav")
    assert combined.read_bytes() == (published / combined.name).read_bytes()
    for cue, start, end in (("far", 0, 5450), ("middle", 5450, 7950), ("close", 7950, 15150)):
        sample = published / f"preview-{cue}.wav"
        assert excerpt(sample, 0, end - start) == excerpt(combined, start, end)
    for name in v5.SCENES:
        wav = name + ".wav"
        assert (folder / "audio" / wav).read_bytes() == (published / "audio" / wav).read_bytes()


def test_accounts_for_the_same_17_recordings_and_overlapping_starts(replayed):
    _, _, diagnoses, silent = replayed
    before, after = ([r for r in silent if r["version"] == v] for v in ("v5", "v6"))
    assert {r["name"] for r in before} == {r["name"] for r in after}
    assert Counter(r["outcome"] for r in before) == {"dark": 3, "other_held": 11, "close_held": 3}
    for rows, inactive, correct in ((before, 828, 13), (after, 782, 24)):
        assert len(rows) == 17
        assert sum(r["measured_close"] for r in rows) == 952
        assert sum(r["inactive"] for r in rows) == inactive
        assert sum(r["correct_close"] for r in rows) == correct
        assert sum(r["full_clip_starts"] for r in rows) == 118
        assert sum(r["unoccupied"] for r in rows) == 83
        assert sum(r["matching"] for r in rows) == 53
        assert sum(bool(r["matching"]) for r in rows) == 6
        assert sum(not r["full_clip_starts"] for r in rows) == 9
        assert max(r["longest_prior_s"] or 0 for r in rows) == 0.6267
        assert {r["name"] for r in rows if r["full_clip_starts"] and not r["unoccupied"]} == {
            "cables_3",
            "plant_scene_2",
        }
        for r in rows:
            assert r["full_clip_starts"] == (
                r["during_startup"] + r["during_unavailable"] + r["unoccupied"]
            )
    changed = next(r for r in diagnoses if r["version"] == "v6" and r["name"] == "scale_change")
    assert changed["close_correct"] == 11 and not changed["warnings"]
    assert (changed["near_opening"], changed["near_tentative"], changed["near_end"]) == (2, 4, 5)


def test_dim_edge_limits_in_the_silent_subset(replayed):
    folder, _, _, silent = replayed
    subset = {r["name"] for r in silent}
    for source, hits in ((v5.RESULTS, 1), (folder, 2)):
        data = {name: v4.load(name, source) for name in v5.SCENES}
        v4.restore_sessions(data, source)
        outcomes = v5.edge_outcomes({n: data[n] for n in subset})
        assert sum(outcomes["either"].values()) == 424
        assert outcomes["either"]["blackout"] == 290
        assert outcomes["either"]["supported"] == 0
        assert outcomes["left"]["located_only"] == 0
        assert outcomes["right"]["located_only"] == hits


def test_gain_at_both_edges_preserves_correct_close_pairs(replayed):
    folder, reports, _, _ = replayed
    old, new = reports["v5"], reports["v6"]
    for side, n in (("left", 452), ("right", 492)):
        for report in (old, new):
            assert sum(report["edge_outcomes"][side].values()) == n
        for metric in ("located", "supported"):
            key = "dim_" + side
            assert new["edges"][key][metric] > old["edges"][key][metric]
    assert new["close_errors"] == {"too_far": 40, "too_close": 156}

    def correct(path):
        data = {name: v4.load(name, path) for name in v5.SCENES}
        v4.restore_sessions(data, path)
        assert sum(map(len, data.values())) == 22688
        return {
            (name, r["index"])
            for name, rows in data.items()
            for r in rows
            if close(r["stable_mm"]) and close(r["nearest_mm"])
        }

    prior, current = correct(v5.RESULTS), correct(folder)
    assert prior < current
    assert len(prior) == 2006 and len(current) == 2031


@pytest.mark.parametrize("name", ["mannequin_4", "plant_2"])
def test_reference_cannot_drive_real_or_hypothetical_starts(tmp_path, name):
    rows = v4.load(name, RESULTS)
    scene = v5.trace(name, rows, tmp_path)
    audio = tmp_path / f"{name}.wav"
    original = audio.read_bytes()
    before = list(windows(rows, scene["events"]))
    assert sum(w.pop("matched") for w in before) > 0
    masked = v4.load(name, RESULTS)
    for r in masked:
        for k in ("nearest_mm", "patch_mm", *v4.EDGE_FIELDS):
            r[k] = None
    replay = v5.trace(name, masked, tmp_path)
    assert audio.read_bytes() == original
    assert [r["decision"] for r in rows] == [r["decision"] for r in masked]
    after = list(windows(masked, replay["events"]))
    assert not any(w.pop("matched") for w in after)
    assert before == after
