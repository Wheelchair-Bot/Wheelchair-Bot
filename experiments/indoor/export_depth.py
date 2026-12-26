"""Export and compare Depth Anything V2 Metric Hypersim Small on a CPU.

Use Python 3.11, torch 2.6.0+cpu, torchvision 0.21.0+cpu, numpy 2.2.6,
opencv-python-headless 4.11.0.86, onnx 1.17.0 and onnxruntime 1.23.2.
Download the two pinned URLs below as source.tar.gz and the named checkpoint
in a scratch directory, then pass that directory as the only argument.
The ONNX graphs accept normalized RGB tensors and return predicted metres.
"""

import argparse
import hashlib
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import onnx
import onnxruntime as ort
import torch

REV = "a561b849ebae10a6f5ef49e26c83cbbcd36c71bf"
SOURCE_URL = f"https://codeload.github.com/DepthAnything/Depth-Anything-V2/tar.gz/{REV}"
SOURCE_HASH = "b2669539dd6d9d1bfe1b28ee50989525c1c13d44226d59d7574a618b4fe2f798"
WEIGHTS = "depth_anything_v2_metric_hypersim_vits.pth"
MODEL_URL = (
    "https://huggingface.co/depth-anything/Depth-Anything-V2-Metric-Hypersim-Small/"
    f"resolve/3bc65d4e14a6786a61acec16453c50e12bf5f338/{WEIGHTS}"
)
MODEL_HASH = "b782898d8a3e8be1f639de33837ed85e9b4b73e40f8f5e5cd99067588d722545"


def verify(path: Path, expected: str, url: str):
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Expected {path.name} from {url} with SHA-256 {expected}")


def load_model(folder: Path):
    source, weights = folder / "source.tar.gz", folder / WEIGHTS
    verify(source, SOURCE_HASH, SOURCE_URL)
    verify(weights, MODEL_HASH, MODEL_URL)
    with TemporaryDirectory() as tmp, tarfile.open(source) as archive:
        root = f"Depth-Anything-V2-{REV}/metric_depth"
        for item in archive:
            if item.name.startswith(root + "/depth_anything_v2/") and item.name.endswith(".py"):
                archive.extract(item, tmp, filter="data")
        sys.path.insert(0, str(Path(tmp) / root))
        try:
            from depth_anything_v2.dpt import DepthAnythingV2

            model = DepthAnythingV2(
                encoder="vits", features=64, out_channels=[48, 96, 192, 384], max_depth=20
            )
        finally:
            sys.path.pop(0)
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    return model.eval()


@torch.no_grad()
def export(model, destination: Path, height: int, width: int):
    # Use the original transform and the camera's aspect ratio. The fixture
    # tests conversion fidelity only. It provides no physical distance labels.
    sample = np.random.default_rng(73).integers(256, size=(1208, 1928, 3), dtype=np.uint8)
    rgb, _ = model.image2tensor(sample, input_size=height)
    rgb = rgb.cpu()
    if tuple(rgb.shape) != (1, 3, height, width):
        raise ValueError(f"Unexpected source transform output {rgb.shape}")
    expected = model(rgb).numpy()
    scratch = destination.with_suffix(".tmp.onnx")
    torch.onnx.export(
        model, rgb, scratch, input_names=["image"], output_names=["depth"], opset_version=17
    )
    onnx.checker.check_model(str(scratch))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    session = ort.InferenceSession(str(scratch), options, providers=["CPUExecutionProvider"])
    actual = session.run(["depth"], {"image": rgb.numpy()})[0]
    error = np.abs(actual - expected)
    print(f"{destination.name} {actual.shape} mean={error.mean():.7g} max={error.max():.7g}")
    np.testing.assert_allclose(actual, expected, atol=1e-3, rtol=0, equal_nan=False)
    scratch.replace(destination)
    print(hashlib.sha256(destination.read_bytes()).hexdigest(), destination.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    torch.set_num_threads(4)
    model = load_model(folder)
    export(model, folder / "edge.onnx", 168, 266)
    export(model, folder / "medium.onnx", 280, 448)
    export(model, folder / "reference.onnx", 518, 826)
