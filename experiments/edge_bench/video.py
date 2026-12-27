"""Show one uncut v3 session, with both native RGB views and the real replay audio."""

from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .measure import RESULTS, ROOT, SOURCE
from .replay import AUDIO, load

NAME = "foreground_occlusion"
HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1536
PlayResY: 864
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, \
OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, \
Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Text,Lato,32,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def timestamp(t):
    # Subtitle boundaries and image changes share the same 30 Hz display tick.
    cs = round(t * 30) * 100 // 30
    return f"0:00:{cs//100:02}.{cs%100:02}"


def subtitles(path, report, scene, rows):
    lines = [HEADER]
    end = scene["seconds"]
    finish = scene["events"][-1]["stop"]

    def text(x, y, size, value, start=0, stop=finish, color="FFFFFF"):
        pos = rf"{chr(123)}\pos({x},{y})\fs{size}\c&H{color}&{chr(125)}"
        lines.append(
            f"Dialogue: 0,{timestamp(start)},{timestamp(stop)},Text,,0,0,0,,{pos}{value}\n"
        )

    accent = "97F5BB"
    muted = "D3DCCD"
    text(32, 12, 25, "WHEELCHAIR-BOT    /    STEREO V3", color=accent)
    text(30, 42, 55, "Foreground occlusion")
    text(1040, 39, 31, "Offline replay · Bench tests only", color=accent)
    text(32, 108, 27, "Camera 1", stop=end)
    text(800, 108, 27, "Camera 2", stop=end)
    text(32, 310, 66, "1 of 2 distance warnings finished", end + 0.08, finish, accent)
    text(32, 396, 39, "The second warning lasted just 37 milliseconds.", end + 0.08, finish)
    text(32, 627, 25, "NEAREST IR TILE", color=muted)
    text(411, 627, 25, "STABLE ESTIMATE", color=muted)
    text(840, 627, 25, "SPEAKER OUTPUT", color=muted)
    text(
        32,
        816,
        23,
        "Stereo footage © Thomas Schöps et al. · ETH3D · eth3d.ethz.ch/slam_datasets · "
        "CC BY-NC-SA 4.0 · Added readings and replay audio",
        color=muted,
    )
    with (RESULTS / "session.csv").open() as stream:
        stable = [r["stable_mm"] for r in csv.DictReader(stream) if r["name"] == NAME]
    assert len(stable) == len(rows)
    for i, row in enumerate(rows):
        t = row["elapsed_ns"] / 1e9
        stop = rows[i + 1]["elapsed_ns"] / 1e9 if i + 1 < len(rows) else end
        for x, v in ((32, row["nearest_mm"]), (411, stable[i])):
            text(x, 660, 44, f"{v} mm" if v else "Unavailable", t, stop)
    for x in (32, 411):
        text(x, 660, 44, "Ended", end)
    text(
        32,
        755,
        30,
        "Depth is measured from the camera. Silence never establishes clearance.",
        0,
        4.27,
    )
    text(32, 755, 30, "At 4.28 s the estimate was 407 mm. The complete word played.", 4.28, 9.0)
    text(32, 755, 30, "The next close warning begins at 14.93 s.", 9.0, 14.93)
    text(
        32,
        755,
        30,
        "At 14.97 s the raw estimate jumped to 926 mm. The nearest measured tile was 414 mm.",
        rows[406]["elapsed_ns"] / 1e9,
        finish,
        "94C5FF",
    )
    for e in scene["events"]:
        text(840, 660, 41, report["words"][e["cue"]], e["start"], e["stop"], accent)
        if not e["complete"]:
            text(840, 660, 39, "“Close” cut off after 37 ms", e["stop"], end, "94C5FF")
    path.write_text("".join(lines))


def main():
    report = json.loads((RESULTS / "summary.json").read_text())
    session = next(s for s in report["scenes"] if s["name"] == NAME)
    rows = load(NAME)
    alerts = [e for e in session["events"] if "index" in e]
    assert [(e["index"], e["complete"]) for e in alerts] == [(116, True), (405, False)]
    assert (
        alerts[1]["cut_index"] == 406
        and rows[406]["raw_mm"] == 926
        and rows[406]["nearest_mm"] == 414
    )
    output = (ROOT / "foreground-occlusion.mp4").resolve()
    with TemporaryDirectory(dir=ROOT) as tmp:
        folder = Path(tmp)
        subtitles(folder / "data.ass", report, session, rows)
        with (
            ZipFile(SOURCE / f"{NAME}_mono.zip") as left,
            ZipFile(SOURCE / f"{NAME}_stereo.zip") as right,
        ):
            paths = [
                s.split()[1]
                for s in left.read(NAME + "/rgb.txt").decode().splitlines()
                if s.strip() and not s.startswith("#")
            ]
            for k, archive in enumerate((left, right)):
                with (folder / f"{k}.txt").open("w") as f:
                    f.write("ffconcat version 1.0\n")
                    for i, src in enumerate(paths):
                        original = src if k == 0 else src.replace("rgb/", "rgb2/")
                        name = f"{k}-{i}.png"
                        (folder / name).write_bytes(archive.read(NAME + "/" + original))
                        stop = (
                            rows[i + 1]["elapsed_ns"] / 1e9
                            if i + 1 < len(rows)
                            else session["seconds"]
                        )
                        dt = (round(stop * 30) - round(rows[i]["elapsed_ns"] * 30 / 1e9)) / 30
                        assert dt > 0
                        f.write(f"file {name}\noption framerate 30\nduration {dt:.9f}\n")
                    f.write(f"file {name}\noption framerate 30\n")
        pad = "fps=30,format=rgb24,pad=768:864:(ow-iw)/2:148:0x102d2d"
        video = (
            f"[0:v]{pad}[a];[1:v]{pad}[b];"
            "[a][b]hstack=inputs=2,tpad=stop_mode=add:stop_duration=2.2:color=0x102d2d,"
            "ass=data.ass,format=yuv420p[v]"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                "0.txt",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                "1.txt",
                "-i",
                str((AUDIO / f"{NAME}.wav").resolve()),
                "-filter_complex_threads",
                "3",
                "-filter_complex",
                video,
                "-map",
                "[v]",
                "-map",
                "2:a",
                "-c:v",
                "libx264",
                "-threads",
                "6",
                "-crf",
                "17",
                "-preset",
                "veryfast",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-movflags",
                "+faststart",
                "-shortest",
                str(output),
            ],
            cwd=folder,
            check=True,
        )


if __name__ == "__main__":
    main()
