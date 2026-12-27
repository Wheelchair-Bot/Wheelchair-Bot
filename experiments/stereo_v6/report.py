"""Build the offline stereo comparison or stage the v6 comparison for Pages."""

import argparse
import csv
import json
from zipfile import ZIP_DEFLATED, ZipFile

from experiments.stereo_v4.report import render
from experiments.stereo_v5.publish import DOWNLOADS, stage
from experiments.stereo_v5.report import load_study, preview

from .replay import ARCHIVE, HERE, RESULTS, ROOT, v5


def build(root=ROOT, folder=RESULTS, *, pages=False):
    baseline = "../stereo-v5/audio/" if pages else "baseline/"
    summary, files = load_study(root, v5.RESULTS, folder, "v5", "v6", baseline)
    index = {s["name"]: s for s in summary["scenes"]}
    with (folder / "silence.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["version"] == "v6":
                index[row["name"]]["audit"] = row
    block = (HERE / "diagnosis.html").read_text().replace("__REASONS__", json.dumps(v5.REASONS))
    html = render(summary, "v5", "v6", "scale_change", block)
    if pages:
        player = (HERE / "warnings.html").read_text().replace("<!--DOWNLOADS-->", DOWNLOADS)
        return stage(
            root,
            html.replace("<!--PREVIEW-->", player),
            preview(root, "warnings-preview.wav"),
            archive=ARCHIVE,
            results=folder,
            transcript=HERE / "warnings-preview.txt",
            extra_tables=("silence.csv",),
        )
    page = root / "report.html"
    page.write_text(html)
    with ZipFile(root / "indoor-comparison.zip", "w", ZIP_DEFLATED) as bundle:
        for path in [page, *files]:
            bundle.write(path, path.relative_to(root))
        for path in sorted(folder.iterdir()):
            if path.suffix in {".json", ".csv"}:
                bundle.write(path, "results/" + path.name)
        bundle.write(HERE / "README.md", "README.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true", help="Stage the Pages report and previews")
    build(pages=parser.parse_args().pages)
