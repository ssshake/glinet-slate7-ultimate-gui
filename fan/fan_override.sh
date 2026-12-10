#!/bin/sh
# fan_override.sh set PWM
# fan_override.sh stock
# The duty is stored in /etc/dagganet-fan-pwm.
# /etc/dagganet-fan.mode is "override" or "stock".
# When /etc/init.d/dagganet-fan is installed, that service keeps the
# override across a reboot and keeps gl_fan from starting.
DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PID=/var/run/dagganet-fanhold.pid
PWM_FILE=/etc/dagganet-fan-pwm
MODE_FILE=/etc/dagganet-fan.mode
ZONE=/sys/class/thermal/thermal_zone0
SERVICE=/etc/init.d/dagganet-fan

stop_hold() {
	if [ -f "$PID" ]; then
		start-stop-daemon -K -p "$PID" 2>/dev/null || true
		rm -f "$PID"
	fi
	if [ -f /var/run/dagganet-fangard.pid ]; then
		start-stop-daemon -K -p /var/run/dagganet-fangard.pid 2>/dev/null || true
		rm -f /var/run/dagganet-fangard.pid
	fi
	# Hold loops from older versions ignore TERM and lose their pid file.
	if pgrep -f '/root/dagganet/fan/fan_hold[.]sh' >/dev/null 2>&1; then
		sleep 1
		for p in $(pgrep -f '/root/dagganet/fan/fan_hold[.]sh' 2>/dev/null); do
			kill -9 "$p" 2>/dev/null || true
		done
	fi
}

# Same control fan_hold.sh writes the duty to.
fan_ctl() {
	if [ -f /sys/class/thermal/cooling_device0/cur_state ]; then
		printf '%s\n' /sys/class/thermal/cooling_device0/cur_state
	elif [ -f /sys/class/hwmon/hwmon0/pwm1 ]; then
		printf '%s\n' /sys/class/hwmon/hwmon0/pwm1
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
	printf '%s\n' override > "$MODE_FILE"
	/etc/init.d/custom_fan stop 2>/dev/null || true
	if [ -x "$SERVICE" ]; then
		/etc/init.d/gl_fan disable 2>/dev/null || true
		/etc/init.d/gl_fan stop 2>/dev/null || true
		"$SERVICE" stop >/dev/null 2>&1 || true
		stop_hold
		/bin/sh "$DIR/fan_hold.sh" once
		"$SERVICE" enable
		"$SERVICE" start
	else
		stop_hold
		/etc/init.d/gl_fan stop 2>/dev/null || true
		start-stop-daemon -S -b -m -p "$PID" -x /bin/sh -- "$DIR/fan_hold.sh" || exit 1
		/bin/sh "$DIR/fan_hold.sh" once
	fi
	;;
stock)
	printf '%s\n' stock > "$MODE_FILE"
	if [ -x "$SERVICE" ]; then
		"$SERVICE" stop >/dev/null 2>&1 || true
	fi
	stop_hold
	/etc/init.d/custom_fan stop 2>/dev/null || true
	# gl_fan only drives the fan once the CPU is hot, so without this the
	# override duty would keep running under stock control. Off is how the
	# stock setup starts at boot.
	ctl=$(fan_ctl)
	[ -n "$ctl" ] && echo 0 > "$ctl" 2>/dev/null
	if [ -f "$ZONE/policy" ]; then
		echo step_wise > "$ZONE/policy" 2>/dev/null || true
	fi
	/etc/init.d/gl_fan enable 2>/dev/null || true
	/etc/init.d/gl_fan start 2>/dev/null || /etc/init.d/gl_fan restart
	;;
*)
	echo "usage: fan_override.sh set PWM | stock"
	exit 1
	;;
esac
