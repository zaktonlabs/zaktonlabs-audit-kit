#!/bin/bash
# Double-click to open the Channel Audit window (Mac).
cd "$(dirname "$0")" || exit 1

# Find a Python that has a working window toolkit (tkinter).
# Order: python.org installs, then whatever "python3" is, then the Mac's built-in one.
for PY in /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
          /Library/Frameworks/Python.framework/Versions/3.*/bin/python3 \
          "$(command -v python3)" /usr/bin/python3; do
  if [ -x "$PY" ] && "$PY" -c "import tkinter" >/dev/null 2>&1; then
    exec "$PY" kit/launcher.py
  fi
done

echo "Couldn't find Python with tkinter."
echo "Install Python from https://www.python.org/downloads/ (it includes tkinter), then double-click this file again."
read -r -p "Press Return to close."
