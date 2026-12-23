#!/bin/zsh
# Double-click to open gelometer in the browser. The first run installs what it
# needs into .venv beside this file. Close the window to stop the program.
cd "${0:A:h}" || exit 1
PY=.venv/bin/python
if ! "$PY" -c 'import numpy, scipy, tifffile, matplotlib, fastapi, uvicorn, multipart' 2>/dev/null; then
  echo "Installing (first run only)..."
  for p in python3.12 python3.13 python3.11 python3.14 python3 \
           /opt/homebrew/Caskroom/miniforge/base/bin/python; do
    p=$(whence -p $p) && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null &&
      { BASE=$p; break; }
  done
  if [[ -z $BASE ]]; then
    echo "gelometer needs Python 3.10 or later: https://www.python.org/downloads/"; read -k1; exit 1
  fi
  "$BASE" -m venv .venv && "$PY" -m pip install -q -r requirements.txt || { echo "Installation failed."; read -k1; exit 1; }
fi
# `python -m` from this folder, not the installed `gelometer` command: files in a
# .venv on a synced Desktop can be marked hidden, and Python 3.12 and later then
# ignore the .pth file that an editable install relies on.
exec "$PY" -m gelometer gui "$@"
