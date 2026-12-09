#!/bin/sh
# Side switch. "on" is the event screen. "off" is the stock gl_screen.
# The filename is the label in Toggle Button Settings. Spaces break the
# switch launcher, so the menu text stays Custom_LCD_UI.
# Installed to /etc/gl-switch.d/Custom_LCD_UI.sh by lcd/setup-ui.sh.

UI=/root/dagganet/lcd/ui.py
HANDOFF=/root/dagganet/lcd/handoff.py
PID=/var/run/dagganet-ui.pid

stop_idle() {
	if [ -f /var/run/dagganet-idle.pid ]; then
		start-stop-daemon -K -p /var/run/dagganet-idle.pid >/dev/null 2>&1 || true
		rm -f /var/run/dagganet-idle.pid
	fi
	for p in $(pgrep -f '/root/dagganet/lcd/idle_daemon[.]sh' || true); do
		kill "$p" 2>/dev/null || true
	done
}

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
		stop_idle
		stop_ui
		start-stop-daemon -S -b -m -p "$PID" -x python3 -- "$HANDOFF"
		;;
	off)
		stop_idle
		stop_ui
		/etc/init.d/gl_screen start
		;;
	*)
		echo "usage: $0 on|off" >&2
		exit 1
		;;
esac
