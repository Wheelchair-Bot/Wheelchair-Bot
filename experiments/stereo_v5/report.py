"""Build the offline two-version audio player with frame-by-frame decisions."""

import csv
import json
import wave
from collections import defaultdict
from zipfile import ZIP_DEFLATED, ZipFile

from experiments.stereo_v4 import replay as v4
from experiments.stereo_v4.report import check_audio, recording, render
from wheelchair.live.speech import RATE

from .replay import HERE, REASONS, RESULTS, ROOT, SCENES, compare


def preview(root):
    """Join unaltered replay excerpts, including the pause between Desk 2 warnings."""
    clips = (
        ("terrains_67", 0, 5450),
        ("plant_scene_1", 8250, 10750),
        ("mannequin_head", 12550, 13650),
        ("desk_2", 15050, 21150),
    )
    path = root / "new-warnings.wav"
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for name, start, end in clips:
            with wave.open(str(root / "audio" / f"{name}.wav")) as source:
                source.setpos(start * RATE // 1000)
                count = (end - start) * RATE // 1000
                samples = source.readframes(count)
                if len(samples) != 2 * count:
                    raise ValueError(f"Incomplete excerpt from {name}")
                out.writeframes(samples)
    return path


def main():
    current = json.loads((RESULTS / "summary.json").read_text())
    old = json.loads((v4.RESULTS / "summary.json").read_text())
    before = {s["name"]: s for s in old["scenes"]}
    previous = {name: v4.load(name) for name in SCENES}
    latest = {name: v4.load(name, RESULTS) for name in SCENES}
    v4.restore_sessions(previous, v4.RESULTS)
    v4.restore_sessions(latest, RESULTS)
    compare(previous, latest)

    diagnoses = defaultdict(dict)
    with (RESULTS / "diagnosis.csv").open() as stream:
        for row in csv.DictReader(stream):
            diagnoses[row["name"]][row["version"]] = row
    decisions = defaultdict(list)
    with (RESULTS / "decisions.csv").open() as stream:
        for row in csv.DictReader(stream):
            pairs = decisions[row["name"]]
            if int(row["index"]) != len(pairs):
                raise ValueError("Misaligned decision trace")
            pairs.append([row["v4"], row["v5"]])

    summary = {
        "groups": json.loads((RESULTS / "comparison.json").read_text()),
        "words": current["words"],
        "scenes": [],
    }
    files = []
    for s in current["scenes"]:
        name = s["name"]
        for folder, result in (("baseline", before[name]), ("audio", s)):
            path = ROOT / folder / f"{name}.wav"
            check_audio(path, result)
            files.append(path)
        entry = recording(s, before[name], previous[name], latest[name])
        if len(decisions[name]) != len(entry["track"]):
            raise ValueError(f"Missing decisions for {name}")
        entry.update(diagnosis=diagnoses[name], decisions=decisions[name])
        summary["scenes"].append(entry)

    block = (HERE / "diagnosis.html").read_text().replace("__REASONS__", json.dumps(REASONS))
    html = render(summary, "v4", "v5", "mannequin_head", block)
    page = ROOT / "report.html"
    page.write_text(html)
    with ZipFile(ROOT / "indoor-comparison.zip", "w", ZIP_DEFLATED) as bundle:
        for path in [page, preview(ROOT), *files]:
            bundle.write(path, path.relative_to(ROOT))
        for path in sorted(RESULTS.glob("*")):
            if path.suffix in {".json", ".csv"}:
                bundle.write(path, "results/" + path.name)
        bundle.write(HERE / "README.md", "README.md")


if __name__ == "__main__":
    main()
