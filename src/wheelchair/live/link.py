"""One in-flight, fixed-size depth frame over local pipes or SSH stdio.

The consumer owns the deadline. It never subtracts a laptop clock reading
from a comma clock reading. Only depth samples and calibration cross the link.
"""

from __future__ import annotations

import math
import os
import select
import struct
import sys
import time

import numpy as np

from .depth import HEIGHT, LIMIT_S, WIDTH, Detector, Frame, Mount, SensorError
from .speech import Speaker

HELLO = b"WCB1"
HEADER = struct.Struct("!Qdd4d")
PACKET_BYTES = HEADER.size + HEIGHT * WIDTH * 2


def packet(frame: Frame, age: float) -> bytes:
    header = HEADER.pack(frame.sequence, frame.timestamp, age, *frame.intrinsics)
    return header + frame.depth.astype("<u2", copy=False).tobytes()


def unpack(data: bytes, elapsed: float) -> tuple[Frame, float]:
    if len(data) != PACKET_BYTES:
        raise SensorError("Incomplete depth packet")
    seq, stamp, age, fx, fy, cx, cy = HEADER.unpack_from(data)
    # Source age plus the entire round trip is a conservative upper bound.
    if not math.isfinite(age) or age < 0 or age + elapsed > LIMIT_S:
        raise SensorError("Depth data too old or clock invalid")
    depth = np.frombuffer(data, "<u2", offset=HEADER.size).reshape(HEIGHT, WIDTH)
    return Frame(seq, stamp, (fx, fy, cx, cy), depth), age


def read_exact(fd: int, size: int, deadline: float) -> bytes:
    buf = bytearray()
    while len(buf) < size:
        left = deadline - time.monotonic()
        if left <= 0 or not select.select([fd], [], [], left)[0]:
            raise SensorError("Camera or link timed out")
        part = os.read(fd, size - len(buf))
        if not part:
            raise SensorError("Camera or link disconnected")
        buf.extend(part)
    return bytes(buf)


def send(frames, reader, writer, demo: bool):
    """Laptop side. Wait for the receiver to open its speaker before capture."""
    if reader.read(len(HELLO)) != HELLO:
        raise SensorError("Receiver did not start. Check audio and device setup")
    # Discard the warm-up frame. Hardware initialization has a separate deadline.
    next(frames)
    writer.write(HELLO)
    writer.flush()
    while reader.read(1) == b"?":
        try:
            frame, age = next(frames)
        except StopIteration:
            if demo:
                writer.write(b"E")
                writer.flush()
                return
            break
        writer.write(b"F" + packet(frame, age))
        writer.flush()
    raise SensorError("Depth receiver stopped")


def receive(mount: Mount, speaker: Speaker, fd: int, requests, demo: bool):
    """Runs where warnings are heard, independent of the camera driver."""
    detector = Detector(mount)
    last_report = 0.0
    try:
        requests.write(HELLO)
        requests.flush()
        if read_exact(fd, len(HELLO), time.monotonic() + 30) != HELLO:
            raise SensorError("Incompatible camera sender")
        while True:
            start = time.monotonic()
            deadline = start + LIMIT_S
            requests.write(b"?")
            requests.flush()
            kind = read_exact(fd, 1, deadline)
            if kind == b"E" and demo:
                speaker.finish()
                return
            if kind != b"F":
                raise SensorError("Unexpected depth message")
            data = read_exact(fd, PACKET_BYTES, deadline)
            frame, age = unpack(data, time.monotonic() - start)
            obstacle = detector.detect(frame)
            now = time.monotonic()
            latency = now - start + age
            if latency > LIMIT_S:
                raise SensorError("Processing missed its deadline")
            speaker.update(obstacle, now)
            if now - last_report >= 0.5:
                detail = (
                    "no detection"
                    if obstacle is None
                    else (f"{obstacle.side}, {obstacle.clearance_mm} mm from front")
                )
                print(
                    f"Bench sample {frame.sequence} · {detail} · age bound {latency * 1000:.0f} ms",
                    file=sys.stderr,
                    flush=True,
                )
                last_report = now
    except (SensorError, OSError) as error:
        print(f"Warnings unavailable · {error}", file=sys.stderr, flush=True)
        speaker.say("lost", time.monotonic())
        speaker.finish()
        raise
