"""Run the models tests and examples. Extra arguments go to pytest."""
import os
import subprocess
import sys
from pathlib import Path

PYTHON_DIR = Path(__file__).resolve().parents[2]
OUTPUT_FILE = PYTHON_DIR / "tests" / "test_output.txt"
TARGETS = [
    "tests/models/test_models.py",
    "tests/models/test_recommender.py",
    "tests/test_examples.py",
]


def main() -> int:
    print("[Hestia.models] run tests")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", *TARGETS, *sys.argv[1:]],
        cwd=PYTHON_DIR,
    )
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
