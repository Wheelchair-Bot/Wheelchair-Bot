"""The acquisition side runs on the computer connected to the OAK-D Lite."""

from __future__ import annotations

import time
from collections.abc import Iterator

import numpy as np

from .depth import HEIGHT, WIDTH, Frame, SensorError

STRIDE = 4
SIZE = WIDTH * STRIDE, HEIGHT * STRIDE


def oak_queue(pipeline, dai):
    stereo = pipeline.create(dai.node.StereoDepth)
    for socket, port in (
        (dai.CameraBoardSocket.CAM_B, stereo.left),
        (dai.CameraBoardSocket.CAM_C, stereo.right),
    ):
        camera = pipeline.create(dai.node.Camera).build(socket)
        camera.requestOutput(SIZE, fps=20).link(port)
    stereo.setRectification(True)
    stereo.setDepthAlign(dai.StereoDepthConfig.AlgorithmControl.DepthAlign.RECTIFIED_LEFT)
    stereo.setLeftRightCheck(True)
    stereo.setSubpixel(False)
    stereo.setExtendedDisparity(True)
    stereo.initialConfig.setDepthUnit(dai.LengthUnit.MILLIMETER)
    return stereo.depth.createOutputQueue(maxSize=1, blocking=False)


def from_oak(message, dai) -> Frame:
    transform = message.getTransformation()
    if (
        message.getType() != dai.ImgFrame.Type.RAW16
        or not transform.isValid()
        or transform.getSize() != SIZE
    ):
        raise SensorError("Expected calibrated 640 x 400 RAW16 depth")
    data = message.getFrame()
    if data.shape != SIZE[::-1] or data.dtype != np.uint16:
        raise SensorError("Unexpected depth format")
    # Sample one ray per tile. Adjust its principal point for the sampling offset.
    k = transform.getIntrinsicMatrix()
    offset = STRIDE // 2
    intrinsics = (
        k[0][0] / STRIDE,
        k[1][1] / STRIDE,
        (k[0][2] - offset) / STRIDE,
        (k[1][2] - offset) / STRIDE,
    )
    return Frame(
        message.getSequenceNum(),
        message.getTimestamp().total_seconds(),
        intrinsics,
        data[offset::STRIDE, offset::STRIDE].copy(),
    )


def oak_frames() -> Iterator[tuple[Frame, float]]:
    import depthai as dai

    devices = dai.Device.getAllAvailableDevices()
    if len(devices) != 1 or devices[0].protocol != dai.XLinkProtocol.X_LINK_USB_VSC:
        raise SensorError("Connect exactly one USB OAK-D Lite and check USB permissions")
    with dai.Device(devices[0]) as device, dai.Pipeline(device) as pipeline:
        queue = oak_queue(pipeline, dai)
        pipeline.start()
        deadline = time.monotonic() + 10
        while pipeline.isRunning():
            message = queue.tryGet()
            if message is None:
                if time.monotonic() >= deadline:
                    raise SensorError("No depth frames from the OAK")
                time.sleep(0.003)
                continue
            frame = from_oak(message, dai)
            yield frame, dai.Clock.now().total_seconds() - frame.timestamp
            deadline = time.monotonic() + 1
        raise SensorError("Depth pipeline stopped")


def demo_frames() -> Iterator[tuple[Frame, float]]:
    """Synthetic panels in a level camera view. Uses the same wire format and detector."""
    seq = 0
    for column, distance in ((80, 1300), (49, 1100), (111, 1100), (80, 550)):
        for _ in range(24):
            depth = np.full((HEIGHT, WIDTH), 3500 + seq % 2, dtype=np.uint16)
            depth[35:70, column - 4 : column + 5] = distance
            yield Frame(seq, time.monotonic(), (110, 110, 80, 50), depth), 0.0
            seq += 1
            time.sleep(0.1)
