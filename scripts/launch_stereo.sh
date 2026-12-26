#!/bin/sh
# Keep the wheel contents local to this foreground session and its worker.
set -eu
cd "$(dirname "$0")"
abi=$(python3 -B - <<'PY'
import os
import platform
import sys

if platform.machine() != "aarch64" or sys.platform != "linux":
    sys.exit("This kit requires an ARM64 Linux environment on a comma 3X or four.")
if sys.implementation.name != "cpython" or sys.version_info[:2] not in ((3, 11), (3, 12)):
    sys.exit("Use the device's CPython 3.11 or 3.12 environment.")
libc = os.confstr("CS_GNU_LIBC_VERSION") or ""
if not libc.startswith("glibc ") or tuple(map(int, libc.split()[1].split("."))) < (2, 28):
    sys.exit("The stereo kit requires glibc 2.28 or newer.")
print("cp%d%d" % sys.version_info[:2])
PY
)
if [ ! -f "runtime/shared/cv2/cv2.abi3.so" ] || [ ! -f "runtime/$abi/numpy/__init__.py" ]; then
  echo "Incomplete stereo kit. Unpack the ZIP into a fresh directory." >&2
  exit 1
fi
export PYTHONPATH="$PWD/runtime/shared:$PWD/runtime/$abi:/data/openpilot:/data/openpilot/msgq_repo${PYTHONPATH:+:$PYTHONPATH}"
export OPENBLAS_NUM_THREADS=1
exec python3 -B wheelchair-live.pyz stereo "$@"
