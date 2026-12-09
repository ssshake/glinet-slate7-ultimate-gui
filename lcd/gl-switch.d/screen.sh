#!/bin/sh
# Side switch. "on" is the event screen. "off" is the stock gl_screen.
# Installed to /etc/gl-switch.d/screen.sh by lcd/setup-ui.sh.

UI=/root/dagganet/lcd/ui.py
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
}

case "$1" in
	on)
		stop_idle
		/etc/init.d/gl_screen stop
		# stop returns before the process has exited. It can still paint
		# one more frame after the event screen is up.
		i=0
		while pidof gl_screen >/dev/null 2>&1; do
			i=$((i + 1))
			[ "$i" -ge 20 ] && break
			sleep 1
		done
		sleep 1
		stop_ui
		start-stop-daemon -S -b -m -p "$PID" -x python3 -- "$UI" --switch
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
