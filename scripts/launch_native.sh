#!/bin/sh
# Portable, foreground bench session. Never install an openpilot service.
set -eu
cd "$(dirname "$0")"
if [ "$(uname -m)" != aarch64 ]; then
  echo "This package needs the ARM64 Python environment on a comma 3X or four." >&2
  exit 1
fi
abi=$(python3 -c 'import sys; print("%d%d" % sys.version_info[:2])')
if [ ! -d "runtime/cp$abi" ]; then
  echo "Use the device's CPython 3.11 or 3.12 environment." >&2
  exit 1
fi
export PYTHONPATH="$PWD/runtime/cp$abi:/data/openpilot:/data/openpilot/msgq_repo${PYTHONPATH:+:$PYTHONPATH}"
export OPENBLAS_NUM_THREADS=1
exec python3 -B wheelchair-live.pyz native "$@"
