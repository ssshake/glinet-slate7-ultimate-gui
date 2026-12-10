#!/bin/sh
# Opens the desktop preview with the project wallpaper and the test
# "Custom Action" script button. Anything else is passed to preview.py:
#   sh tools/preview.sh
#   sh tools/preview.sh --page clients
#   sh tools/preview.sh --saver castaway

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

if command -v python3 >/dev/null 2>&1 && python3 -c "" >/dev/null 2>&1; then
	PY=python3
else
	PY=python
fi

exec "$PY" "$DIR/preview.py" \
	--wallpaper "$DIR/wallpaper.jpg" \
	--buttons "$DIR/preview-buttons.conf" \
	"$@"
