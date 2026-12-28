"""Metric matching, ambiguity rejection and time-limited speech on synthetic pairs."""

import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytest.importorskip("cv2", reason="Install the stereo extra")
import numpy as np

from wheelchair.live import cli, stereo
from wheelchair.live.depth import SensorError
from wheelchair.live.speech import Speaker
from wheelchair.live.stereo_depth import StereoDepth, Surface

pytestmark = pytest.mark.safety
NS = stereo.NS


@pytest.fixture
def camera():
    return StereoDepth(stereo._SyntheticRig())


@pytest.fixture
def texture():
    return np.random.default_rng(123).integers(30, 220, (240, 560), np.uint8)


@pytest.mark.parametrize(
    "shift,mm,cue",
    [
        (40, 300, "stereoNear"),
        (24, 500, "stereoMid"),
        (16, 750, "stereoMid"),
        (12, 1000, "stereoFar"),
        (8, 1500, "stereoFar"),
    ],
)
def test_metric_bands(camera, texture, shift, mm, cue):
    result = camera.observe(texture[:, :400], texture[:, shift : shift + 400])
    assert (result.depth_mm, result.cue) == (mm, cue)


def test_no_depth_for_ambiguous_or_unsupported_pairs(camera, texture):
    a = texture[:, :400]
    for shift in (0, 4, 50, 100):
        assert camera.observe(a, texture[:, shift : shift + 400]) is None
    repeated = np.tile(a[:, :40], (1, 10))
    assert camera.observe(repeated, np.roll(repeated, 12, axis=1)) is None
    for other in (np.flip(a, axis=0), np.roll(a, 12, 1), np.full_like(a, 120)):
        assert camera.observe(a, other) is None
    for other in (a[:, :-1], a.astype(np.float32)):
        with pytest.raises(SensorError, match="resolution"):
            camera.observe(a, other)
    camera.masks[1].fill(0)
    assert camera.observe(a, texture[:, 16:416]) is None


def test_closer_supported_surface_wins_over_background(camera, texture):
    a, b = texture[:, :400].copy(), texture[:, 8:408].copy()
    patch = texture[100:190, 410:530]
    a[100:190, 130:250], b[100:190, 100:220] = patch, patch
    assert camera.observe(a, b).depth_mm == 400


def test_speech_requires_consistency_expires_and_recovers(monkeypatch, capsys):
    speaker = Speaker(text_only=True, words=stereo.WORDS, clip_names=stereo.StereoAlerts.CLIP_NAMES)
    assert all(any(data) for data in speaker.clips.values())
    alerts = stereo.StereoAlerts()
    current = 0

    def step(mm):
        nonlocal current
        current += 1
        now = current * NS // 4
        monkeypatch.setattr(stereo, "boot_ns", lambda: now)
        return alerts.update(speaker, current, now, Surface(mm, 100, 100) if mm else None)

    for item in [500, 700, 690, None, 490, 500, 510]:
        assert step(item) is None
    assert speaker.last == "noDepth"
    for _ in range(12):
        step(750)
    assert speaker.last == "stereoMid"
    assert step(None) is None
    assert speaker.current == b""
    for _ in range(4):
        assert step(None) is None
    assert speaker.last == "noDepth"
    for _ in range(12):
        step(400)
    assert speaker.last == "stereoNear"
    output = capsys.readouterr().err
    assert output.count("Half a meter to one meter.") == 1
    assert output.count("Distance unavailable.") == 2


@pytest.mark.parametrize("sequence,stamp", [(1, NS + 1), (2, NS), (2, 2 * NS), (2, NS - 1)])
def test_invalid_timing_never_speaks(monkeypatch, sequence, stamp):
    speaker = Mock()
    alerts = stereo.StereoAlerts()
    monkeypatch.setattr(stereo, "boot_ns", lambda: NS + 200)
    alerts.update(speaker, 1, NS, None)
    with pytest.raises(SensorError):
        alerts.update(speaker, sequence, stamp, Surface(500, 120, 120))
    speaker.say.assert_not_called()


@pytest.fixture
def device(monkeypatch):
    params = Mock()
    params.get_bool.return_value = True
    monkeypatch.setitem(
        sys.modules, "openpilot.common.params", SimpleNamespace(Params=lambda: params)
    )
    monkeypatch.setattr(cli, "device_name", lambda: "comma 3X")
    monkeypatch.setattr(stereo, "unit_id", lambda: "bench")
    return params


@pytest.mark.parametrize("chair", ["navigator_pro", "pw_999ul"])
def test_live_needs_calibration_and_offroad_before_speech(device, monkeypatch, tmp_path, chair):
    speaker, session = Mock(), Mock()
    monkeypatch.setattr(stereo, "Speaker", speaker)
    monkeypatch.setattr(stereo, "_session", session)
    path = tmp_path / "missing.stereo"
    args = ["stereo", "run", "--chair", chair, "--calibration", str(path)]
    assert cli.main(args) == 1
    device.get_bool.return_value = False
    monkeypatch.setattr(stereo.Calibration, "load", Mock())
    assert cli.main(args) == 1
    stereo.Calibration.load.assert_not_called()
    speaker.assert_not_called()
    session.assert_not_called()
    for option in (["--text-only"], ["--seconds", "901"], ["--reference-mm", "10"]):
        with pytest.raises(SystemExit):
            cli.main(args + option)


@pytest.mark.parametrize("fault", ["stall", "worker", "onroad", "ok"])
def test_live_watchdog_and_reference_stats(device, monkeypatch, capsys, fault):
    source = Mock()
    speaker = Speaker(text_only=True, words=stereo.WORDS, clip_names=stereo.StereoAlerts.CLIP_NAMES)
    monkeypatch.setattr(stereo, "Speaker", lambda words, clip_names: speaker)
    read = Mock(return_value=nullcontext(source))
    monkeypatch.setattr(stereo, "_session", read)
    monkeypatch.setattr(stereo.Calibration, "load", Mock(return_value="verified"))
    now = NS
    monkeypatch.setattr(stereo, "boot_ns", lambda: now)

    def poll(timeout):
        nonlocal now
        now += round(timeout * NS)
        if now > 4 * NS:
            if fault == "onroad":
                device.get_bool.return_value = False
            if fault == "stall":
                return False
        return True

    def receive():
        if fault == "worker" and now > 4 * NS:
            return "Stereo cameras out of sync"
        return now // 1000, now - 10_000_000, Surface(720, 200, 120)

    source.poll.side_effect = poll
    source.recv.side_effect = receive
    test = ["stereo", "run", "--chair", "pw_999ul", "--start-camera", "--seconds", "5"]
    assert cli.main(test + ["--reference-mm", "750"]) == (0 if fault == "ok" else 1)
    read.assert_called_once_with(device, True, "verified", "bench")
    result = capsys.readouterr()
    assert "Half a meter to one meter." in result.err
    if fault == "ok":
        assert "median 30 mm · p95 30 mm" in result.out
        assert speaker.last == "stereoEnd"
    elif fault == "onroad":
        assert speaker.current == b""
        assert "Distance unavailable." not in result.err
    else:
        assert speaker.last == "noDepth"


def test_calibration_does_not_launch_audio_or_overwrite(device, monkeypatch, tmp_path):
    speaker, source = Mock(), Mock()
    monkeypatch.setattr(stereo, "Speaker", speaker)
    result = Mock(spec=stereo.Calibration, baseline_mm=-40)
    source.recv.side_effect = [(1, True), (1, False), result]
    session = Mock(return_value=nullcontext(source))
    monkeypatch.setattr(stereo, "_session", session)
    path = tmp_path / "unit.stereo"
    args = ["stereo", "calibrate", "--square-mm", "24", "--calibration", str(path)]
    assert cli.main(args) == 0
    result.save.assert_called_once_with(path)
    path.write_bytes(b"old")
    assert cli.main(args) == 1
    assert path.read_bytes() == b"old"
    session.assert_called_once()
    speaker.assert_not_called()


@pytest.mark.parametrize("model,chair", [("tizi", "navigator_pro"), ("mici", "pw_999ul")])
def test_device_cli(monkeypatch, tmp_path, model, chair):
    path = tmp_path / "model"
    path.write_text("comma " + model + "\0")
    identify = cli.device_name
    monkeypatch.setattr(cli, "device_name", lambda: identify(path))
    start = Mock()
    monkeypatch.setattr(stereo, "run_stereo", start)
    assert cli.main(["stereo", "run", "--chair", chair]) == 0
    args, name = start.call_args.args
    assert name == cli.DEVICES[model] and args.chair == chair
    assert not any(hasattr(args, option) for option in ("comma", "camera", "text_only"))


def test_demo_uses_no_device(monkeypatch, capsys):
    monkeypatch.setattr(stereo, "pairs", lambda: pytest.fail("opened a camera"))
    monkeypatch.setattr(stereo, "boot_ns", lambda: pytest.fail("used the Linux boot clock"))
    monkeypatch.setattr(cli, "device_name", lambda: pytest.fail("read device metadata"))
    assert cli.main(["stereo", "demo", "--text-only"]) == 0
    result = capsys.readouterr()
    assert result.err.splitlines() == list(stereo.WORDS.values())
    assert "found 1500 mm" in result.out and "No valid disparity" in result.out


def test_worker_returns_only_depth_then_reports_stream_failure(monkeypatch, texture):
    def fake_pairs(service, *, monitor):
        assert monitor
        assert service == "camerad"
        yield 15, NS, texture[:, :400], texture[:, 16:416]
        yield 16, NS + 50_000_000, None, None
        raise SensorError("wide frame lost")

    monkeypatch.setattr(stereo, "pairs", fake_pairs)
    pipe = Mock()
    stereo._worker(pipe, stereo._SyntheticRig(), "unit")
    result, missing, error = pipe.send.call_args_list
    assert missing.args == ((16, NS + 50_000_000, None),)
    seq, stamp, surface = result.args[0]
    assert (seq, stamp, surface.depth_mm) == (15, NS, 750)
    assert error.args == ("wide frame lost",)
    pipe.close.assert_called_once()


def test_calibration_worker_solves_only_after_enough_accepted_views(monkeypatch):
    setup = stereo.Calibrator(24)
    setup.add = Mock(side_effect=lambda *_: setup.views.append(None) is None)
    setup.solve = Mock(return_value="calibration")
    monkeypatch.setattr(stereo, "pairs", lambda _: iter([(0, 0, None, None)] * 20))
    monkeypatch.setattr(stereo.time, "sleep", lambda _: None)
    pipe = Mock()
    stereo._worker(pipe, setup, "unit")
    assert setup.count == stereo.MIN_VIEWS
    setup.solve.assert_called_once_with("unit")
    assert pipe.send.call_args.args == ("calibration",)
    pipe.close.assert_called_once()


def test_worker_cleanup_even_on_timeout(device, monkeypatch):
    from unittest.mock import MagicMock

    ctx = MagicMock()
    reader, writer = MagicMock(), MagicMock()
    ctx.Pipe.return_value = reader, writer
    worker = ctx.Process.return_value
    monkeypatch.setattr(stereo.multiprocessing, "get_context", lambda _: ctx)
    monkeypatch.setattr(stereo, "camera_session", lambda *args: nullcontext())
    with pytest.raises(SensorError), stereo._session(device, False, "calibration", "unit") as conn:
        assert conn is reader
        raise SensorError("timeout")
    worker.terminate.assert_called_once()
    worker.kill.assert_called_once()
    assert worker.join.call_count == 2
    writer.close.assert_called_once()
