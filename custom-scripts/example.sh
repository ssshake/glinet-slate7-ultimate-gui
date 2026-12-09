#!/bin/sh
# Example script for the custom screen button.
#
# Drop scripts in this folder, then pick one for the button in the web UI
# (Services -> DaGGaNet -> Script button). The screen runs the file with
# /bin/sh, so it does not need to be executable.
#
# The button kind you choose in the web UI decides how this is called:
#   One-shot:  example.sh         no arguments, runs once per tap
#   Toggle:    example.sh on      when the button is switched on
#              example.sh off     when the button is switched off
#
# Exit 0 when it worked and exit 1 when it failed.
#   One-shot: 0 shows OK on the button, 1 shows FAILED.
#   Toggle:   0 flips the label between On and Off, 1 shows FAILED and
#             leaves the state as it was.
# The screen waits up to 30 seconds, then counts the run as failed.
#
# Copy this file, keep the case below for the kind you use, and replace the
# echo lines with the real work.

case "$1" in
"")
	# One-shot: do one thing, such as reboot a device or send a message.
	echo "one-shot: running the action"
	exit 0
	;;
on)
	# Toggle on: start or enable something, such as a VPN or a guest network.
	echo "toggle: turning on"
	exit 0
	;;
off)
	# Toggle off: undo whatever "on" did.
	echo "toggle: turning off"
	exit 0
	;;
*)
	echo "usage: $0 [on|off]" >&2
	echo "  no argument  one-shot button" >&2
	echo "  on | off     toggle button" >&2
	exit 1
	;;
esac
