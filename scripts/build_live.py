"""Build the Python app shared by the depth receiver and standalone camera bench."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "wheelchair"
OUTPUT = ROOT / "dist" / "wheelchair-live.pyz"


def build(output: Path = OUTPUT):
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr(
            "__main__.py", "from wheelchair.live.cli import main\nraise SystemExit(main())\n"
        )
        # Leave out the legacy controller models imported by wheelchairs.__init__.
        archive.writestr("wheelchair/wheelchairs/__init__.py", "")
        for pattern in (
            "__init__.py",
            "comma.py",
            "wheelchairs/profiles.py",
            "wheelchairs/profiles.json",
            "live/*.py",
            "live/audio/__init__.py",
            "live/audio/*.wav",
        ):
            for source in sorted(PACKAGE.glob(pattern)):
                archive.write(source, source.relative_to(ROOT / "src"))


if __name__ == "__main__":
    build()
    print(OUTPUT)
