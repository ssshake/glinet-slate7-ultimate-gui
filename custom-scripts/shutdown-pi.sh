#!/bin/sh
# One-shot button. Shuts down the Pi at 10.0.4.2.
# Exit 0 when the shutdown was accepted. Exit 1 when it was not.
# In the web UI, enable this script on a screen button and turn on
# Ask before running.

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec /bin/sh "$DIR/../pi/shutdown.sh"
