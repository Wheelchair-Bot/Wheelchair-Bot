"""Synthetic tests of the bench warnings. No camera, controller or sound card needed."""

import io
import json
import math
import os
import shlex
import time
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import Mock

import pytest

pytest.importorskip("numpy", reason="Install .[live] for the stationary depth tests")
import numpy as np

from wheelchair.live import cli, link, source
from wheelchair.live.depth import HEIGHT, WIDTH, Detector, Frame, Mount, Obstacle, SensorError
from wheelchair.live.speech import RATE, WORDS, Speaker

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.safety
NAV = Mount("navigator_pro", 610, 750, 150, 0, 0)
FOLD = Mount("pw_999ul", 590, 750, 150, 0, 0)


def scene(column=80, distance=1200):
    depth = np.full((HEIGHT, WIDTH), 3500, dtype=np.uint16)
    depth[40:60, column - 3 : column + 4] = distance
    return Frame(12, 50.0, (100, 100, 80, 50), depth)


@pytest.mark.parametrize("mount", [NAV, FOLD])
@pytest.mark.parametrize(
    "col, distance, side, cue",
    [
        (80, 1650, "ahead", "ahead"),
        (55, 1200, "left", "nearLeft"),
        (105, 1200, "right", "nearRight"),
        (80, 701, "ahead", "ahead"),
        (80, 700, "ahead", "blocked"),
        (80, 300, "ahead", "blocked"),
    ],
)
def test_warning_from_front_edge(mount, col, distance, side, cue):
    result = Detector(mount).detect(scene(col, distance))
    assert result == Obstacle(side, distance - 150)
    assert result.cue == cue


def test_chair_specific_width_and_lateral_camera_offset():
    # Inner edge of the panel is 400 mm right of centre.
    f = scene(123, 1000)
    assert Detector(NAV).detect(f).side == "right"
    assert Detector(FOLD).detect(f) is None
    assert Detector(replace(FOLD, right_mm=-25)).detect(f).side == "right"
    assert Detector(replace(FOLD, width_mm=625)).detect(f).side == "right"
    assert Detector(replace(NAV, setback_mm=400)).detect(scene(80, 300)).clearance_mm == 0


def test_correct_for_downward_pitch_and_exclude_floor():
    mount = replace(FOLD, height_mm=500, pitch_down_deg=25)
    angle = math.radians(mount.pitch_down_deg)
    v = (np.arange(HEIGHT) - 50) / 100
    floor_depth = 500 / np.maximum(0.001, math.sin(angle) + v * math.cos(angle))
    floor = np.tile(np.minimum(floor_depth, 3500).astype(np.uint16)[:, None], (1, WIDTH))
    assert Detector(mount).detect(replace(scene(), depth=floor)) is None
    floor[37:51, 72:87] = 900
    obs = Detector(mount).detect(replace(scene(), depth=floor))
    assert abs(obs.clearance_mm - (900 * math.cos(angle) - 150)) < 2


def test_noise_and_distant_panels_suppressed_nearest_surface_wins():
    f = scene(distance=1651)
    f.depth[45, 80] = 250
    f.depth[30:60, 70] = 0
    assert Detector(NAV).detect(f) is None
    f.depth[35:45, 47:60] = 1100
    f.depth[50:60, 115:123] = 500
    assert Detector(NAV).detect(f) == Obstacle("right", 350)
    f.depth[30:80, :] = 1300
    assert Detector(NAV).detect(f).side == "ahead"


@pytest.mark.parametrize("sector", [32, 64, 96])
@pytest.mark.parametrize("bad", [0, 10, 65535])
def test_one_bad_sector_invalidates_frame(sector, bad):
    f = scene()
    f.depth[:, sector : sector + 32] = bad
    with pytest.raises(SensorError, match="Insufficient"):
        Detector(NAV).detect(f)


@pytest.mark.parametrize(
    "changes",
    [
        {"timestamp": float("nan")},
        {"timestamp": 49.9},
        {"timestamp": 50.4},
        {"sequence": 10},
        {"sequence": 12},
        {"intrinsics": (105, 100, 80, 50)},
        {"intrinsics": (0, 0, 0, 0)},
        {"depth": np.ones((10, 10), dtype=np.uint16)},
        {"depth": np.ones((HEIGHT, WIDTH), dtype=np.float32)},
    ],
)
def test_bad_metadata_out_of_order_or_reconfigured(changes):
    f = scene()
    detector = Detector(NAV)
    detector.detect(f)
    with pytest.raises(SensorError):
        detector.detect(replace(replace(f, sequence=13, timestamp=50.1), **changes))


def test_advancing_sequence_numbers_cannot_hide_frozen_pixels():
    detector = Detector(FOLD)
    for n in range(4):
        detector.detect(replace(scene(), sequence=n, timestamp=n / 4))
    with pytest.raises(SensorError, match="Frozen"):
        detector.detect(replace(scene(), sequence=4, timestamp=1))


@pytest.mark.parametrize(
    "field, value",
    [
        ("chair", "other"),
        ("height_mm", None),
        ("right_mm", True),
        ("width_mm", 600),
        ("height_mm", 0.7),
        ("setback_mm", -50),
        ("right_mm", 395),
        ("pitch_down_deg", float("nan")),
        ("pitch_down_deg", 90),
    ],
)
def test_invalid_calibration(field, value):
    with pytest.raises(ValueError):
        replace(NAV, **{field: value})


def test_mount_templates_cannot_be_mistaken_for_measured_values():
    for mount in [NAV, FOLD]:
        path = ROOT / "examples" / "depth" / f"{mount.chair}.json"
        with pytest.raises(ValueError, match="measured"):
            cli.parse_mount(path.read_text())
        assert cli.parse_mount(json.dumps(asdict(mount))) == mount
    with pytest.raises(ValueError):
        cli.parse_mount('{"chair":"navigator_pro"}')
    with pytest.raises(SystemExit):
        cli.main(["receive", json.dumps(asdict(NAV)), "--text-only"])


def test_depthai_real_sdk_frame_conversion():
    dai = pytest.importorskip("depthai")
    data = np.full((400, 640), 3500, np.uint16)
    data[150:220, 270:360] = 1100
    image = (
        dai.ImgFrame().setType(dai.ImgFrame.Type.RAW16).setWidth(640).setHeight(400).setFrame(data)
    )
    with pytest.raises(SensorError):
        source.from_oak(image, dai)
    image.setTimestamp(dai.Clock.now())
    image.setSequenceNum(52)
    k = [[400, 0, 322], [0, 400, 202], [0, 0, 1]]
    image.setTransformation(dai.ImgTransformation(640, 400, k))
    f = source.from_oak(image, dai)
    assert f.intrinsics == (100, 100, 80, 50)
    assert f.sequence == 52
    assert Detector(NAV).detect(f) == Obstacle("ahead", 950)
    image.setType(dai.ImgFrame.Type.RAW8)
    with pytest.raises(SensorError):
        source.from_oak(image, dai)


def test_depthai_graph_uses_latest_frame_and_millimetres():
    dai = pytest.importorskip("depthai")
    graph = Mock()
    stereo = graph.create.return_value
    stereo.initialConfig = dai.StereoDepthConfig()
    source.oak_queue(graph, dai)
    assert stereo.initialConfig.getDepthUnit() == dai.LengthUnit.MILLIMETER
    assert stereo.setLeftRightCheck.call_args.args == (True,)
    assert stereo.setExtendedDisparity.call_args.args == (True,)
    stereo.depth.createOutputQueue.assert_called_once_with(maxSize=1, blocking=False)


def test_speaker_rate_limit_interrupt_and_actual_pcm():
    with Speaker(text_only=True) as speaker:
        for clip in speaker.clips.values():
            assert RATE < len(clip) < RATE * 5
            assert any(clip)
        speaker.update(Obstacle("left", 700), 0)
        speaker.update(Obstacle("right", 700), 0.1)
        assert speaker.last == "nearLeft"
        speaker.update(Obstacle("right", 450), 0.2)
        out = bytearray(4000)
        speaker.render(out, 2000, None, None)
        assert bytes(out) == speaker.clips["blocked"][:4000]
        assert any(out)
        speaker.update(Obstacle("right", 450), 0.3)
        assert speaker.last_at == 0.2
        speaker.update(Obstacle("right", 450), 4)
        assert speaker.last_at == 4
        speaker.update(None, 9)
        assert speaker.last_at == 4
        speaker.say("lost", 9.1)
        assert speaker.current == speaker.clips["lost"]


@pytest.mark.parametrize("age, elapsed", [(0.3, 0.1), (-0.1, 0), (float("nan"), 0), (0, 0.4)])
def test_network_and_sensor_age_are_combined(age, elapsed):
    with pytest.raises(SensorError):
        link.unpack(link.packet(scene(), age), elapsed)


def test_stream_only_sends_requested_data_and_rejects_truncation():
    data = io.BytesIO()
    link.send(iter([(scene(), 0), (scene(), 0.05)]), io.BytesIO(link.HELLO + b"??"), data, True)
    raw = data.getvalue()
    assert raw.startswith(link.HELLO + b"F") and raw.endswith(b"E")
    payload = raw[len(link.HELLO) + 1 : -1]
    frame, age = link.unpack(payload, 0.03)
    assert age == 0.05
    assert frame.sequence == 12
    np.testing.assert_array_equal(frame.depth, scene().depth)
    with pytest.raises(SensorError):
        link.unpack(payload[:-1], 0.03)


@pytest.mark.parametrize("data", [b"", b"????", link.HELLO + b"E", link.HELLO + b"Fshort"])
def test_loss_preempts_alert_and_ends_session(data):
    r, w = os.pipe()
    os.write(w, data)
    os.close(w)
    speaker = Speaker(text_only=True)
    speaker.say("ahead", 0)
    try:
        with pytest.raises(SensorError):
            link.receive(NAV, speaker, r, io.BytesIO(), False)
        assert speaker.last == "lost"
    finally:
        os.close(r)


def test_silent_reader_times_out():
    r, w = os.pipe()
    try:
        with pytest.raises(SensorError, match="timed out"):
            link.read_exact(r, 1, time.monotonic() + 0.01)
    finally:
        os.close(r)
        os.close(w)


@pytest.mark.parametrize("name, label", [("tizi", "comma 3X"), ("mici", "comma four")])
def test_device_tree_and_ssh_command(tmp_path, name, label):
    path = tmp_path / "model"
    path.write_text("comma " + name + "\x00")
    assert cli.device_name(path) == label
    command = cli.receiver_command(NAV, False, False, "stationary.local")
    assert command[0] == "ssh" and "comma@stationary.local" in command
    assert "-oStrictHostKeyChecking=yes" in command
    remote = shlex.split(command[-1])
    assert remote[:3] == ["python3", "wheelchair-live.pyz", "receive"]
    assert cli.parse_mount(remote[3]) == NAV
    assert remote[4:] == ["--require-comma"]
    path.write_text("comma tici")
    with pytest.raises(ValueError):
        cli.device_name(path)
    with pytest.raises(ValueError):
        cli.receiver_command(NAV, False, False, "-bad host")


def test_actual_cli_synthetic_depth_through_child_process(monkeypatch, capfd):
    # Send a panel followed by an urgent obstacle through actual process pipes.
    frames = [scene(), scene(), scene(distance=500)]
    monkeypatch.setattr(
        cli,
        "demo_frames",
        lambda: ((replace(f, sequence=i, timestamp=i / 10), 0.0) for i, f in enumerate(frames)),
    )
    monkeypatch.setenv("PYTHONPATH", str(ROOT / "src"))
    assert cli.main(["demo", "--text-only", "--chair", "pw_999ul"]) == 0
    stderr = capfd.readouterr().err
    assert "PW-999UL" in stderr and WORDS["blocked"] in stderr and WORDS["ahead"] in stderr


def test_audio_interrupt_has_no_silent_fallback():
    speaker = Speaker(text_only=True)
    speaker.say("ahead", 0.0)
    speaker.render(bytearray(100), 50, None, Mock(output_underflow=True))
    with pytest.raises(RuntimeError, match="Audio output"):
        speaker.update(Obstacle("ahead", 900), 1.0)


def test_processing_cost_counts_towards_expiry(monkeypatch):
    payloads = iter([link.HELLO, b"F", link.packet(scene(), 0.20)])
    monkeypatch.setattr(link, "read_exact", lambda *_: next(payloads))
    clock = Mock()
    clock.monotonic.side_effect = [0, 1, 1.1, 1.2, 1.21]
    monkeypatch.setattr(link, "time", clock)
    speaker = Speaker(text_only=True)
    with pytest.raises(SensorError, match="Processing missed"):
        link.receive(NAV, speaker, -1, io.BytesIO(), False)
    assert speaker.last == "lost"


@pytest.mark.parametrize("model, mount", [("tizi", NAV), ("mici", FOLD)])
def test_remote_receiver_with_emulated_device_identity(tmp_path, model, mount):
    # Launch the actual zipapp entry point on synthetic input, overriding only
    # the Linux device tree read. The test never connects to an SSH server.
    import runpy
    import subprocess
    import sys

    bundle = tmp_path / "wheelchair-live.pyz"
    runpy.run_path(str(ROOT / "scripts" / "build_live.py"))["build"](bundle)
    command = cli.receiver_command(mount, True, True, "stationary.local")
    remote_args = shlex.split(command[-1])[2:]
    harness = """
import sys, runpy
from pathlib import Path
model, sys.argv = sys.argv[1], sys.argv[2:]
read = Path.read_text
def device_tree(self, *args, **kwargs):
    if str(self) == '/sys/firmware/devicetree/base/model':
        return 'comma ' + model + chr(0)
    return read(self, *args, **kwargs)
Path.read_text = device_tree
runpy.run_path(sys.argv[0], run_name='__main__')
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", harness, model, str(bundle), *remote_args],
        input=link.HELLO + b"F" + link.packet(scene(55), 0) + b"E",
        capture_output=True,
        timeout=10,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == link.HELLO + b"??"
    assert cli.DEVICES[model] in result.stderr.decode()
    assert WORDS["nearLeft"] in result.stderr.decode()


def test_alsa_fallback_probe_interrupt_and_error(monkeypatch):
    import sys

    from wheelchair.live import speech

    monkeypatch.setitem(sys.modules, "sounddevice", None)
    monkeypatch.setattr(speech.shutil, "which", lambda _: "/usr/bin/aplay")
    playback = []

    def launch(command, stdin, stdout):
        assert command[0] == "aplay"
        process = Mock()
        process.poll.return_value = None
        process.wait.return_value = 0
        playback.append((process, stdin.read()))
        return process

    monkeypatch.setattr(speech.subprocess, "Popen", launch)
    with Speaker() as speaker:
        assert len(playback) == 1 and not any(playback[0][1])
        speaker.update(Obstacle("left", 1000), 0)
        speaker.update(Obstacle("left", 500), 0.2)
        assert playback[1][1] == speaker.clips["nearLeft"]
        playback[1][0].kill.assert_called_once()
        assert playback[2][1] == speaker.clips["blocked"]
        playback[2][0].poll.return_value = 1
        with pytest.raises(RuntimeError, match="ALSA"):
            speaker.update(None, 2.2)


def test_oak_rejects_missing_or_ambiguous_camera(monkeypatch):
    import sys

    sdk = Mock()
    monkeypatch.setitem(sys.modules, "depthai", sdk)
    for devices in ([], [Mock(), Mock()], [Mock(protocol="network")]):
        sdk.Device.getAllAvailableDevices.return_value = devices
        with pytest.raises(SensorError, match="exactly one USB"):
            next(source.oak_frames())
        sdk.Device.assert_not_called()
