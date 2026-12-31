#!/usr/bin/env sh
here="$(cd "$(dirname "$0")" && pwd)"
py=""
if [ -n "$VIRTUAL_ENV" ] && [ -x "$VIRTUAL_ENV/bin/python" ]; then py="$VIRTUAL_ENV/bin/python"; fi
if [ -z "$py" ] && [ -n "$VIRTUAL_ENV" ] && [ -x "$VIRTUAL_ENV/Scripts/python.exe" ]; then py="$VIRTUAL_ENV/Scripts/python.exe"; fi
if [ -z "$py" ] && [ -x "$here/../.venv/bin/python" ]; then py="$here/../.venv/bin/python"; fi
if [ -z "$py" ] && [ -x "$here/../.venv/Scripts/python.exe" ]; then py="$here/../.venv/Scripts/python.exe"; fi
if [ -z "$py" ] && [ -x "$here/../../.venv/bin/python" ]; then py="$here/../../.venv/bin/python"; fi
if [ -z "$py" ] && [ -x "$here/../../.venv/Scripts/python.exe" ]; then py="$here/../../.venv/Scripts/python.exe"; fi
if [ -z "$py" ] && command -v python3 >/dev/null 2>&1; then py="$(command -v python3)"; fi
if [ -z "$py" ] && command -v python >/dev/null 2>&1; then py="$(command -v python)"; fi
if [ -z "$py" ]; then echo "No Python interpreter was found." >&2; exit 1; fi
"$py" "$here/../tools/run_tests.py" "$@"
rc=$?
printf "Press any key to continue..."
old=$(stty -g 2>/dev/null) && stty -icanon -echo min 1 time 0
dd bs=1 count=1 >/dev/null 2>&1
[ -n "$old" ] && stty "$old"
echo
exit $rc
