"""Run the Hestia test suite. Extra arguments go to pytest."""
import os
import subprocess
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
PYTHON_DIR = TOOLS_DIR.parent
OUTPUT_FILE = PYTHON_DIR / "tests" / "test_output.txt"


def main() -> int:
    if os.name == "nt":
        repository_venv = PYTHON_DIR.parent / ".venv" / "Scripts" / "python.exe"
        try:
            using_repository_venv = Path(sys.executable).resolve() == repository_venv.resolve()
        except OSError:
            using_repository_venv = False
        if repository_venv.is_file() and not using_repository_venv:
            return subprocess.call([str(repository_venv), str(Path(__file__).resolve()), *sys.argv[1:]])

    print("[Hestia] run tests")
    OUTPUT_FILE.write_text("", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", *sys.argv[1:]],
        cwd=PYTHON_DIR,
    )
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
