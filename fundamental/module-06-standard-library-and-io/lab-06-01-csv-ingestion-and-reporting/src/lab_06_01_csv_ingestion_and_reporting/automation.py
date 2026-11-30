"""Run the installed pipeline as a bounded child process."""

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path


def run_pipeline(
    root: Path, arguments: Sequence[str] = (), *, timeout: float = 60
) -> subprocess.CompletedProcess[str]:
    """Capture both streams and return the child process status."""
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "lab_06_01_csv_ingestion_and_reporting",
            "--root",
            str(root.resolve()),
            *arguments,
        ],
        cwd=root,
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=timeout,
    )
