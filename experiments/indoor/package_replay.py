"""Build a standalone replay bundle. No model downloads happen on the target."""

import argparse
import csv
import hashlib
import json
import shutil
import tarfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from replay import EXAMPLES, ROOT, WORDS

REPO = ROOT.parents[1]
MODELS = {
    "edge.onnx": "ae1bb8d47b42873c2180774cb8d6e5a57f8c9aa5f192cd9e9ee33055581ee168",
    "vint.onnx": "8c3a748f60f7f5b502b4bd4ff9fa5908052a1c7989fc3afebfbab1323f4c8b01",
}


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def record(cache, results, out):
    values = {}
    with (results / "bearings.csv").open() as f:
        bearings = {(int(r["segment"]), int(r["frame"])): r["recorded"] for r in csv.DictReader(f)}
    for j, (segment, frame) in enumerate(EXAMPLES):
        folder = cache / str(segment)
        values[f"h{j}"] = np.stack(
            [
                np.load(folder / f"nav{i}.npy", allow_pickle=False)
                for i in range(frame - 25, frame + 1, 5)
            ]
        )
        values[f"g{j}"] = np.load(folder / f"nav{frame+60}.npy", allow_pickle=False)
        values[f"d{j}"] = np.load(folder / f"edge{frame}.npy", allow_pickle=False)
        values[f"r{j}"] = bearings.get((segment, frame), "unscored")
    np.savez(out / "recording.npz", **values)


def bundle(args):
    out = args.output / "Indoor-replay"
    out.mkdir(parents=True, exist_ok=False)
    record(args.cache, args.results, out)
    for name, folder in [("edge.onnx", args.depth), ("vint.onnx", args.vint)]:
        if sha(folder / name) != MODELS[name]:
            raise ValueError(f"Unexpected export {name}")
        shutil.copyfile(folder / name, out / name)
    for src, dest in ((args.depth, "LICENSE-depth"), (args.vint, "LICENSE-vint")):
        with tarfile.open(src / "source.tar.gz") as source:
            (license_file,) = [
                m for m in source if m.name.count("/") == 1 and m.name.endswith("/LICENSE")
            ]
            (out / dest).write_bytes(source.extractfile(license_file).read())
    for name in (
        "indoor_models.py",
        "replay.py",
        "run.sh",
        "README.md",
        "NOTICE.txt",
        "LICENSE-commabody",
    ):
        shutil.copyfile(ROOT / name, out / name)
    shutil.copyfile(REPO / "LICENSE", out / "LICENSE")
    (out / "voice").mkdir()
    for cue in WORDS:
        shutil.copyfile(ROOT / f"voice/{cue}.wav", out / f"voice/{cue}.wav")
    checks = {
        **MODELS,
        **{k: sha(out / k) for k in ["recording.npz", *[f"voice/{k}.wav" for k in WORDS]]},
    }
    (out / "manifest.json").write_text(json.dumps(checks, indent=2) + "\n")
    base = REPO / "media/Wheelchair-Bot-comma.zip"
    if sha(base) != "d7058b660982ee693eee0c2f841eb81a775a5c8067fcfe14473cb7dbb2e6c171":
        raise ValueError("Use the original runtime package from PR 62")
    with ZipFile(base) as runtime:
        for item in runtime.infolist():
            name = item.filename.removeprefix("Wheelchair-Bot-comma/")
            if name.startswith("runtime/") and not item.is_dir():
                path = out / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(runtime.read(item))
    with ZipFile(args.output / "Indoor-replay.zip", "w", ZIP_DEFLATED, compresslevel=2) as archive:
        for path in sorted(out.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(args.output))
    print(sha(args.output / "Indoor-replay.zip"), "Indoor-replay.zip")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "results", "depth", "vint", "output"):
        parser.add_argument(name, type=Path)
    bundle(parser.parse_args())
