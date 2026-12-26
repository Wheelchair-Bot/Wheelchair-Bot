"""Fully local tests of the native camera bench. No physical devices required."""

import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

pytest.importorskip("numpy", reason="Install the native or live extra")
import numpy as np

from wheelchair.live import cli, native, vision
from wheelchair.live.depth import SensorError
from wheelchair.live.speech import Speaker

pytestmark = pytest.mark.safety
NS = 1_000_000_000


def buffer():
    # Odd-looking padding is deliberate. Using width for stride, guessing the UV
    # offset or swapping U and V changes the colours in this fixture.
    data = np.zeros(336 * 672 + 160 * 672, np.uint8)
    y = data[: 320 * 672].reshape(320, 672)
    y[:, :320] = 72
    y[:, 320:640] = 180
    uv = data[336 * 672 :].reshape(160, 672)
    uv[:, :640:2] = 90
    uv[:, 1:640:2] = 150
    return SimpleNamespace(
        data=data, width=640, height=320, stride=672, uv_offset=336 * 672, frame_id=11
    )


def test_padded_nv12_and_letterbox():
    image, rows = vision.nv12_input(buffer())
    assert image.shape == (1, 3, 416, 416)
    assert image.dtype == np.float32 and rows == 208
    np.testing.assert_allclose(image[0, :, 100, 150], [0, 62.136, 100.296], atol=0.05)
    assert (image[0, :, rows:] == 114).all()
    assert (image[0, :, 120, 345] > image[0, :, 120, 54]).all()


@pytest.mark.parametrize("field,value", [("stride", 400), ("uv_offset", 3), ("height", 321)])
def test_reject_bad_frame_layout(field, value):
    buf = buffer()
    setattr(buf, field, value)
    with pytest.raises(SensorError):
        vision.nv12_input(buf)


@pytest.mark.parametrize("level", [15, 28, 110, 245])
def test_illumination_and_occlusion_fail_closed(level):
    buf = buffer()
    buf.data[: buf.uv_offset] = level
    if level != 110:
        buf.data[0 : buf.uv_offset : 4] += 9
    with pytest.raises(vision.ExposureError):
        vision.nv12_input(buf)


def box(x=25, y=15, label=56, size=2.3, score=0.86):
    prediction = np.zeros((1, 3549, 85), np.float32)
    row = prediction[0, 52 * y + x]
    row[:5] = [0, 0, size, size, score]
    row[5 + label] = 0.9
    return prediction


@pytest.mark.parametrize("x, cue", [(7, "objectLeft"), (25, "objectAhead"), (44, "objectRight")])
@pytest.mark.parametrize("category", [0, 56])
def test_regions_never_claim_identity_or_distance(x, cue, category):
    result = vision.select_detection(box(x=x, label=category), 250)
    assert result.cue == cue
    assert result.label == category
    assert result.score == pytest.approx(0.86 * 0.9)


def test_select_one_region_and_ignore_padding_background_noise():
    assert vision.select_detection(box(x=8) + box(x=39, size=2.9), 250).cue == "objectRight"
    for output in [box(y=48), box(score=0.20), box(label=70), box(size=0.3), box(y=3)]:
        assert vision.select_detection(output, 250) is None
    for bad in [box(size=12), box(score=np.nan), np.zeros((1, 85))]:
        with pytest.raises(SensorError):
            vision.select_detection(bad, 250)


def test_model_integrity_required_before_execution(tmp_path):
    path = tmp_path / vision.MODEL
    path.write_bytes(b"some-other-model")
    with pytest.raises(SensorError, match="verified"):
        vision.verified_model(path)


def test_camera_frame_checks_and_freeze(monkeypatch):
    monkeypatch.setattr(native, "boot_ns", lambda: 2 * NS)
    client = Mock(frame_id=11, timestamp_sof=2 * NS - 50_000_000, timestamp_eof=2 * NS)
    buf = buffer()
    client.recv.return_value = buf
    detector = object.__new__(vision.CameraDetector)
    detector.previous = None
    detector.session = Mock()
    detector.session.run.return_value = [box()]
    seq, stamp, item = native.read_frame(client, detector)
    assert (seq, stamp, item.cue) == (11, client.timestamp_sof, "objectAhead")
    with pytest.raises(SensorError, match="frozen"):
        detector.observe(buf, stamp + NS)
    buf.frame_id = 10
    with pytest.raises(SensorError, match="recycled"):
        native.read_frame(client, detector)
    client.timestamp_sof = NS
    with pytest.raises(SensorError, match="timestamp"):
        native.read_frame(client, detector)


def test_two_consecutive_frames_and_rate_limit(monkeypatch):
    speaker = Speaker(text_only=True, words=vision.CAMERA_WORDS)
    detector = native.CameraAlerts()
    a = vision.Detection("objectAhead", 0.84, 0)
    b = vision.Detection("objectLeft", 0.77, 56)
    for step, detection in enumerate([a, None, b, a, a, b, b, b]):
        now = NS + step * 100_000_000
        monkeypatch.setattr(native, "boot_ns", lambda: now)
        detector.update(speaker, step, now, detection)
        assert speaker.last == (None if step < 4 else "objectAhead")
    assert speaker.last_at == pytest.approx(1.4)
    assert set(speaker.clips) == set(vision.CAMERA_WORDS)
    assert all(any(clip) for clip in speaker.clips.values())


@pytest.mark.parametrize("seq, stamp", [(1, NS + 1), (2, NS), (2, 2 * NS), (2, NS - 1)])
def test_never_accept_repeated_old_or_future_frames(monkeypatch, seq, stamp):
    monkeypatch.setattr(native, "boot_ns", lambda: NS + 200)
    alerts = native.CameraAlerts()
    alerts.update(Mock(), 1, NS, None)
    with pytest.raises(SensorError):
        alerts.update(Mock(), seq, stamp, None)


def test_worker_stall_blocks_further_cues(monkeypatch):
    monkeypatch.setattr(native, "boot_ns", lambda: NS)
    pipe, params, speaker = Mock(), Mock(), Mock()
    pipe.poll.side_effect = [True, False]
    pipe.recv.return_value = (1, NS, None)
    with pytest.raises(SensorError, match="timed out"):
        native.monitor(pipe, params, speaker, 60)
    assert pipe.poll.call_args.args == (native.FRAME_LIMIT_NS / 1e9,)
    speaker.say.assert_not_called()


@pytest.mark.parametrize(
    "camera, disabled", [("wide", "DISABLE_ROAD"), ("narrow", "DISABLE_WIDE_ROAD")]
)
def test_only_requested_forward_camera_on_bench_launch(monkeypatch, camera, disabled):
    for key in ["DISABLE_ROAD", "DISABLE_WIDE_ROAD", "LOG_RAW_FRAMES", "DEBUG_FRAMES"]:
        monkeypatch.setenv(key, "1")
    env = native.camera_env(camera)
    assert env["DISABLE_DRIVER"] == env[disabled] == "1"
    assert set(env).intersection({"DISABLE_ROAD", "DISABLE_WIDE_ROAD"}) == {disabled}
    assert "LOG_RAW_FRAMES" not in env and "DEBUG_FRAMES" not in env


def test_never_replace_or_stop_other_camera_processes(monkeypatch):
    params = Mock()
    vipc = Mock()
    monkeypatch.setitem(sys.modules, "msgq.visionipc", SimpleNamespace(VisionIpcClient=vipc))
    start = Mock()
    monkeypatch.setattr(native.subprocess, "Popen", start)
    vipc.available_streams.return_value = {2}
    with native.camera_session(params, "wide", False):
        pass
    with (
        pytest.raises(SensorError, match="already active"),
        native.camera_session(params, "wide", True),
    ):
        pass
    params.get_bool.return_value = False
    with pytest.raises(SensorError, match="offroad"), native.camera_session(params, "wide", False):
        pass
    start.assert_not_called()
    params.get_bool.return_value = True
    vipc.available_streams.return_value = set()
    start.return_value.poll.return_value = None
    with pytest.raises(RuntimeError), native.camera_session(params, "narrow", True):
        raise RuntimeError("Simulated disconnect")
    assert Path(start.call_args.args[0][0]).name == "camerad"
    start.return_value.terminate.assert_called_once()


@pytest.mark.parametrize("case", ["onroad", "startup", "lost", "finished"])
def test_native_session_audio_and_cleanup(monkeypatch, case):
    params = Mock()
    params.get_bool.return_value = case != "onroad"
    monkeypatch.setitem(
        sys.modules, "openpilot.common.params", SimpleNamespace(Params=lambda: params)
    )
    ctx, reader, writer, output = Mock(), Mock(), Mock(), Mock()
    ctx.Pipe.return_value = reader, writer
    worker = ctx.Process.return_value
    worker.is_alive.side_effect = [True, False]
    monkeypatch.setattr(native.multiprocessing, "get_context", lambda method: ctx)
    begin = Mock(return_value=nullcontext(output))
    monkeypatch.setattr(native, "Speaker", begin)
    session = Mock(return_value=nullcontext())
    monkeypatch.setattr(native, "camera_session", session)
    monkeypatch.setattr(cli, "device_name", lambda: "comma four")
    output.say.side_effect = lambda cue, now: setattr(output, "last", cue)
    now = NS
    monkeypatch.setattr(native, "boot_ns", lambda: now)

    def received(timeout):
        nonlocal now
        now += NS // 2
        if case == "startup":
            params.get_bool.return_value = False
            return False
        return case != "lost" or now < 2 * NS

    reader.poll.side_effect = received
    reader.recv.side_effect = lambda: (now // 1000, now, None)
    result = cli.main(["native", "--chair", "pw_999ul", "--seconds", "5"])
    assert result == (0 if case == "finished" else 1)
    if case == "onroad":
        begin.assert_not_called()
        session.assert_not_called()
        return
    assert [call.args[0] for call in output.say.call_args_list] == [
        "testOnly",
        "finished" if case == "finished" else "unavailable",
    ]
    output.finish.assert_called_once()
    worker.terminate.assert_called_once()
    worker.join.assert_called_once()
    reader.close.assert_called_once()
    writer.close.assert_called_once()


@pytest.mark.parametrize("model, chair", [("tizi", "navigator_pro"), ("mici", "pw_999ul")])
def test_command_uses_no_host_or_external_sensor(monkeypatch, tmp_path, model, chair):
    device = tmp_path / "model"
    device.write_text("comma " + model + "\0")
    get_device = cli.device_name
    monkeypatch.setattr(cli, "device_name", lambda: get_device(device))
    start = Mock()
    monkeypatch.setattr(native, "run_native", start)
    assert cli.main(["native", "--chair", chair, "--start-camera"]) == 0
    args, hardware = start.call_args.args
    assert hardware == cli.DEVICES[model] and args.chair == chair
    assert args.camera == "wide" and args.start_camera
    assert not hasattr(args, "comma")
    with pytest.raises(SystemExit):
        cli.main(["native", "--chair", chair, "--camera", "cabin"])
