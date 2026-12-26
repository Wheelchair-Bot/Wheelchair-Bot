"""Run a local or comma stationary warning bench, with no vehicle connection."""

from __future__ import annotations

import argparse
import json
import math
import re
import shlex
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from wheelchair.comma import DEVICES
from wheelchair.wheelchairs.profiles import PROFILES

from .depth import CHAIRS, Mount
from .link import receive, send
from .source import demo_frames, oak_frames
from .speech import Speaker

MODEL = Path("/sys/firmware/devicetree/base/model")


def device_name(path: Path = MODEL) -> str:
    model = path.read_text().strip("\0\n ").split("comma ")[-1]
    if model not in DEVICES:
        raise ValueError("Expected a comma 3X (tizi) or four (mici)")
    return DEVICES[model]


def receiver_command(mount: Mount, demo: bool, text_only: bool, host: str | None) -> list[str]:
    args = ["receive", json.dumps(asdict(mount), allow_nan=False)]
    if demo:
        args.append("--demo")
    if text_only:
        args.append("--text-only")
    if host is None:
        if sys.argv[0].endswith(".pyz"):
            return [sys.executable, sys.argv[0], *args]
        return [sys.executable, "-m", "wheelchair.live", *args]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,252}", host):
        raise ValueError("Use the hostname or IPv4 address of the bench comma")
    return [
        "ssh",
        "-T",
        "-oBatchMode=yes",
        "-oStrictHostKeyChecking=yes",
        "-oForwardAgent=no",
        "-oConnectTimeout=8",
        "-oServerAliveInterval=2",
        "-oServerAliveCountMax=2",
        "comma@" + host,
        shlex.join(["python3", "wheelchair-live.pyz", *args, "--require-comma"]),
    ]


def run(mount: Mount, demo: bool, text_only: bool, host: str | None) -> int:
    command = receiver_command(mount, demo, text_only, host)
    frames = demo_frames() if demo else oak_frames()
    with subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, start_new_session=True
    ) as child:
        try:
            send(frames, child.stdout, child.stdin, demo)
        finally:
            try:
                child.stdin.close()  # EOF makes a live receiver announce the fault.
            finally:
                frames.close()
                try:
                    child.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
    return child.returncode


def parse_mount(text: str) -> Mount:
    try:
        return Mount(**json.loads(text))
    except TypeError as error:
        raise ValueError("Use one complete mount template from examples/depth") from error


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    demo = modes.add_parser("demo", help="Hear warnings from synthetic depth panels")
    demo.add_argument("--chair", choices=CHAIRS, required=True)
    demo.add_argument("--text-only", action="store_true", help="Skip audio in the demo")
    oak = modes.add_parser("oak", help="Stationary USB OAK-D Lite bench only")
    oak.add_argument("--mount", required=True, type=Path, help="Measured JSON bench geometry")
    native = modes.add_parser("native", help="Standalone comma camera and speaker bench")
    native.add_argument("--chair", choices=CHAIRS, required=True)
    native.add_argument("--camera", choices=("wide", "narrow"), default="wide")
    native.add_argument("--seconds", type=int, default=60, help="Test duration, 5 to 900 seconds")
    native.add_argument(
        "--start-camera", action="store_true", help="Launch only camerad on an idle bench device"
    )
    native.add_argument(
        "--model", type=Path, default=Path("yolox_nano.onnx"), help="Local YOLOX-Nano ONNX file"
    )
    stereo = modes.add_parser("stereo", help="Stationary two-camera depth bench")
    actions = stereo.add_subparsers(dest="action", required=True)
    calibrate = actions.add_parser("calibrate", help="Measure this device with a checkerboard")
    calibrate.add_argument("--square-mm", required=True, type=float, help="Measured square side")
    test = actions.add_parser("run", help="Report depth from both built-in forward cameras")
    test.add_argument("--chair", choices=CHAIRS, required=True)
    test.add_argument(
        "--reference-mm", type=int, help="Compare with a measured, front-facing test plane"
    )
    for action, duration in ((calibrate, 300), (test, 60)):
        action.add_argument("--calibration", type=Path, default=Path("unit.stereo"))
        action.add_argument("--seconds", type=int, default=duration, help="5 to 900 seconds")
        action.add_argument("--start-camera", action="store_true", help="Start idle camerad")
    synthetic = actions.add_parser("demo", help="Synthetic image pairs only, no camera access")
    synthetic.add_argument("--text-only", action="store_true", help="Skip synthetic demo audio")
    for mode in (demo, oak):
        mode.add_argument(
            "--comma", metavar="HOST", help="Run detection and speech on a bench comma"
        )
    listener = modes.add_parser("receive", help="Internal depth receiver over stdin/stdout")
    listener.add_argument("geometry")
    listener.add_argument("--demo", action="store_true")
    listener.add_argument("--text-only", action="store_true")
    listener.add_argument("--require-comma", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.mode == "stereo":
            if args.action == "demo":
                from .stereo import demo as stereo_demo

                stereo_demo(args.text_only)
                return 0
            if not 5 <= args.seconds <= 900:
                parser.error("Choose a duration between 5 and 900 seconds")
            if args.action == "run" and args.reference_mm is not None:
                if not 250 <= args.reference_mm <= 2000:
                    parser.error("Use a measured reference plane between 250 and 2000 mm")
            from .stereo import run_stereo

            run_stereo(args, device_name())
            return 0
        if args.mode == "native":
            from .native import run_native

            if not 5 <= args.seconds <= 900:
                parser.error("Choose a duration between 5 and 900 seconds")
            run_native(args, device_name())
            return 0
        if args.mode == "demo":
            width = math.ceil(PROFILES[args.chair].width * 1000)
            return run(Mount(args.chair, width, 750, 150, 0, 0), True, args.text_only, args.comma)
        if args.mode == "oak":
            mount = parse_mount(args.mount.read_text(encoding="utf-8"))
            return run(mount, False, False, args.comma)

        if args.text_only and not args.demo:
            parser.error("Text-only operation is restricted to synthetic demos")
        mount = parse_mount(args.geometry)
        target = device_name() if args.require_comma else "local"
        label = "Synthetic depth demo" if args.demo else "Stationary USB depth bench"
        print(f"{label} · {PROFILES[mount.chair].name} · {target}", file=sys.stderr)
        print("No mobility guidance. Silence does not indicate clearance.", file=sys.stderr)
        with Speaker(args.text_only) as speaker:
            receive(mount, speaker, sys.stdin.fileno(), sys.stdout.buffer, args.demo)
        return 0
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        # Vendor USB and PortAudio drivers have their own exception types.
        print(f"Bench stopped · {error}", file=sys.stderr)
        return 1
