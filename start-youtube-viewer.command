#!/usr/bin/env bash
# macOS / Linux launcher. Double-click this file in Finder, or run it from a terminal.
set -u

cd "$(dirname "$0")" || exit 1

URL="http://127.0.0.1:8765/youtube-local-viewer.html"

PYTHON=""
if command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON=python
fi

if [ -z "$PYTHON" ]; then
  echo "Python 3 is required. Install it from python.org or with 'brew install python', then run this again."
  exit 1
fi

if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
  echo "Python 3.8 or newer is required. Current command: $PYTHON"
  exit 1
fi

echo "Starting the local server with $PYTHON ..."
"$PYTHON" -u yt_server.py &
SERVER_PID=$!

cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

sleep 2
if ! kill -0 "$SERVER_PID" 2>/dev/null; then
  echo "The server did not start. Check whether port 8765 is already in use."
  exit 1
fi

if command -v open >/dev/null 2>&1; then
  open "$URL"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$URL"
else
  echo "Open this URL manually: $URL"
fi

echo "Viewer: $URL"
echo "Press Ctrl+C in this window to stop the server."
wait "$SERVER_PID"
