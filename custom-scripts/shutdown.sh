#!/bin/sh
# Custom screen button.
#
# Drop scripts in this folder, then enable a button for one in the web UI.
# The screen runs the file with /bin/sh. It does not need to be executable.
#
# One-shot: no arguments.
# Toggle: one argument, either "on" or "off".
#
# Exit 0 when it worked. Exit 1 when it failed.
# The button shows OK or FAILED. A script that does not care can exit 0.
#
# This example accepts either form and succeeds.

case "$1" in
""|on|off)
	poweroff >/dev/null 2>&1 &
	exit 0
	;;
*)
	exit 1
	;;
esac
