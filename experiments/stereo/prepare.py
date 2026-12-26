"""Read only forward video and the metadata needed for the offline stereo test."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import capnp
import cv2
import numpy as np
import opendbc
import zstandard

from wheelchair.live.stereo_cal import FOCALS, OUTPUT
from wheelchair.live.stereo_input import MAX_SKEW_NS, _exposed

ROUTES = {
    "threex": ("tizi", "ox03c10", (1928, 1208), "8494c69d3c710e81/000001d4--2648a9a404/4"),
    "four": ("mici", "os04c10", (1344, 760), "98395b7c5b27882e/0000002b--2686b5a2d0/1"),
    "stop": ("mici", "os04c10", (1344, 760), "aebd8f1d4ea16066/000002d8--5850d3ea5c/2"),
}
SCHEMA = "8acf04083f23506c550aec6d19a8725c7c90a737"
COUNT = 1200


def check(value, reason):
    if not value:
        raise ValueError(reason)


def verify(directory):
    for line in Path(__file__).with_name("inputs.sha256").read_text().splitlines():
        sha, filename = line.split()
        check(hashlib.sha256((directory / filename).read_bytes()).hexdigest() == sha, filename)


def read_log(schema, folder, route):
    device, sensor, _, source = ROUTES[route]
    encoded, states, car = [{}, {}], [{}, {}], []
    version = None
    with (folder / "rlog.zst").open("rb") as source_log:
        with zstandard.ZstdDecompressor().stream_reader(source_log) as stream:
            events = stream.read()
    for event in schema.Event.read_multiple_bytes(events):
        topic = event.which()
        if topic == "initData":
            check(str(event.initData.deviceType) == device, "unexpected hardware")
            version = event.initData.version
        elif topic == "carState" and event.valid:
            car.append((event.logMonoTime, event.carState.standstill))
        elif topic in ("narrowRoadCameraState", "wideRoadCameraState"):
            item = getattr(event, topic)
            check(event.valid and str(item.sensor) == sensor, "invalid camera state")
            states[int(topic.startswith("wide"))][item.frameId] = item.timestampSof
        elif topic in ("narrowRoadEncodeIdx", "wideRoadEncodeIdx"):
            item = getattr(event, topic)
            frames = encoded[int(topic.startswith("wide"))]
            check(event.valid and str(item.type) == "fullHEVC", "invalid encode index")
            check(item.segmentNum == int(source.split("/")[-1]), "unexpected segment")
            check(item.frameId not in frames, "repeated ID")
            frames[item.frameId] = (item.segmentId, item.timestampSof, item.timestampEof, item.len)
    check(version and car, "missing device or motion data")
    check(encoded[0].keys() == encoded[1].keys() and len(encoded[0]) == COUNT, "unpaired IDs")
    ids = sorted(encoded[0])
    records = np.array([[side[i] for i in ids] for side in encoded], dtype=np.int64)
    check(np.all(records[:, :, 0] == np.arange(COUNT)), "unexpected presentation order")
    check((np.diff(records[:, :, 1]) > 0).all(), "nonmonotonic timestamp")
    check((records[:, :, 2] > records[:, :, 1]).all(), "invalid end time")
    for i, name in enumerate(("fcamera", "ecamera")):
        # Each fixed HEVC input includes one header outside the encoded frame lengths.
        header = (folder / (name + ".hevc")).stat().st_size - records[i, :, 3].sum()
        check(header in (88, 90), "log and encoded file disagree")
        check(set(ids) & states[i].keys() == set(ids[1:]), "unexpected segment boundary")
        check(all(states[i][k] == encoded[i][k][1] for k in ids[1:]), "SOF mismatch")
    skew = np.abs(records[0, :, 1] - records[1, :, 1])
    check(np.all(skew <= MAX_SKEW_NS), "synchronization check failed")
    stamps = records[:, :, 1].min(axis=0)
    times, stopped = np.array(car).T
    nearest = np.array([np.abs(times - t).argmin() for t in stamps])
    still = stopped[nearest].astype(bool) & (np.abs(times[nearest] - stamps) <= 50_000_000)
    info = dict(
        device=device,
        sensor=sensor,
        version=version,
        paired=len(ids),
        first=ids[0],
        last=ids[-1],
        duration_s=round((stamps[-1] - stamps[0]) / 1e9, 3),
        state_confirmed=len(ids) - 1,
        median_skew_us=float(np.median(skew) / 1000),
        max_skew_us=float(skew.max() / 1000),
        standstill=int(still.sum()),
    )
    return info, stamps, still, skew, ids, records


def decode(path, size):
    # Extract native luma directly. RGB conversion changes the exposure thresholds.
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "4",
        "-i",
        str(path),
        "-vf",
        "extractplanes=y",
        "-vsync",
        "0",
        "-pix_fmt",
        "gray",
        "-f",
        "rawvideo",
        "-",
    ]
    length = size[0] * size[1]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as process:
        for _ in range(COUNT):
            block = process.stdout.read(length)
            check(len(block) == length, "short decode")
            yield np.frombuffer(block, np.uint8).reshape(size[::-1])
        check(not process.stdout.read(1) and process.wait() == 0, "extra frames or decode failure")


def normalize(size):
    # Approximate common image grid for offline pixel correspondence only.
    # Narrow pinhole and equidistant wide with nominal center, no assumed baseline.
    w, h = size
    fx, fw = FOCALS[size]
    y, x = np.indices(OUTPUT[::-1], dtype=np.float32)
    sx = (x + 0.5 - OUTPUT[0] / 2) * w / OUTPUT[0] / fx
    sy = (y + 0.5 - OUTPUT[1] / 2) * h / OUTPUT[1] / fx
    r = np.hypot(sx, sy)
    ratio = fw * np.arctan(r) / r
    return sx * ratio + w / 2 - 0.5, sy * ratio + h / 2 - 0.5


def prepare(root, name, schema):
    folder = root / name
    size = ROUTES[name][2]
    info, stamps, still, skew, _, _ = read_log(schema, folder, name)
    maps = normalize(size)
    images = np.lib.format.open_memmap(
        folder / "views.npy", mode="w+", dtype=np.uint8, shape=(2, COUNT, *OUTPUT[::-1])
    )
    exposed = np.zeros((2, COUNT), bool)
    for side, filename in enumerate(("fcamera.hevc", "ecamera.hevc")):
        previous = None
        for i, img in enumerate(decode(folder / filename, size)):
            check(not np.array_equal(previous, img), "repeated frame")
            previous = img
            exposed[side, i] = _exposed(img, 4 if side else 10)
            if side:
                images[side, i] = cv2.remap(img, *maps, cv2.INTER_LINEAR)
            else:
                images[side, i] = cv2.resize(img, OUTPUT, interpolation=cv2.INTER_AREA)
    images.flush()
    valid = exposed.all(axis=0)
    info.update(
        narrow_exposed=int(exposed[0].sum()),
        wide_exposed=int(exposed[1].sum()),
        both_exposed=int(valid.sum()),
        still_exposed=int((valid & still).sum()),
    )
    np.savez(folder / "timing.npz", stamps=stamps, still=still, skew=skew, exposed=valid)
    (folder / "summary.json").write_text(json.dumps(info, indent=2) + "\n")
    print(name, info, flush=True)


def load_schema(root):
    verify(root)
    return capnp.load(
        str(root / "schema/log.capnp"), imports=[str(Path(opendbc.__file__).parent / "car")]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    log = load_schema(args.root)
    for route in ROUTES:
        prepare(args.root, route, log)
