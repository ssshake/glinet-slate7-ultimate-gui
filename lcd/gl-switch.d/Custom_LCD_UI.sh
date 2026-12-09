#!/bin/sh
# Side switch. "on" is the event screen. "off" is the stock gl_screen.
# The filename is the label in Toggle Button Settings. Spaces break the
# switch launcher, so the menu text stays Custom_LCD_UI.
# Installed to /etc/gl-switch.d/Custom_LCD_UI.sh by lcd/setup-ui.sh.

UI=/root/dagganet/lcd/ui.py
HANDOFF=/root/dagganet/lcd/handoff.py
PID=/var/run/dagganet-ui.pid
MODE=/var/run/dagganet-ui.mode
SHOWING=/var/run/dagganet-showing

stop_ui() {
	if [ -f "$PID" ]; then
		start-stop-daemon -K -p "$PID" >/dev/null 2>&1 || true
		rm -f "$PID"
	fi
	for p in $(pgrep -f '/root/dagganet/lcd/ui[.]py' || true); do
		kill "$p" 2>/dev/null || true
	done
	for p in $(pgrep -f '/root/dagganet/lcd/handoff[.]py' || true); do
		kill "$p" 2>/dev/null || true
	done
}

case "$1" in
	on)
		printf '%s\n' custom > "$MODE"
		# A running screensaver restores whichever mode is current when it ends.
		if [ -f "$SHOWING" ]; then
			exit 0
		fi
		stop_ui
		start-stop-daemon -S -b -m -p "$PID" -x python3 -- "$HANDOFF"
		;;
	off)
		printf '%s\n' stock > "$MODE"
		if [ -f "$SHOWING" ]; then
			exit 0
		fi
		stop_ui
		/etc/init.d/gl_screen start
		;;
	*)
		echo "usage: $0 on|off" >&2
		exit 1
		;;
esac
