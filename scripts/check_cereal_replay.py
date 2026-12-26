"""Round-trip synthetic road camera events using a local openpilot schema."""

import bz2
import tempfile
from pathlib import Path

import zstandard as zstd
from openpilot.cereal import log

from wheelchair.comma import from_file, timeline


def check(device: str, wide: bool) -> None:
    identity = log.Event.new_message(valid=True)
    identity.init("deviceState").deviceType = device
    stream = bytearray(identity.to_bytes())
    for n in (0, 1, 2, 16):
        for channel in ("narrowRoadCameraState", "wideRoadCameraState"):
            event = log.Event.new_message(valid=True, logMonoTime=500_000_000 + 50_000_000 * n)
            event.init(channel).frameId = n
            stream.extend(event.to_bytes())

    with tempfile.TemporaryDirectory() as folder:
        for name, data in [
            ("rlog", bytes(stream)),
            ("rlog.bz2", bz2.compress(stream)),
            ("rlog.zst", zstd.ZstdCompressor().compress(stream)),
        ]:
            path = Path(folder, name)
            path.write_bytes(data)
            assert timeline(from_file(path), wide=wide) == {
                "format": "wheelchair-camera-v1",
                "device": device,
                "camera": "wide" if wide else "narrow",
                "ms": [0, 50, 100, 800],
                "skippedIds": 13,
            }
            print(f"Passed {device} {'wide' if wide else 'narrow'} {name}")


if __name__ == "__main__":
    for family in ("tizi", "mici"):
        for wide_camera in (False, True):
            check(family, wide_camera)
