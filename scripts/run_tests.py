"""Run the simulation tests and the isolated backend/shared suites."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    # The legacy backend and the root library both use the name wheelchair_bot.
    # Keep them in separate Python processes with distinct import paths.
    failed = False
    for directory, options in [
        (ROOT, ["--cov-report=xml"]),
        (ROOT / "packages/shared", []),
        (ROOT / "packages/backend", []),
    ]:
        print(f"Testing {directory}", flush=True)
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "--tb=short", *options], cwd=directory
        )
        failed |= bool(result.returncode)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
