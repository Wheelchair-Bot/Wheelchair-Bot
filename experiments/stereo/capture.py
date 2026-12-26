"""Replay real luma and timestamps through the production pair reader with a virtual clock."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from prepare import COUNT, ROUTES, check, decode, load_schema, read_log

from wheelchair.live import stereo_input
from wheelchair.live.depth import SensorError


class Capture:
    """Stand in for a VisionIPC source. Only luma is consumed by the reader."""

    def __init__(self, clock, frames, ids, records):
        self.clock = clock
        self.buffer = None
        self.frames = frames
        self.metadata = iter(zip(ids, records))

    def connect(self, blocking):
        return True

    def recv(self, timeout):
        self.frame_id, (_, start, end, _) = next(self.metadata)
        self.timestamp_sof, self.timestamp_eof = int(start), int(end)
        self.clock.now = max(self.clock.now, self.timestamp_eof)
        frame = next(self.frames)
        h, w = frame.shape
        # The production reader checks the full NV12 allocation. Leave the
        # unused chroma plane neutral and copy every original luma byte.
        if self.buffer is None:
            self.buffer = bytearray([128]) * (w * h * 3 // 2)
        memoryview(self.buffer)[: w * h] = memoryview(frame).cast("B")
        return SimpleNamespace(
            data=self.buffer,
            width=w,
            height=h,
            stride=w,
            uv_offset=w * h,
            frame_id=self.frame_id,
        )


def run(root, name, schema):
    folder = root / name
    size = ROUTES[name][2]
    _, stamps, _, _, ids, records = read_log(schema, folder, name)
    clock = SimpleNamespace(now=int(stamps[0]))
    clients = {
        stream: Capture(clock, decode(folder / filename, size), ids, records[side])
        for side, (stream, filename) in enumerate(((0, "fcamera.hevc"), (2, "ecamera.hevc")))
    }
    ipc = SimpleNamespace(VisionIpcClient=lambda service, stream, conflate: clients[stream])
    delivered, failure = 0, None
    with (
        patch.dict("sys.modules", {"msgq.visionipc": ipc}),
        patch.object(stereo_input, "boot_ns", lambda: clock.now),
    ):
        source = stereo_input.pairs()
        try:
            for i in range(COUNT):
                seq, stamp, _, _ = next(source)
                check((seq, stamp) == (ids[i], stamps[i]), "unexpected delivery order")
                delivered += 1
        except SensorError as error:
            failure = str(error)
        finally:
            source.close()
            # Finish both decodes, including the frames beyond any startup failure.
            for client in clients.values():
                for _ in client.frames:
                    pass
    result = dict(
        delivered=delivered, failure=failure, elapsed_s=round((clock.now - int(stamps[0])) / 1e9, 4)
    )
    print(name, result, flush=True)
    (folder / "capture.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root
    schema = load_schema(root)
    for name in ROUTES:
        run(root, name, schema)
