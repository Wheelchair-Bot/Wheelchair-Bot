"""Build the offline stereo comparison with both audio tracks and the silence audit."""

import csv
import json
from zipfile import ZIP_DEFLATED, ZipFile

from experiments.stereo_v4.report import render
from experiments.stereo_v5.report import load_study

from .replay import HERE, RESULTS, ROOT, v5


def build(root=ROOT, folder=RESULTS):
    summary, files = load_study(root, v5.RESULTS, folder, "v5", "v6")
    index = {s["name"]: s for s in summary["scenes"]}
    with (folder / "silence.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["version"] == "v6":
                index[row["name"]]["audit"] = row
    block = (HERE / "diagnosis.html").read_text().replace("__REASONS__", json.dumps(v5.REASONS))
    page = root / "report.html"
    page.write_text(render(summary, "v5", "v6", "scale_change", block))
    with ZipFile(root / "indoor-comparison.zip", "w", ZIP_DEFLATED) as bundle:
        for path in [page, *files]:
            bundle.write(path, path.relative_to(root))
        for path in sorted(folder.iterdir()):
            if path.suffix in {".json", ".csv"}:
                bundle.write(path, "results/" + path.name)
        bundle.write(HERE / "README.md", "README.md")


if __name__ == "__main__":
    build()
