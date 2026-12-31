"""Run software inventory, dependency, installer, and doctor tests."""
import os
import subprocess
import sys
from pathlib import Path

PYTHON_DIR = Path(__file__).resolve().parents[2]
OUTPUT_FILE = PYTHON_DIR / "tests" / "test_output.txt"
TARGETS = [
    "tests/software",
]


def main() -> int:
	print("[Hestia.software] run tests")
	proc = subprocess.run(
		[sys.executable, "-m", "pytest", *TARGETS, *sys.argv[1:]],
		cwd=PYTHON_DIR,
	)
	return proc.returncode


if __name__ == "__main__":
	sys.exit(main())