#!/bin/sh
# fan_override.sh set PWM
# fan_override.sh stock
DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PID=/var/run/dagganet-fanhold.pid
PWM_FILE=/etc/dagganet-fan-pwm
ZONE=/sys/class/thermal/thermal_zone0

stop_hold() {
	if [ -f "$PID" ]; then
		start-stop-daemon -K -p "$PID" 2>/dev/null || true
		rm -f "$PID"
	fi
	if [ -f /var/run/dagganet-fangard.pid ]; then
		start-stop-daemon -K -p /var/run/dagganet-fangard.pid 2>/dev/null || true
		rm -f /var/run/dagganet-fangard.pid
	fi
}

case "$1" in
set)
	pwm=$2
	case "$pwm" in
	''|*[!0-9]*) echo "PWM must be 0-255"; exit 2 ;;
	esac
	[ "$pwm" -le 255 ] || { echo "PWM must be 0-255"; exit 2; }
	printf '%s\n' "$pwm" > "$PWM_FILE"
	/etc/init.d/custom_fan stop 2>/dev/null || true
	stop_hold
	/etc/init.d/gl_fan stop 2>/dev/null || true
	start-stop-daemon -S -b -m -p "$PID" -x /bin/sh -- "$DIR/fan_hold.sh" || exit 1
	/bin/sh "$DIR/fan_hold.sh" once
	;;
stock)
	stop_hold
	/etc/init.d/custom_fan stop 2>/dev/null || true
	if [ -f "$ZONE/policy" ]; then
		echo step_wise > "$ZONE/policy" 2>/dev/null || true
	fi
	/etc/init.d/gl_fan start 2>/dev/null || /etc/init.d/gl_fan restart
	;;
*)
	echo "usage: fan_override.sh set PWM | stock"
	exit 1
	;;
esac
