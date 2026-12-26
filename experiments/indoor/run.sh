#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$(uname -m)" != aarch64 ]; then
  echo "Use an isolated comma 3X or four for the speaker test." >&2
  exit 1
fi
abi=$(python3 -c 'import sys; print("%d%d" % sys.version_info[:2])')
if [ ! -d "runtime/cp$abi" ]; then
  echo "This package needs CPython 3.11 or 3.12." >&2
  exit 1
fi
export PYTHONPATH="$PWD/runtime/cp$abi:/data/openpilot:/data/openpilot/msgq_repo${PYTHONPATH:+:$PYTHONPATH}"
export OPENBLAS_NUM_THREADS=1
exec python3 -B replay.py --speaker "$@"
