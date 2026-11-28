#!/usr/bin/env sh
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  exec python3 scripts/bootstrap.py
elif command -v python >/dev/null 2>&1; then
  exec python scripts/bootstrap.py
fi
echo "Python 3.10+ is required. Install it with your package manager or from https://www.python.org/downloads/"
exit 1
