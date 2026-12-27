"""Build the offline kit with tiny stand-in wheels. No hardware or downloads."""

import hashlib
import io
import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest

pytest.importorskip("numpy", reason="Install the stereo extra")
pytestmark = pytest.mark.safety


@pytest.fixture
def kit(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import build_stereo

    return build_stereo


def test_kit_verifies_cached_and_fetched_bytes_before_use(kit, tmp_path, monkeypatch):
    digest = hashlib.sha256(b"verified").hexdigest()
    args = tmp_path, "source/fixture.whl", digest
    with pytest.raises(FileNotFoundError):
        kit.verified_wheel(*args, False)
    monkeypatch.setattr(kit, "urlopen", lambda *a, **k: io.BytesIO(b"modified"))
    with pytest.raises(ValueError, match="SHA-256"):
        kit.verified_wheel(*args, True)
    assert not list(tmp_path.iterdir())
    monkeypatch.setattr(kit, "urlopen", lambda *a, **k: io.BytesIO(b"verified"))
    assert kit.verified_wheel(*args, True) == kit.verified_wheel(*args, False) == b"verified"
    (tmp_path / "fixture.whl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="SHA-256"):
        kit.verified_wheel(*args, False)


def test_kit_contains_both_runtimes_guide_board_and_voice(kit, tmp_path, monkeypatch):
    wheel = tmp_path / "fixture.whl"
    with ZipFile(wheel, "w") as archive:
        archive.writestr("dist-info/LICENSE.txt", b"test")
    item = wheel.name, hashlib.sha256(wheel.read_bytes()).hexdigest()
    monkeypatch.setattr(kit, "WHEELS", dict.fromkeys(kit.WHEELS, item))
    monkeypatch.setattr(kit, "OUTPUT", tmp_path / "wheelchair-live.pyz")
    kit.bundle(tmp_path)
    with ZipFile(tmp_path / "Wheelchair-Bot-stereo.zip") as archive:
        for abi in ("shared", "cp311", "cp312"):
            assert archive.read(kit.PREFIX + f"runtime/{abi}/dist-info/LICENSE.txt") == b"test"
        for name in ("README.md", "examples/stereo/board.svg", "Stereo-voice.wav"):
            assert archive.read(kit.PREFIX + name)
        launcher = archive.read(kit.PREFIX + "run.sh")
        subprocess.run(["sh", "-n"], input=launcher, check=True)
        assert b'wheelchair-live.pyz stereo "$@"' in launcher
        with ZipFile(io.BytesIO(archive.read(kit.PREFIX + kit.OUTPUT.name))) as app:
            assert "wheelchair/live/stereo_input.py" in app.namelist()
            assert "wheelchair/live/stereo_track.py" in app.namelist()
            assert "wheelchair/live/stereo_peripheral.py" in app.namelist()
            for cue in kit.CUES:
                assert app.read(f"wheelchair/live/audio/{cue}.wav").startswith(b"RIFF")
