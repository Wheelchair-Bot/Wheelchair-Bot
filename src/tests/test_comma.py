"""Tests for the receive-only camera timing adapter, with no device dependencies."""

import bz2
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from wheelchair import comma

pytestmark = pytest.mark.safety
ROOT = Path(__file__).resolve().parents[2]
ID = {"deviceState": {"deviceType": "tizi"}, "valid": True}


def frame(n, topic="narrowRoadCameraState", **extra):
    return {topic: {"frameId": n}, "valid": True, "logMonoTime": 50_000_000 * n, **extra}


@pytest.mark.parametrize("device", ["tizi", "mici"])
def test_jsonl_examples(device):
    path = ROOT / "examples" / "comma" / f"{device}.jsonl"
    replay = comma.timeline(comma.from_file(path))
    assert replay["device"] == device
    assert replay["ms"] == [t for t in range(0, 5001, 50) if not 2750 < t < 3450]
    assert replay["skippedIds"] == 13


def test_separate_wide_camera_and_strip_private_fields():
    data = [
        ID,
        frame(0),
        frame(1, "wideRoadCameraState", location="exclude"),
        frame(3),
        frame(10, "wideRoadCameraState"),
        {"gpsLocation": {"coords": []}},
    ]
    assert comma.timeline(data, wide=True) == {
        "format": "wheelchair-camera-v1",
        "camera": "wide",
        "device": "tizi",
        "ms": [0, 450],
        "skippedIds": 8,
    }
    assert comma.timeline(data)["ms"] == [0, 150]


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [frame(1), frame(2)],
        [ID],
        [ID, frame(1)],
        [ID, frame(2), frame(1)],
        [ID, frame(1), frame(1)],
        [ID, frame(1), frame(2, valid=False)],
        [ID, frame(1), frame(2, logMonoTime=50_000_000)],
        [ID, frame(1), frame(2, logMonoTime=1.1)],
        [ID, frame(1), frame(2, "roadCameraState")],
        [ID, frame(1), frame(2**32)],
        [ID, frame(1), frame(4000)],
        [ID, frame(1), frame(2), False],
        [ID, frame(1), frame(2), {"deviceState": {"deviceType": "mici"}, "valid": True}],
        [ID, frame(1), frame(2), {"deviceState": {"deviceType": []}, "valid": True}],
        [ID, frame(1), frame(2), {"initData": {"deviceType": "pc"}, "valid": True}],
    ],
)
def test_invalid_input_produces_no_replay(bad):
    with pytest.raises(ValueError):
        comma.timeline(bad)


def test_cli_errors_do_not_return_partial_output(monkeypatch, tmp_path, capsys):
    path = tmp_path / "invalid.jsonl"
    path.write_text(json.dumps(ID) + "\n{", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["wheelchair-comma", "--file", str(path)])
    assert comma.main() == 2
    assert capsys.readouterr().out == ""


def events():
    yield SimpleNamespace(
        which=lambda: "initData",
        valid=True,
        initData=SimpleNamespace(deviceType="mici", dongleId="exclude"),
    )
    yield SimpleNamespace(which=lambda: "gpsLocation")
    for n in (0, 1):
        yield SimpleNamespace(
            which=lambda: "narrowRoadCameraState",
            valid=True,
            narrowRoadCameraState=SimpleNamespace(frameId=n, image=b"exclude"),
            logMonoTime=50_000_000 * n,
        )


@pytest.mark.parametrize("payload", [b"segment", bz2.compress(b"segment")])
def test_binary_schema_contract(tmp_path, monkeypatch, payload):
    path = tmp_path / "rlog"
    path.write_bytes(payload)

    def reader(data):
        assert data == b"segment"
        return events()

    monkeypatch.setitem(sys.modules, "capnp", SimpleNamespace(KjException=RuntimeError))
    log = SimpleNamespace(Event=SimpleNamespace(read_multiple_bytes=reader))
    monkeypatch.setitem(sys.modules, "openpilot.cereal", SimpleNamespace(log=log))
    record = comma.timeline(comma.from_file(path))
    assert record["device"] == "mici"
    assert record["ms"] == [0, 50]
    assert "exclude" not in json.dumps(record)


def test_listener_subscribes_to_camera_and_identity_only(monkeypatch):
    names = []

    def subscribe(name):
        names.append(name)
        return name

    messages = SimpleNamespace(
        sub_sock=subscribe, drain_sock=lambda name: list(events()) if name == "deviceState" else []
    )
    services = [
        "deviceState",
        "narrowRoadCameraState",
        "gpsLocation",
        "can",
        "sendcan",
        "cabinCameraState",
    ]
    monkeypatch.setitem(sys.modules, "openpilot.cereal", SimpleNamespace(messaging=messages))
    monkeypatch.setitem(
        sys.modules, "openpilot.cereal.services", SimpleNamespace(SERVICE_LIST=services)
    )
    ticks = iter([0, 0.1, 1.2])
    monkeypatch.setattr(
        comma, "time", SimpleNamespace(monotonic=lambda: next(ticks), sleep=lambda _: None)
    )
    assert comma.timeline(comma.bench_events(1))["ms"] == [0, 50]
    assert names == ["deviceState", "narrowRoadCameraState"]


def test_reject_partial_or_oversized_segment(tmp_path, monkeypatch):
    path = tmp_path / "rlog.bz2"
    path.write_bytes(bz2.compress(b"segment")[:-3])
    with pytest.raises(ValueError):
        comma.segment_bytes(path)
    monkeypatch.setattr(comma, "MAX_SEGMENT_BYTES", 100)
    path.write_bytes(bz2.compress(b"abc" * 100))
    with pytest.raises(ValueError):
        comma.segment_bytes(path)
