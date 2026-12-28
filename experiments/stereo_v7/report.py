"""Bundle the offline v6 and v7 replays, measured distances and new warning clips."""

import argparse
import json
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from experiments.stereo_v4.report import render
from experiments.stereo_v5.replay import REASONS
from experiments.stereo_v5.report import load_study
from experiments.stereo_v6 import replay as v6

from .replay import HERE, RESULTS, ROOT


def build(root=ROOT, folder=RESULTS, *, checkout=None):
    """Build a portable ZIP or a checkout viewer sharing v6's original recordings."""
    baseline = "../stereo-v6/audio/" if checkout is not None else "baseline/"
    study, tracks = load_study(root, v6.RESULTS, folder, "v6", "v7", baseline)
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
    downloads = (
        '<a href="warnings-preview.mp3" download>Download MP3</a>'
        '<a href="warnings-preview.txt" download>Timed transcript</a>'
    )
    block = block.replace("<!--DOWNLOADS-->", downloads if checkout is not None else "")
    html = render(study, "v6", "v7", study["preview"][0]["name"], block)
    html = html.replace("<!--HOME-->", '<a href="#warnings">New warnings</a>')
    if checkout is not None:
        (checkout / "audio").mkdir(parents=True, exist_ok=True)
        for path in tracks:
            if path.parent == root / "audio":
                shutil.copyfile(path, checkout / "audio" / path.name)
            elif (
                path.read_bytes() != (checkout.parent / "stereo-v6/audio" / path.name).read_bytes()
            ):
                raise ValueError(f"Checkout baseline differs for {path.name}")
        shutil.copyfile(root / "new-warnings.wav", checkout / "new-warnings.wav")
        (checkout / "index.html").write_text(html, encoding="utf-8")
        return
    page = root / "report.html"
    page.write_text(html, encoding="utf-8")
    with ZipFile(root / "indoor-comparison.zip", "w", ZIP_DEFLATED) as bundle:
        for path in [page, root / "new-warnings.wav", timeline, *tracks]:
            bundle.write(path, path.relative_to(root))
        for path in sorted(folder.iterdir()):
            if path.suffix in {".json", ".csv"}:
                bundle.write(path, "results/" + path.name)
        bundle.write(HERE / "README.md", "README.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", action="store_true", help="Refresh media/stereo-v7")
    build(checkout=Path("media/stereo-v7") if parser.parse_args().checkout else None)
