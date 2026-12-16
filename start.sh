#!/usr/bin/env bash
# DS GameZone — by iceroot404
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed: https://www.python.org/downloads/"
  exit 1
fi

echo "Installing / updating dependencies..."
python3 -m pip install -q --disable-pip-version-check -r requirements.txt

# Window (GUI) version; "./start.sh --console" or no tkinter -> console wizard
if [ "$1" != "--console" ] && python3 -c "import tkinter" >/dev/null 2>&1 && { [ -n "$DISPLAY" ] || [ -n "$WAYLAND_DISPLAY" ] || [ "$(uname)" = "Darwin" ]; }; then
  python3 gui.py
else
  python3 bot.py
fi
