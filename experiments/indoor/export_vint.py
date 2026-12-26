"""Export the public early-fusion ViNT checkpoint and check CPU parity.

Use Python 3.11, torch 2.6.0+cpu, efficientnet-pytorch 0.7.1, numpy 2.2.6,
onnx 1.17.0 and onnxruntime 1.23.2. Download SOURCE_URL as source.tar.gz
and MODEL_URL as vint.pth into one scratch folder, then pass the folder.

ViNT expects six normalized RGB images, oldest first, and an RGB goal.
The distance output is a learned temporal estimate, never obstacle range.
"""

import argparse
import hashlib
import sys
import tarfile
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import onnx
import onnxruntime as ort
import torch

REV = "dca79815b704e5aa9c6bdc3082351f9e3b2848c2"
SOURCE_URL = f"https://codeload.github.com/robodhruv/visualnav-transformer/tar.gz/{REV}"
SOURCE_HASH = "e50a45e65e5251e827224c1525f28f77193b4ff44c93afd3934cd0623bc04f0a"
MODEL_URL = (
    "https://drive.usercontent.google.com/download?"
    "id=1ckrceGb5m_uUtq3pD8KHwnqtJgPl6kF5&export=download&confirm=t"
)
MODEL_HASH = "155fd72de2e98ae0e2fef9404072e1aefa79dae5f7f2411d4bcf7e384b83aa1f"


def verify(path: Path, expected: str, url: str):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Expected {path.name} from {url} with SHA-256 {expected}")


class Record:
    """Capture plain module fields without importing serialized training classes."""

    def __new__(cls, *args):
        return object.__new__(cls)

    def __init__(self, *args):
        pass

    def __setstate__(self, fields):
        if isinstance(fields, dict):
            self.__dict__.update(fields)


def tensors(module, prefix=""):
    for group in ("_buffers", "_parameters"):
        for name, value in getattr(module, group, {}).items():
            if value is not None:
                yield prefix + name, value
    for name, child in module._modules.items():
        if child is not None:
            yield from tensors(child, prefix + name + ".")


def load_model(folder: Path):
    source, weights = folder / "source.tar.gz", folder / "vint.pth"
    verify(source, SOURCE_HASH, SOURCE_URL)
    verify(weights, MODEL_HASH, MODEL_URL)
    # The original archive stores whole training objects. Substitute an inert
    # record for every unknown class. Never import names from the checkpoint.
    containers = {"collections.defaultdict": defaultdict, "builtins.dict": dict}
    names = torch.serialization.get_unsafe_globals_in_checkpoint(weights)
    with torch.serialization.safe_globals([(containers.get(name, Record), name) for name in names]):
        checkpoint = torch.load(weights, map_location="cpu", weights_only=True, mmap=True)
    with TemporaryDirectory() as tmp, tarfile.open(source) as archive:
        root = f"visualnav-transformer-{REV}/train"
        for item in archive:
            if item.name.startswith(root + "/vint_train/") and item.name.endswith(".py"):
                archive.extract(item, tmp, filter="data")
        sys.path.insert(0, str(Path(tmp) / root))
        try:
            from vint_train.models.vint.vint import ViNT

            model = ViNT(mha_num_attention_layers=4, mha_num_attention_heads=4)
        finally:
            sys.path.pop(0)
    model.load_state_dict(dict(tensors(checkpoint["model"])), strict=True)
    return model.eval()


@torch.no_grad()
def export(model, destination: Path):
    torch.manual_seed(42)
    fixtures = [(torch.randn(1, 18, 64, 85), torch.randn(1, 3, 64, 85)) for _ in range(4)]
    expected = [model(*images) for images in fixtures]
    # Use equivalent traceable layers for the static CPU graph.
    model.obs_encoder.set_swish(memory_efficient=False)
    model.goal_encoder.set_swish(memory_efficient=False)
    torch.backends.mha.set_fastpath_enabled(False)
    scratch = destination.with_suffix(".tmp.onnx")
    torch.onnx.export(
        model,
        fixtures[0],
        scratch,
        input_names=["obs", "goal"],
        output_names=["temporal_distance", "waypoints"],
        opset_version=17,
    )
    onnx.checker.check_model(str(scratch))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(scratch), options, providers=["CPUExecutionProvider"])
    for (obs, goal), reference in zip(fixtures, expected):
        outputs = session.run(None, {"obs": obs.numpy(), "goal": goal.numpy()})
        for output, target in zip(outputs, reference):
            np.testing.assert_allclose(output, target.numpy(), atol=1e-4, rtol=0, equal_nan=False)
            print(output.shape, "max absolute error", np.abs(output - target.numpy()).max())
    scratch.replace(destination)
    print(hashlib.sha256(destination.read_bytes()).hexdigest(), destination.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    torch.set_num_threads(4)
    export(load_model(folder), folder / "vint.onnx")
