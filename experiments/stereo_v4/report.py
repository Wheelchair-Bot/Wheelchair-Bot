"""Local A/B listening comparison. All playable audio is unedited replay PCM."""

from __future__ import annotations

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
            clip = load_clip(event["cue"])
            n = event["samples"]
            chunk = wav.readframes(n + 6)
            if (2 * n == len(clip)) != event["complete"] or not any(
                chunk[i : i + 2 * n] == clip[: 2 * n] for i in range(0, 13, 2)
            ):
                raise ValueError(f"Unexpected audio in {path} at {start}")


def main():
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
        shutil.copyfile(Path("media") / original / filename, baseline / filename)
        summary["scenes"].append(
            dict(
                name=name,
                title=s["title"],
                group="first14" if name in FIRST else "additional22",
                seconds=s["seconds"],
                reference=s["reference"],
                before=earlier[name],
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
                    for previous, row in zip(old[name], data[name])
                ],
            )
        )
    html = (HERE / "template.html").read_text()
    payload = json.dumps(summary, separators=(",", ":"), allow_nan=False)
    page = ROOT / "report.html"
    page.write_text(html.replace("__DATA__", payload.replace("</", "<\\/")))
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
