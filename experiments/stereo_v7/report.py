"""Bundle the offline v6 and v7 replays, measured distances and new warning clips."""

import json
from zipfile import ZIP_DEFLATED, ZipFile

from experiments.stereo_v4.report import render
from experiments.stereo_v5.replay import REASONS
from experiments.stereo_v5.report import load_study
from experiments.stereo_v6 import replay as v6

from .replay import HERE, RESULTS, ROOT


def build(root=ROOT, folder=RESULTS):
    study, tracks = load_study(root, v6.RESULTS, folder, "v6", "v7")
    scenes = {s["name"]: s for s in study["scenes"]}
    timeline = root / "preview.json"
    study["preview"] = json.loads(timeline.read_text())
    # Resolve links by recording and camera time. Preview times belong to
    # the separate, much shorter montage and cannot be used to seek a replay.
    for clip in study["preview"]:
        scene = scenes[clip["name"]]
        starts = [
            e["index"]
            for e in scene["after"]["events"]
            if "index" in e and e["complete"] and abs(e["start"] - clip["source_s"]) < 0.001
        ]
        if len(starts) != 1 or int(scene["diagnosis"]["v6"]["warnings"]):
            raise ValueError(f"Unmatched new warning in {clip['name']}")
        clip["index"] = starts[0]

    block = (HERE / "diagnosis.html").read_text().replace("__REASONS__", json.dumps(REASONS))
    page = root / "report.html"
    html = render(study, "v6", "v7", study["preview"][0]["name"], block)
    page.write_text(html.replace("<!--HOME-->", '<a href="#warnings">New warnings</a>'))
    with ZipFile(root / "indoor-comparison.zip", "w", ZIP_DEFLATED) as bundle:
        for path in [page, root / "new-warnings.wav", timeline, *tracks]:
            bundle.write(path, path.relative_to(root))
        for path in sorted(folder.iterdir()):
            if path.suffix in {".json", ".csv"}:
                bundle.write(path, "results/" + path.name)
        bundle.write(HERE / "README.md", "README.md")


if __name__ == "__main__":
    build()
