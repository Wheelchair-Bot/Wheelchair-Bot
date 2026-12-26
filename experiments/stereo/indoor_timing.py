"""Audit the first three commabody logs for comma 3X forward camera timing.

Use Python 3.11, NumPy and pycapnp==2.3.0. Prepare DATA and SCHEMA as in
experiments/indoor/REPRODUCE.md (Recorded data and logs). From the repo root:
    PYTHONPATH=src python -m experiments.stereo.indoor_timing DATA SCHEMA

Only the .info.json and .rlog.bz2 files are needed. The indoor archive supplies
driver video only. This audit compares logged frame times, never pixel data or
metric depth. Counts after the first violation are offline diagnostics only.
"""

import argparse
import bz2
import hashlib
import json
from pathlib import Path

import capnp
import numpy as np

from experiments.indoor.align_log import REVISION, ROUTE, SCHEMA
from wheelchair.live.stereo_input import MAX_SKEW_NS

CAMERAS = ("road", "wideRoad")
SEGMENTS = 3
FRAMES = 1200


def read_logs(data, schema):
    for name, digest in SCHEMA.items():
        if hashlib.sha256((schema / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected schema {name}")
    event = capnp.load(str(schema.resolve() / "log.capnp")).Event
    streams = {c + kind: {} for c in CAMERAS for kind in ("CameraState", "EncodeIdx")}
    for segment in range(SEGMENTS):
        stem = data / f"{ROUTE}--{segment}"
        info = json.loads(stem.with_suffix(".info.json").read_text())
        if info["segment_name"] != stem.name or info["openpilot_git_commit"] != REVISION:
            raise ValueError("Unexpected indoor route or recording revision")
        raw = bz2.decompress(stem.with_suffix(".rlog.bz2").read_bytes())
        devices = []
        for msg in event.read_multiple_bytes(raw):
            key = msg.which()
            if key == "initData":
                devices.append(str(msg.initData.deviceType))
            if key not in streams:
                continue
            frame = getattr(msg, key)
            records = streams[key]
            if not msg.valid or not 0 < frame.timestampSof < frame.timestampEof:
                raise ValueError(f"Invalid {key} metadata")
            if frame.frameId in records:
                raise ValueError(f"Repeated {key} frame ID")
            if key.endswith("EncodeIdx") and (frame.segmentNum, frame.segmentId) != divmod(
                len(records), FRAMES
            ):
                raise ValueError(f"Missing or out-of-order {key} frame")
            records[frame.frameId] = frame.timestampSof, frame.timestampEof
        if devices != ["tizi"]:
            raise ValueError("Expected a comma 3X in each segment")
    return streams


def summarize(streams):
    # Camera states can occur in the preceding log segment. Join across the
    # whole window by frame ID, never by arrival order or segment offset.
    ids = list(streams["roadEncodeIdx"])
    if len(ids) != SEGMENTS * FRAMES or ids != list(streams["wideRoadEncodeIdx"]):
        raise ValueError("Incomplete or mismatched forward camera pairs")
    if any(b != a + 1 for a, b in zip(ids, ids[1:])):
        raise ValueError("Discontinuous frame IDs")
    times = []
    for camera in CAMERAS:
        states, encoded = streams[camera + "CameraState"], streams[camera + "EncodeIdx"]
        if any(states.get(i) != encoded[i] for i in ids):
            raise ValueError(f"Missing or inconsistent {camera} camera state")
        times.append(np.array([encoded[i][0] for i in ids], dtype=np.int64))
    if np.any(np.diff(times, axis=1) <= 0):
        raise ValueError("Non-monotonic frame starts")
    skew = np.abs(times[0] - times[1])
    rejected = skew > MAX_SKEW_NS
    first = None
    if rejected.any():
        i = int(np.argmax(rejected))
        first = dict(
            frame_id=ids[i], segment=i // FRAMES, segment_index=i % FRAMES, skew_ns=int(skew[i])
        )
    return {
        "device": "tizi",
        "segments": SEGMENTS,
        "encoded_pairs_verified_against_states": len(ids),
        "skew_limit_ns": MAX_SKEW_NS,
        "median_skew_ns": float(np.median(skew)),
        "p95_skew_ns": round(float(np.percentile(skew, 95)), 1),
        "max_skew_ns": int(skew.max()),
        "over_limit": int(rejected.sum()),
        "over_limit_by_segment": rejected.reshape(SEGMENTS, FRAMES).sum(axis=1).tolist(),
        "first_violation": first,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("schema", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(read_logs(args.data, args.schema)), indent=2))
