"""Stage the reviewed v5 comparison for Pages without copying raw camera files."""

import hashlib
import shutil
import subprocess
import wave

from experiments.stereo_v4.preview import excerpt
from wheelchair.live.speech import RATE

from .replay import ARCHIVE, HERE, RESULTS, SCENES

# The original uncompressed 15.15-second sequence reviewed with the transcript.
PREVIEW_SHA256 = "97ba9c72273301a6fb64ff69463f3b9ad7515000d05465de473bdca1fe4a8f9d"
DOWNLOADS = """<div class="links">
  <a href="warnings-preview.mp3" download>Download MP3</a>
  <a href="warnings-preview.wav" download>Download WAV</a>
  <a href="warnings-preview.txt">Timed transcript</a>
  <a href="../#warnings">Play individual samples</a>
</div>"""
KIT = (
    "https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/download/"
    "stereo-bench-v5/Wheelchair-Bot-stereo.zip"
)
RESOURCES = f"""<nav class="links" aria-label="Study resources">
  <a href="{KIT}">Download v5 bench kit · 67 MB</a>
  <a href="#changes">Compare results</a>
  <a href="#recordings">All recordings</a>
  <a href="diagnosis.csv" download>Recording diagnoses</a>
  <a href="warnings.csv" download>Warning log</a>
  <a href="comparison.json" download>Data</a>
  <a href="https://github.com/Wheelchair-Bot/Wheelchair-Bot/tree/main/experiments/stereo_v5">Methods</a>
</nav>"""


def player(pages):
    sources = (
        '<source src="warnings-preview.mp3" type="audio/mpeg">'
        '<source src="warnings-preview.wav" type="audio/wav">'
        if pages
        else '<source src="new-warnings.wav" type="audio/wav">'
    )
    html = (HERE / "warnings.html").read_text()
    html = html.replace("<!--SOURCES-->", sources)
    html = html.replace("<!--DOWNLOADS-->", DOWNLOADS if pages else "")
    return html.replace("<!--RESOURCES-->", RESOURCES if pages else "")


def stage(
    root,
    html,
    preview,
    *,
    archive=ARCHIVE,
    results=RESULTS,
    transcript=HERE / "warnings-preview.txt",
    extra_tables=(),
):
    """Package a comparison with the reviewed excerpts and an archived baseline."""
    folder = root / "pages"
    (folder / "audio").mkdir(parents=True, exist_ok=True)
    files = {}
    for name in SCENES:
        wav = name + ".wav"
        if (root / "baseline" / wav).read_bytes() != (archive / wav).read_bytes():
            raise ValueError(f"Baseline differs from archived audio for {name}")
        files["audio/" + wav] = root / "audio" / wav
    for name in ("comparison.json", "diagnosis.csv", "warnings.csv", *extra_tables):
        files[name] = results / name
    files["warnings-preview.wav"] = preview
    files["warnings-preview.txt"] = transcript
    if hashlib.sha256(excerpt(preview, 0, 15150)).hexdigest() != PREVIEW_SHA256:
        raise ValueError("Speech changed. Check excerpts and transcript before publishing.")
    # Keep the pause between the two Desk warnings in the last sample.
    for cue, start, end in (("far", 0, 5450), ("middle", 5450, 7950), ("close", 7950, 15150)):
        name = f"preview-{cue}.wav"
        with wave.open(str(folder / name), "wb") as dest:
            dest.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            dest.writeframes(excerpt(preview, start, end))
    for name, src in files.items():
        shutil.copyfile(src, folder / name)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(preview),
            "-map_metadata",
            "-1",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(folder / "warnings-preview.mp3"),
        ],
        check=True,
    )
    html = html.replace("<!--SITE-->", '<link rel="stylesheet" href="../assets/type.css">')
    html = html.replace("<!--HOME-->", '<a href="../">Home</a><a href="#warnings">Preview</a>')
    (folder / "index.html").write_text(html)
    names = set(files) | {
        "index.html",
        "warnings-preview.mp3",
        "preview-far.wav",
        "preview-middle.wav",
        "preview-close.wav",
    }
    with (folder / "checksums.sha256").open("w") as stream:
        for name in sorted(names):
            digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
            stream.write(f"{digest}  {name}\n")
