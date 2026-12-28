"""Check the released downloads without requiring FFmpeg on a replay machine."""

import hashlib
import json
import shutil

from .publish import EXCERPTS, TABLES, excerpts
from .replay import RESULTS

MEDIA = RESULTS.parents[2] / "media/stereo-v7"


def test_pages_manifest_covers_all_tracks_and_downloads():
    manifest = (MEDIA / "checksums.sha256").read_text().splitlines()
    names = set()
    for line in manifest:
        digest, name = line.split("  ")
        assert hashlib.sha256((MEDIA / name).read_bytes()).hexdigest() == digest
        names.add(name)
    assert len(names) == len(manifest)
    assert len([n for n in names if n.startswith("audio/")]) == 36
    assert "index.html" in names
    assert {"preview-close.wav", "preview-middle.wav", "preview-far.wav"} <= names
    for name in TABLES:
        assert name in names
        assert (MEDIA / name).read_bytes() == (RESULTS / name).read_bytes()
    html = (MEDIA / "index.html").read_text()
    for name in ("new-warnings.wav", "warnings-preview.mp3", "warnings-preview.txt"):
        assert name in names
        assert f'href="{name}" download' in html


def test_rebuild_transcript_and_samples_from_published_recordings(tmp_path):
    html = (MEDIA / "index.html").read_text()
    data = html.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0]
    (tmp_path / "audio").mkdir()
    for scene, _, _ in EXCERPTS:
        path = f"audio/{scene}.wav"
        shutil.copyfile(MEDIA / path, tmp_path / path)
    shutil.copyfile(MEDIA / "new-warnings.wav", tmp_path / "new-warnings.wav")
    excerpts(tmp_path, json.loads(data)["preview"])
    for name in (
        "warnings-preview.txt",
        "preview-close.wav",
        "preview-middle.wav",
        "preview-far.wav",
    ):
        assert (tmp_path / name).read_bytes() == (MEDIA / name).read_bytes()
