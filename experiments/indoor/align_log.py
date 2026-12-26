"""Extract a short-window turn reference from the first three commabody logs.

Use Python 3.11 with pycapnp==2.3.0 and NumPy. Download the four .capnp files
listed below from https://raw.githubusercontent.com/commaai/cereal/b1a1afebb8533a96ff0e8efbba7c10eb47df2af0/
into SCHEMA. Copy c++.capnp from the installed capnp package to SCHEMA/include/.
Run python align_log.py DATA SCHEMA frames.csv. No vehicle connection is used.

This is a rough relative rotation reference, not position, free space or a
safe direction. The recorded robot is seen through its driver camera, facing
backward relative to the robot's wheel speed sign. Turning left in the view
makes the scene shift right. Positive raw gyro channel zero maps to a left
turn per openpilot's locationd transform and the z-down device convention.
"""

import argparse
import bz2
import csv
import hashlib
import json
from pathlib import Path

import capnp
import numpy as np

ROUTE = "0af8aa6bb58c3281|2023-09-27--19-21-44"
REVISION = "bc6c6421a99da5a5d7b5ece0da17174646b6a78d"
SCHEMA = {
    "log.capnp": "9553c2878593297827d18d5c7d9cc68501b555ca376c3189bcfbd434bdd0edf2",
    "legacy.capnp": "4ab15bad593a3433dab2d3c8f9951fa4fbadea2074ca0ebb082139ed38f25131",
    "car.capnp": "1697ed57c29e7959231ccd6713a25ca953093585423fd354e09a6f0e7aa0648a",
    "custom.capnp": "07aef2024e92fd13f2bb38c89e8b27885fedc28c8f7dd9ec7e5cbbd6f29a72d9",
}


def read_logs(data, schema):
    for name, digest in SCHEMA.items():
        if hashlib.sha256((schema / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected schema {name}")
    event = capnp.load(str(schema.resolve() / "log.capnp")).Event
    frames, gyro, wheels = [], [], []
    for segment in range(3):
        stem = data / f"{ROUTE}--{segment}"
        info = json.loads(stem.with_suffix(".info.json").read_text())
        if info["openpilot_git_commit"] != REVISION:
            raise ValueError("Unexpected recording revision")
        raw = bz2.decompress(stem.with_suffix(".rlog.bz2").read_bytes())
        for msg in event.read_multiple_bytes(raw):
            if not msg.valid:
                continue
            event_type = msg.which()
            if event_type == "driverEncodeIdx":
                idx = msg.driverEncodeIdx
                frames.append((idx.segmentNum, idx.segmentId, idx.timestampSof))
            elif event_type == "gyroscope":
                g = msg.gyroscope
                gyro.append((g.timestamp, g.gyroUncalibrated.v[0]))
            elif event_type == "carState":
                state = msg.carState
                wheels.append(
                    (msg.logMonoTime, -state.vEgoRaw, state.wheelSpeeds.fl, state.wheelSpeeds.fr)
                )
    return np.array(sorted(frames)), np.array(gyro), np.array(wheels)


def align(frames, gyro, wheels):
    if not np.array_equal(frames[:, :2], np.array(divmod(np.arange(3600), 1200)).T):
        raise ValueError("Missing or duplicate driver camera frames")
    start = frames[0, 2]
    time = (frames[:, 2] - start) / 1e9
    gt = (gyro[:, 0] - start) / 1e9
    wt = (wheels[:, 0] - start) / 1e9
    for clock, max_gap in ((time, 0.065), (gt, 0.04), (wt, 0.05)):
        if not np.all((np.diff(clock) > 0) & (np.diff(clock) < max_gap)):
            raise ValueError("Unexpected telemetry or frame timestamp gap")
    # On this recording both wheels are stationary between seconds 1.5 and 5.
    stationary = wheels[(wt >= 1.5) & (wt < 5), 2:]
    samples = gyro[(gt >= 1.5) & (gt < 5), 1]
    if len(stationary) < 300 or np.any(stationary) or len(samples) < 300 or samples.std() > 0.005:
        raise ValueError("Could not verify stationary bias window")
    bias = np.median(samples)
    print(f"Stationary gyro bias {bias:.7f} rad/s")
    rate = gyro[:, 1] - bias
    delta = (rate[1:] + rate[:-1]) * 0.5 * np.diff(gt)
    heading = np.degrees(np.r_[0.0, np.cumsum(delta)])
    valid = (time >= max(gt[0], wt[0])) & (time <= min(gt[-1], wt[-1]))
    fields = np.array(
        [
            np.interp(time, gt, rate),
            np.interp(time, gt, heading),
            np.interp(time, wt, wheels[:, 1]),
        ]
    ).T
    fields[~valid] = np.nan
    return time, fields, valid


def main():
    parser = argparse.ArgumentParser(description="Align indoor video and robot telemetry")
    parser.add_argument("data", type=Path)
    parser.add_argument("schema", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    frames, gyro, wheels = read_logs(args.data, args.schema)
    time, fields, valid = align(frames, gyro, wheels)
    with args.output.open("w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(
            [
                "segment",
                "frame",
                "time_s",
                "yaw_left_rad_s",
                "heading_left_deg",
                "forward_m_s",
                "valid",
            ]
        )
        for (seg, frame, _), stamp, row, ok in zip(frames, time, fields, valid):
            writer.writerow([seg, frame, f"{stamp:.7f}", *(f"{v:.7f}" for v in row), int(ok)])
    print(f"{valid.sum()} of {len(time)} frames have bracketing telemetry")


if __name__ == "__main__":
    main()
