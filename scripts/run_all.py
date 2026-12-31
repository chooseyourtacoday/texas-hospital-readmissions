#!/usr/bin/env python3
"""Run the phase 1 pipeline: download, clean, load SQLite, export queries.

Use --skip-download to rebuild from the committed Texas extracts.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def run(script_name: str) -> None:
    script = SCRIPTS / script_name
    print(f"\n=== {script_name} ===")
    result = subprocess.run([sys.executable, str(script)], cwd=ROOT)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Texas HRRP phase 1 pipeline.")
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Use committed raw extracts instead of calling CMS.",
    )
    args = parser.parse_args()

    if not args.skip_download:
        run("download_cms.py")
    run("clean_and_load.py")
    run("run_queries.py")
    print("\nPhase 1 pipeline finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
