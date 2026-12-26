# Reproduce the indoor model test

Use a separate Linux CPU environment. These steps start in `experiments/indoor`. Model exports, caches, logs and the replay ZIP stay outside the source tree. Allow about 10 GB of working space. The supplied [raw predictions](results/) omit the host-specific timing column. Run the tests on them without retrieving the recording or training checkpoints.

```sh
work=$(mktemp -d)
python3.11 -m venv "$work/env"
. "$work/env/bin/activate"
python -m pip install numpy==2.2.6 onnxruntime==1.23.2
python -m unittest test_replay
```

## Inputs and model conversion

The [ViNT](export_vint.py) and [Depth Anything](export_depth.py) exporters define the upstream revisions, URLs and hashes. They verify the archive and checkpoints before loading. The exporters use the upstream implementation files from the pinned sources. Model files can be hundreds of megabytes. The ViNT training checkpoint is loaded in weights-only mode using inert records for training types. The authors describe [ViNT](https://github.com/robodhruv/visualnav-transformer) as a code and checkpoint release. The archive includes the upstream MIT license. We found no separate checkpoint license. See [model and recording credits](NOTICE.txt).

```sh
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.6.0+cpu torchvision==0.21.0+cpu
python -m pip install onnx==1.17.0 efficientnet-pytorch==0.7.1 pillow==11.3.0 opencv-python-headless==4.11.0.86 pycapnp==2.3.0
mkdir -p "$work"/{data,schema/include,vint,depth,cache,results}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
for name in vint depth; do
  url=$(python -c "import export_$name as m; print(m.SOURCE_URL)")
  curl -fL "$url" -o "$work/$name/source.tar.gz"
  url=$(python -c "import export_$name as m; print(m.MODEL_URL)")
  filename=$(python -c "import export_$name as m; print(getattr(m,'WEIGHTS','vint.pth'))")
  curl -fL "$url" -o "$work/$name/$filename"
  python "export_$name.py" "$work/$name"
done
```

## Recorded data and logs

```sh
curl -fL https://huggingface.co/datasets/commaai/commabody/resolve/16123f8d2cf28e39cf52e0e1bfb5c0e6975287d0/data-00000.tar.gz -o "$work/office.tar.gz"
echo "0e5a55b12f9cf8a76710e9cdc3eee3967bf8cf38d13044cf7f6988cdf5c542b7  $work/office.tar.gz" | sha256sum -c - &&
  tar -xzf "$work/office.tar.gz" -C "$work/data" --no-same-owner --wildcards '*--[012].dcamera.hevc' '*--[012].info.json' '*--[012].rlog.bz2'
for file in log legacy car custom; do
  curl -fL "https://raw.githubusercontent.com/commaai/cereal/b1a1afebb8533a96ff0e8efbba7c10eb47df2af0/$file.capnp" -o "$work/schema/$file.capnp"
done
cp "$(python -c 'import pathlib,capnp;print(pathlib.Path(capnp.__file__).parent)')/c++.capnp" "$work/schema/include/"
python align_log.py "$work/data" "$work/schema" "$work/frames.csv"
```

## Inference, scoring and local kit

The runs use two CPU threads per ONNX session. Frame IDs are zero-based within each segment. Fixed-shape exports are required. The packager checks the hashes from this run and copies both ARM64 runtime trees and license files from the separate published kit in `media/`. Use an empty output folder.

```sh
for s in 0 1 2; do
  python prepare.py "$work/data" "$work/cache" "$s"
  for graph in "$work/vint/vint.onnx" "$work/depth/"{edge,medium,reference}.onnx; do
    python infer.py "$graph" "$work/cache" "$s" "$work/results"
  done
done
python score.py "$work/results" "$work/frames.csv"
python package_replay.py "$work/cache" "$work/results" "$work/depth" "$work/vint" "$work/out"
python "$work/out/Indoor-replay/replay.py" --render "$work/out/Recorded-cues.wav"
ffmpeg -n -i "$work/out/Recorded-cues.wav" -codec:a libmp3lame -q:a 2 "$work/out/Recorded-cues.mp3"
python report.py "$work/results" "$work/cache" "$work/out/Recorded-cues.mp3" "$work/out/Indoor-results.html"
```

The HTML page is specific to this experiment. Its captions and narrative use these fixed scenes and counts. Refer to [the findings](FINDINGS.md) for input selection, scoring limits and interpretation and [the bench guide](README.md) for the recorded speaker test.
