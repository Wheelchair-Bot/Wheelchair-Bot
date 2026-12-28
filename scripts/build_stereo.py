"""Build the offline ARM64 stereo bench. Only --download allows network access."""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
import wave
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

from build_live import OUTPUT, ROOT, build

sys.path.insert(0, str(ROOT / "src"))
from wheelchair.live.speech import RATE, load_clip  # noqa: E402

PREFIX = "Wheelchair-Bot-stereo/"
CUES = (
    "stereoBrief",
    "stereoNear",
    "stereoCloseQuick",
    "stereoMidQuick",
    "stereoFarQuick",
    "noDepth",
    "stereoEnd",
)
# PyPI file paths and published SHA-256 digests. The abi3 OpenCV build is shared.
WHEELS = {
    "shared": (
        "8f/b4/b7bcbf7c874665825a8c8e1097e93ea25d1f1d210a3e20d4451d01da30aa/"
        "opencv_python_headless-4.13.0.92-cp37-abi3-manylinux_2_28_aarch64.whl",
        "eb60e36b237b1ebd40a912da5384b348df8ed534f6f644d8e0b4f103e272ba7d",
    ),
    "cp311": (
        "52/b8/7f0554d49b565d0171eab6e99001846882000883998e7b7d9f0d98b1f934/"
        "numpy-2.2.6-cp311-cp311-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
        "b64d8d4d17135e00c8e346e0a738deb17e754230d7e0810ac5012750bbd85a5a",
    ),
    "cp312": (
        "f8/35/8c80729f1ff76b3921d5c9487c7ac3de9b2a103b1cd05e905b3090513510/"
        "numpy-2.2.6-cp312-cp312-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
        "f2618db89be1b4e05f7a1a847a9c1c0abd63e63a1607d892dd54668dd92faf87",
    ),
}


def verified_wheel(directory: Path, source: str, digest: str, download: bool) -> bytes:
    path = directory / Path(source).name
    fetch = not path.exists()
    if fetch:
        if not download:
            raise FileNotFoundError(f"Missing {path}. Use --download to fetch pinned wheels.")
        with urlopen("https://files.pythonhosted.org/packages/" + source, timeout=60) as response:
            data = response.read(40_000_000)
    else:
        data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    if fetch:
        directory.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return data


def preview(path: Path):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for cue in CUES:
            wav.writeframes(load_clip(cue))
            wav.writeframes(bytes(2 * RATE * 3 // 10))


def bundle(dependencies: Path, download: bool = False):
    build(OUTPUT)
    out = OUTPUT.with_name("Wheelchair-Bot-stereo.zip")
    sample = out.with_name("Stereo-voice.wav")
    preview(sample)
    with ZipFile(out.with_suffix(".tmp"), "w", ZIP_DEFLATED) as archive:
        archive.write(OUTPUT, PREFIX + OUTPUT.name)
        archive.write(sample, PREFIX + sample.name)
        archive.write(ROOT / "scripts/launch_stereo.sh", PREFIX + "run.sh")
        archive.write(ROOT / "docs/stereo.md", PREFIX + "README.md")
        archive.write(ROOT / "examples/stereo/board.svg", PREFIX + "examples/stereo/board.svg")
        archive.write(ROOT / "LICENSE", PREFIX + "LICENSE")
        archive.writestr(
            PREFIX + "NOTICE.txt",
            "Unmodified Linux ARM64 wheel contents from PyPI. See each runtime's "
            "dist-info directory for licenses and third-party notices.\n"
            "OpenCV https://pypi.org/project/opencv-python-headless/4.13.0.92/\n"
            "NumPy https://pypi.org/project/numpy/2.2.6/\n"
            + "".join(f"{digest}  {Path(source).name}\n" for source, digest in WHEELS.values()),
        )
        for target, (source, digest) in WHEELS.items():
            data = verified_wheel(dependencies, source, digest, download)
            with ZipFile(io.BytesIO(data)) as wheel:
                for name in wheel.namelist():
                    archive.writestr(PREFIX + f"runtime/{target}/" + name, wheel.read(name))
    out.with_suffix(".tmp").replace(out)
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dependencies", nargs="?", type=Path, default=ROOT / "dist/stereo-deps")
    parser.add_argument("--download", action="store_true", help="Fetch missing wheels from PyPI")
    args = parser.parse_args()
    bundle(args.dependencies, args.download)
