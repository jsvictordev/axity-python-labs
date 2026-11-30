"""Run the sales CLI from this checkout and forward its exit status."""

import sys
from pathlib import Path
from subprocess import TimeoutExpired

from lab_06_01_csv_ingestion_and_reporting.automation import run_pipeline

try:
    outcome = run_pipeline(Path(__file__).resolve().parents[1], sys.argv[1:])
except TimeoutExpired:
    print("Sales pipeline timed out.", file=sys.stderr)
    raise SystemExit(124) from None

print(outcome.stdout, end="")
print(outcome.stderr, end="", file=sys.stderr)
raise SystemExit(outcome.returncode)
