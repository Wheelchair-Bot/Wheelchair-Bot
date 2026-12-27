"""Synthetic VisionIPC streams for the isolated stereo worker."""

import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytest.importorskip("numpy", reason="Install the stereo extra")
import numpy as np

from wheelchair.live import native, stereo_input
from wheelchair.live.depth import SensorError

pytestmark = pytest.mark.safety
NS = 1_000_000_000


def frame(seq, shift=0, level=60):
    # 32 bytes of row padding, 8 extra Y rows before the UV plane.
    raw = np.zeros(672 * (328 + 160), np.uint8)
    image = raw[: 672 * 320].reshape(320, 672)
    image[:, :320], image[:, 320:640] = level, level + 90
    return SimpleNamespace(
        data=raw,
        width=640,
        height=320,
        stride=672,
        uv_offset=672 * 328,
        frame_id=seq,
        stamp=NS + seq * 50_000_000 + shift,
    )


class Client:
    def __init__(self, frames):
        self.frames = iter(frames)

    def connect(self, blocking):
        return not blocking

    def recv(self, timeout):
        assert 0 < timeout <= 200
        buf = next(self.frames)
        self.frame_id = buf.frame_id
        self.timestamp_sof = buf.stamp
        self.timestamp_eof = buf.stamp + 20_000_000
        return buf


@pytest.fixture
def visionipc(monkeypatch):
    monkeypatch.setattr(stereo_input, "boot_ns", lambda: NS + 500_000_000)
    factory = Mock()
    module = SimpleNamespace(VisionIpcClient=factory)
    monkeypatch.setitem(sys.modules, "msgq.visionipc", module)
    return factory


def test_stereo_launch_and_attach(visionipc, monkeypatch):
    for key in ("DISABLE_WIDE_ROAD", "DISABLE_ROAD", "LOG_RAW_FRAMES", "DEBUG_FRAMES"):
        monkeypatch.setenv(key, "1")
    params, launch = Mock(), Mock()
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    visionipc.available_streams.return_value = set()
    with native.camera_session(params, "stereo", True):
        env = launch.call_args.kwargs["env"]
        assert env["DISABLE_DRIVER"] == "1"
        assert (
            not {"DISABLE_WIDE_ROAD", "DISABLE_ROAD", "LOG_RAW_FRAMES", "DEBUG_FRAMES"} & env.keys()
        )
    for available in ({0, 1}, {1, 2}, {1}):
        visionipc.available_streams.return_value = available
        with pytest.raises(SensorError, match="offline"):
            with native.camera_session(params, "stereo", False):
                pytest.fail("Incomplete forward pair")
    visionipc.available_streams.return_value = {0, 1, 2}
    with native.camera_session(params, "stereo", False):
        pass
    launch.assert_called_once()


def test_matching_skips_drops_and_keeps_owned_luma(visionipc):
    n, w = frame(5, stereo_input.MAX_SKEW_NS), frame(5, level=80)
    visionipc.side_effect = [Client([frame(2), n]), Client([frame(3), w])]
    seq, stamp, narrow, wide = next(stereo_input.pairs())
    assert [call.args for call in visionipc.call_args_list] == [
        ("camerad", 0, True),
        ("camerad", 2, True),
    ]
    assert seq == 5 and stamp == w.stamp
    n.data.fill(0)
    w.data.fill(0)
    for image, start in [(narrow, 60), (wide, 80)]:
        assert image.shape == (320, 640) and image.dtype == np.uint8
        assert np.all(image[:, :320] == start)
        assert np.all(image[:, 320:] == start + 90)


@pytest.mark.parametrize(
    "bad, reason",
    [
        (frame(2, stereo_input.MAX_SKEW_NS + 1), "sync"),
        (frame(2, -NS), "timestamp"),
        (frame(2, NS), "timestamp"),
        (frame(2, 400_000_000), "end timestamp"),
        (frame(1), "order"),
    ],
)
def test_invalid_or_repeated_frames(visionipc, bad, reason):
    visionipc.side_effect = [
        Client([frame(1), frame(2, level=70)]),
        Client([frame(1, level=80), bad]),
    ]
    pairs = stereo_input.pairs()
    next(pairs)
    with pytest.raises(SensorError, match=reason):
        next(pairs)


def test_frozen_camera(visionipc):
    visionipc.side_effect = [Client([frame(1), frame(2)]), Client([frame(1, level=80)])]
    pairs = stereo_input.pairs()
    next(pairs)
    with pytest.raises(SensorError, match="Frozen"):
        next(pairs)


def test_reject_aliased_streams(visionipc):
    visionipc.side_effect = [Client([frame(1)]), Client([frame(1)])]
    with pytest.raises(SensorError, match="Identical"):
        next(stereo_input.pairs())


def test_wait_for_estimated_eof(visionipc, monkeypatch):
    # A small amount of sensor readout jitter can put the estimated end of
    # frame just beyond the instant VisionIPC first makes the image readable.
    now = NS + 65_000_000

    def sleep(delay):
        nonlocal now
        now += int(delay * NS)

    monkeypatch.setattr(stereo_input, "boot_ns", lambda: now)
    monkeypatch.setattr(stereo_input.time, "sleep", sleep)
    visionipc.side_effect = [Client([frame(1)]), Client([frame(1, level=80)])]
    assert next(stereo_input.pairs())[0] == 1
    assert now == NS + 70_000_000


def test_exposure_warmup_then_fail_on_dark_frame(visionipc):
    first, last = frame(1), frame(3)
    first.data.fill(15)
    last.data.fill(15)
    visionipc.side_effect = [
        Client([first, frame(2), last]),
        Client([frame(i, level=80 + i) for i in range(1, 4)]),
    ]
    pairs = stereo_input.pairs()
    assert next(pairs)[0] == 2
    with pytest.raises(SensorError, match="dark"):
        next(pairs)


@pytest.mark.parametrize("field, value", [("stride", 630), ("uv_offset", 48), ("frame_id", 7)])
def test_reject_bad_buffers(field, value):
    buf = frame(2)
    setattr(buf, field, value)
    with pytest.raises(SensorError):
        stereo_input._copy_luma(buf, 2)


def test_silent_publisher_timeout(visionipc, monkeypatch):
    tick = iter(range(0, 12 * NS, NS))
    monkeypatch.setattr(stereo_input, "boot_ns", lambda: next(tick))
    client = visionipc.return_value
    client.recv.return_value = None
    with pytest.raises(SensorError, match="Timed out"):
        next(stereo_input.pairs())


def test_calibration_identifier_is_per_device_and_fail_closed(monkeypatch):
    serial = b"androidboot.serialno=1234abcd"
    cmd = Mock(return_value=serial)
    monkeypatch.setattr(stereo_input.Path, "read_bytes", cmd)
    first = stereo_input.unit_id()
    assert len(first) == 64 and "1234abcd" not in first
    cmd.return_value = b"foo=bar " + serial
    assert stereo_input.unit_id() == first
    cmd.return_value = b"androidboot.serialno=5555abcd"
    assert stereo_input.unit_id() != first
    for bad in (
        b"",
        b"androidboot.serialno=0000",
        b"androidboot.serialno=unknown",
        serial + b" " + serial,
    ):
        cmd.return_value = bad
        with pytest.raises(SensorError, match="identifier"):
            stereo_input.unit_id()


def test_monitor_reports_missing_then_recovers_using_fresh_images(visionipc):
    dark = frame(2)
    dark.data.fill(12)
    visionipc.side_effect = [
        Client([frame(1), dark, frame(3, level=79)]),
        Client([frame(i, level=80 + i) for i in range(1, 4)]),
    ]
    pairs = stereo_input.pairs(monitor=True)
    assert next(pairs)[0] == 1
    assert next(pairs) == (2, dark.stamp, None, None)
    seq, _, first, second = next(pairs)
    assert seq == 3 and first[0, 0] == 79 and second[0, 0] == 83


def test_exposure_recovery_expires_on_camera_time():
    gate = stereo_input.ExposureWindow(monitor=True)
    assert not gate.accept(False, NS)
    assert gate.accept(True, 2 * NS)
    assert not gate.accept(False, 2 * NS + native.FRAME_LIMIT_NS - 1)
    with pytest.raises(SensorError, match="dark"):
        gate.accept(False, 2 * NS + native.FRAME_LIMIT_NS)


def test_darkness_cannot_hide_a_frozen_stream(visionipc):
    dark1, dark2 = frame(2), frame(3)
    for buf in (dark1, dark2):
        buf.data.fill(15)
    visionipc.side_effect = [
        Client([frame(1), dark1, dark2]),
        Client([frame(i, level=80 + i) for i in range(1, 4)]),
    ]
    pairs = stereo_input.pairs(monitor=True)
    next(pairs)
    assert next(pairs)[2] is None
    with pytest.raises(SensorError, match="Frozen"):
        next(pairs)
