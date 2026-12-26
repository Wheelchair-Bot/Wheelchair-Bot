"""Assemble a local comma bench distribution from verified offline inputs."""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
import wave
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from build_live import OUTPUT, ROOT, build

sys.path.insert(0, str(ROOT / "src"))
from wheelchair.live.speech import RATE, load_clip  # noqa: E402
from wheelchair.live.vision import CAMERA_WORDS, MODEL, MODEL_URL, verified_model  # noqa: E402

WHEELS = {
    "311": "bbfd2fca76c855317568c1b36a885ddea2272c13cb0e395002c402f2360429a6",
    "312": "76ff670550dc23e58ea9bc53b5149b99a44e63b34b524f7b8547469aaa0dcb8c",
}
LICENSE_SHA = "577c03d505ec80f667ebf96ebd0cc4f6825c817ca1088ee348c48aaabd51bd92"
PREFIX = "Wheelchair-Bot-comma/"


def checked(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected contents of {path.name}")
    return data


def preview(path: Path):
    """Keep the independent listening sample in sync with the on-device clips."""
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for cue in CAMERA_WORDS:
            wav.writeframes(load_clip(cue))
            wav.writeframes(bytes(2 * RATE * 3 // 10))


def bundle(dependencies: Path):
    model = verified_model(dependencies / MODEL)
    license_text = checked(dependencies / "LICENSE-YOLOX", LICENSE_SHA)
    runtimes = {}
    for abi, digest in WHEELS.items():
        (wheel,) = dependencies.glob(f"onnxruntime-1.23.2-cp{abi}-cp{abi}-*aarch64.whl")
        runtimes[abi] = checked(wheel, digest)

    build()
    out = ROOT / "dist/Wheelchair-Bot-comma.zip"
    sample = out.with_name("Comma-camera-prompts.wav")
    preview(sample)
    with ZipFile(out.with_suffix(".tmp"), "w", ZIP_DEFLATED) as archive:
        archive.write(OUTPUT, PREFIX + OUTPUT.name)
        archive.write(sample, PREFIX + sample.name)
        archive.write(ROOT / "scripts/launch_native.sh", PREFIX + "run.sh")
        archive.write(ROOT / "docs/standalone.md", PREFIX + "README.md")
        archive.write(ROOT / "docs/navigation-models.md", PREFIX + "navigation-models.md")
        archive.write(ROOT / "LICENSE", PREFIX + "LICENSE")
        archive.writestr(PREFIX + MODEL, model)
        archive.writestr(PREFIX + "LICENSE-YOLOX", license_text)
        archive.writestr(
            PREFIX + "NOTICE.txt",
            f"YOLOX-Nano by Megvii, unmodified ONNX weights from {MODEL_URL}\n"
            "See LICENSE-YOLOX. ONNX Runtime 1.23.2 by Microsoft, unmodified Linux ARM64 "
            "wheel contents from https://pypi.org/project/onnxruntime/1.23.2/\n"
            "Each runtime includes its license and ThirdPartyNotices.txt.\n",
        )
        for abi, data in runtimes.items():
            with ZipFile(io.BytesIO(data)) as wheel:
                for name in wheel.namelist():
                    archive.writestr(PREFIX + f"runtime/cp{abi}/" + name, wheel.read(name))
    out.with_suffix(".tmp").replace(out)
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dependencies", type=Path)
    bundle(parser.parse_args().dependencies)
