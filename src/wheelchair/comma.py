"""Export camera timing for a simulation. No images, location or actuator I/O.

In an openpilot environment, read a local segment or briefly subscribe
to existing local publishers on a standalone bench. JSONL event exports
use only the standard library.
"""

from __future__ import annotations

import argparse
import bz2
import json
import sys
import time
from collections.abc import Iterable, Iterator
from pathlib import Path

DEVICES = {"tizi": "comma 3X", "mici": "comma four"}
CAMERAS = ("narrowRoadCameraState", "roadCameraState", "wideRoadCameraState")
IDENTITY = ("deviceState", "initData")
MAX_FRAMES = 5000
MAX_SEGMENT_BYTES = 256 * 1024**2


def project(event) -> dict:
    """Whitelist only the necessary cereal fields, even on a complex Event."""
    name = event.which()
    if name in IDENTITY:
        return {name: {"deviceType": str(getattr(event, name).deviceType)}, "valid": event.valid}
    if name in CAMERAS:
        return {
            name: {"frameId": getattr(event, name).frameId},
            "logMonoTime": event.logMonoTime,
            "valid": event.valid,
        }
    return {}


def bench_events(seconds: int) -> Iterator[dict]:
    """Listen only to the existing local device and road camera streams."""
    from openpilot.cereal import messaging
    from openpilot.cereal.services import SERVICE_LIST

    names = [name for name in ("deviceState", *CAMERAS) if name in SERVICE_LIST]
    sockets = [messaging.sub_sock(name) for name in names]
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        for socket in sockets:
            for event in messaging.drain_sock(socket):
                yield project(event)
        time.sleep(0.01)


def segment_bytes(path: Path) -> bytes:
    """Read one bounded, local Cap'n Proto stream, optionally compressed."""
    with path.open("rb") as source:
        data = source.read(MAX_SEGMENT_BYTES + 1)
    if not data or len(data) > MAX_SEGMENT_BYTES:
        raise ValueError("Expected a short, nonempty log segment")
    if data.startswith(b"BZh"):
        reader = bz2.BZ2Decompressor()
        data = reader.decompress(data, max_length=MAX_SEGMENT_BYTES + 1)
        if not reader.eof or reader.unused_data:
            raise ValueError("Expected one complete bzip2 segment")
    elif data.startswith(bytes.fromhex("28b52ffd")):
        import zstandard as zstd

        try:
            if zstd.frame_content_size(data) > MAX_SEGMENT_BYTES:
                raise ValueError("Segment too large")
            data = zstd.ZstdDecompressor().decompress(
                data, max_output_size=MAX_SEGMENT_BYTES, allow_extra_data=False
            )
        except zstd.ZstdError as error:
            raise ValueError("Invalid zstd segment") from error
    if len(data) > MAX_SEGMENT_BYTES:
        raise ValueError("Segment too large")
    return data


def from_file(path: Path) -> Iterator[dict]:
    """Read one trusted local segment, never a route ID or a remote URL."""
    if not path.is_file():
        raise ValueError("Choose an existing local file")
    if path.suffix == ".jsonl":
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                yield json.loads(line)
    else:
        import capnp
        from openpilot.cereal import log

        try:
            for event in log.Event.read_multiple_bytes(segment_bytes(path)):
                yield project(event)
        except capnp.KjException as error:
            raise ValueError("Invalid log or mismatched cereal schema") from error


def timeline(events: Iterable[dict], wide: bool = False) -> dict:
    """Keep one camera clock. Refuse to smooth over bad input or missing data."""
    device = None
    stream = None
    frames: list[tuple[int, int]] = []
    channels = CAMERAS[2:] if wide else CAMERAS[:2]
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Expected an event object")
        keys = event.keys() & (*IDENTITY, *channels)
        if not keys:
            continue
        if len(keys) != 1 or event.get("valid") is not True:
            raise ValueError("Invalid or ambiguous event")
        name = keys.pop()
        payload = event[name]
        if not isinstance(payload, dict):
            raise ValueError("Invalid payload")
        if name in IDENTITY:
            value = payload.get("deviceType")
            if not isinstance(value, str) or value not in DEVICES or (device and value != device):
                raise ValueError("Unknown or mixed device type")
            device = value
            continue
        if stream is not None and stream != name:
            raise ValueError("Mixed camera streams")
        stream = name
        stamp, number = event.get("logMonoTime"), payload.get("frameId")
        if not (type(stamp) is int and 0 <= stamp < 2**64):
            raise ValueError("Expected monotonic nanoseconds")
        if not (type(number) is int and 0 <= number < 2**32):
            raise ValueError("Expected unsigned frame ID")
        if len(frames) >= MAX_FRAMES:
            raise ValueError("Use a single short segment")
        if frames and (stamp <= frames[-1][0] or number <= frames[-1][1]):
            raise ValueError("Duplicate or out-of-order camera data")
        frames.append((stamp, number))
    if not device or len(frames) < 2:
        raise ValueError("Need device identity and two or more selected camera frames")
    times = [(stamp - frames[0][0]) / 1_000_000 for stamp, _ in frames]
    if times[-1] > 180_000:
        raise ValueError("Use a segment under three minutes")
    return {
        "format": "wheelchair-camera-v1",
        "device": device,
        "camera": "wide" if wide else "narrow",
        "ms": times,
        "skippedIds": frames[-1][1] - frames[0][1] + 1 - len(frames),
    }


def main() -> int:
    """Write a timing-only JSON replay to stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--file", type=Path, help="Local cereal JSONL or openpilot rlog")
    inputs.add_argument("--bench-seconds", type=int, choices=range(1, 61), metavar="1..60")
    parser.add_argument("--wide", action="store_true", help="Use the wide road camera")
    args = parser.parse_args()
    try:
        events = from_file(args.file) if args.file else bench_events(args.bench_seconds)
        print(json.dumps(timeline(events, args.wide), allow_nan=False))
    except ImportError as error:
        print(f"Use an openpilot environment for bench or binary input ({error})", file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError) as error:
        print(f"Cannot build a camera replay. {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
