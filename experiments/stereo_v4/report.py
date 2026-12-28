"""Build an offline comparison or a Pages report with the complete replay WAVs."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import wave
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from wheelchair.live.speech import RATE, load_clip

from .measure import FIRST, HERE, RESULTS, ROOT
from .replay import AUDIO, archive, load, restore_sessions


def check_audio(path, result):
    with wave.open(str(path)) as wav:
        if wav.getparams()[:3] != (1, 2, RATE):
            raise ValueError(f"Unexpected audio format for {path}")
        if wav.getnframes() / RATE + 0.001 < result["events"][-1]["stop"]:
            raise ValueError(f"Audio ends early for {path}")
        for event in result["events"]:
            # Event times in the summary round to 100 microseconds. Check
            # the original samples within that rounding interval.
            start = round(event["start"] * RATE)
            first = max(0, start - 3)
            wav.setpos(first)
            cue = event["cue"]
            clip = load_clip(result.get("clip_names", {}).get(cue, cue))
            n = event["samples"]
            chunk = wav.readframes(n + 6)
            if (2 * n == len(clip)) != event["complete"] or not any(
                chunk[i : i + 2 * n] == clip[: 2 * n] for i in range(0, 13, 2)
            ):
                raise ValueError(f"Unexpected audio in {path} at {start}")


def web_report(html, scenes):
    """Reuse published v3 tracks. Stage only the reviewed v4 files."""
    folder = ROOT / "pages"
    (folder / "audio").mkdir(exist_ok=True, parents=True)
    files = {}
    for item in scenes:
        name = item["name"] + ".wav"
        files["audio/" + name] = AUDIO / name
    for name in ("before", "after", "ranges"):
        path = ROOT / "preview" / f"preview-{name}.wav"
        files[path.name] = path
    for ext in ("mp3", "wav", "txt"):
        path = ROOT / "preview" / f"warnings-preview.{ext}"
        files[path.name] = path
    for name in ("comparison.json", "warnings.csv"):
        files[name] = RESULTS / name
    for name, source in files.items():
        shutil.copyfile(source, folder / name)
    (folder / "index.html").write_text(html)
    with (folder / "checksums.sha256").open("w") as stream:
        for name in sorted([*files, "index.html"]):
            digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
            stream.write(f"{digest}  {name}\n")


def recording(s, earlier, old, data, baseline="baseline/"):
    """Join two scored sessions by original camera index for the audio slider."""
    name = s["name"]
    return dict(
        name=name,
        title=s["title"],
        group="first14" if name in FIRST else "additional22",
        baseline=baseline,
        seconds=s["seconds"],
        reference=s["reference"],
        before=earlier,
        after=s,
        track=[
            [
                round(row["elapsed_ns"] / 1e9, 6),
                row["nearest_mm"],
                previous["stable_mm"],
                row["stable_mm"],
                row["gate"],
                row["support"],
                row["dim"],
                row["left_mm"],
                row["right_mm"],
                row["patch_mm"],
                row["x"],
                row["match_x2"],
            ]
            for previous, row in zip(old, data, strict=True)
        ],
    )


def render(summary, prior, current, initial, diagnostics=""):
    html = (HERE / "template.html").read_text()
    groups = summary["groups"]["all"]
    html = html.replace("__OLD__", prior).replace("__NEW__", current)
    old, new = (groups[k]["close_errors"]["too_close"] for k in (prior, current))
    change = f"stayed at {new}"
    if old != new:
        verb = "rose" if new > old else "fell"
        change = f"{verb} from {old} to {new}"
    html = html.replace("__CLOSE_CHANGE__", change)
    html = html.replace("__INITIAL__", initial).replace("<!--DIAGNOSIS-->", diagnostics)
    html = html.replace("/*INSPECT*/", "explainFrame(i);" if diagnostics else "")
    payload = json.dumps(summary, separators=(",", ":"), allow_nan=False)
    return html.replace("__DATA__", payload.replace("</", "<\\/"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", action="store_true", help="Stage Pages after building previews")
    args = parser.parse_args()
    current = json.loads((RESULTS / "summary.json").read_text())
    data = {s["name"]: load(s["name"]) for s in current["scenes"]}
    restore_sessions(data, RESULTS)
    before, old = archive(data)
    earlier = {s["name"]: s for s in before}
    baseline = ROOT / "baseline"
    baseline.mkdir(exist_ok=True, parents=True)
    summary = {
        "groups": json.loads((RESULTS / "comparison.json").read_text()),
        "words": current["words"],
        "scenes": [],
    }
    for s in current["scenes"]:
        name = s["name"]
        filename = name + ".wav"
        original = "indoor-stereo" if name in FIRST else "edge-bench"
        check_audio(AUDIO / filename, s)
        check_audio(Path("media") / original / filename, earlier[name])
        if not args.pages:
            shutil.copyfile(Path("media") / original / filename, baseline / filename)
        source = f"../{original}/" if args.pages else "baseline/"
        summary["scenes"].append(recording(s, earlier[name], old[name], data[name], source))
    html = render(summary, "v3", "v4", "plant_2")
    if args.pages:
        preview = (HERE / "warnings.html").read_text()
        html = html.replace("<!--SITE-->", '<link rel="stylesheet" href="../assets/type.css">')
        html = html.replace("<!--HOME-->", '<a href="../">Home</a><a href="#warnings">Preview</a>')
        return web_report(html.replace("<!--PREVIEW-->", preview), summary["scenes"])
    page = ROOT / "report.html"
    page.write_text(html)
    with ZipFile(ROOT / "indoor-comparison.zip", "w", ZIP_DEFLATED) as bundle:
        bundle.write(page, page.name)
        for item in summary["scenes"]:
            for folder in (baseline, AUDIO):
                path = folder / (item["name"] + ".wav")
                bundle.write(path, path.relative_to(ROOT))
        for filename in ("summary.json", "comparison.json", "session.csv", "warnings.csv"):
            bundle.write(RESULTS / filename, "results/" + filename)
        bundle.write(HERE / "README.md", "README.md")


if __name__ == "__main__":
    main()
