#!/usr/bin/env sh
here="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$here/../src${PYTHONPATH:+:$PYTHONPATH}"
py=""
if [ -n "$HESTIA_TEST_PYTHON" ] && [ -x "$HESTIA_TEST_PYTHON" ]; then py="$HESTIA_TEST_PYTHON"; fi
if [ -z "$py" ] && [ -n "$VIRTUAL_ENV" ] && [ -x "$VIRTUAL_ENV/bin/python" ]; then py="$VIRTUAL_ENV/bin/python"; fi
if [ -z "$py" ] && [ -n "$VIRTUAL_ENV" ] && [ -x "$VIRTUAL_ENV/Scripts/python.exe" ]; then py="$VIRTUAL_ENV/Scripts/python.exe"; fi
if [ -z "$py" ] && [ -x "$here/../.venv/bin/python" ]; then py="$here/../.venv/bin/python"; fi
if [ -z "$py" ] && [ -x "$here/../.venv/Scripts/python.exe" ]; then py="$here/../.venv/Scripts/python.exe"; fi
if [ -z "$py" ] && [ -x "$here/../../.venv/bin/python" ]; then py="$here/../../.venv/bin/python"; fi
if [ -z "$py" ] && [ -x "$here/../../.venv/Scripts/python.exe" ]; then py="$here/../../.venv/Scripts/python.exe"; fi
if [ -z "$py" ] && command -v python3 >/dev/null 2>&1; then py="$(command -v python3)"; fi
if [ -z "$py" ] && command -v python >/dev/null 2>&1; then py="$(command -v python)"; fi
"$py" "$here/../../examples/python/run_hardware.py" "$@"
rc=$?
printf "Press any key to continue..."
old=$(stty -g 2>/dev/null) && stty -icanon -echo min 1 time 0
dd bs=1 count=1 >/dev/null 2>&1
[ -n "$old" ] && stty "$old"
echo
exit $rc
