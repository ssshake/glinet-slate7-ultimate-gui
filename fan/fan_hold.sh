#!/bin/sh
# Keep the fan at the duty in /etc/dagganet-fan-pwm.
# gl_fan is stopped while this runs so it cannot overwrite that duty.
# One pass: fan_hold.sh once

PWM_FILE=/etc/dagganet-fan-pwm
ZONE=/sys/class/thermal/thermal_zone0

fan_ctl() {
	if [ -f /sys/class/thermal/cooling_device0/cur_state ]; then
		printf '%s\n' /sys/class/thermal/cooling_device0/cur_state
	elif [ -f /sys/class/hwmon/hwmon0/pwm1 ]; then
		printf '%s\n' /sys/class/hwmon/hwmon0/pwm1
	fi
}

apply() {
	pwm=$(cat "$PWM_FILE" 2>/dev/null)
	case "$pwm" in
	''|*[!0-9]*) return 0 ;;
	esac
	[ "$pwm" -le 255 ] || return 0
	ctl=$(fan_ctl)
	[ -n "$ctl" ] || return 0
	pidof gl_fan >/dev/null 2>&1 && /etc/init.d/gl_fan stop 2>/dev/null || true
	if pidof gl_fan >/dev/null 2>&1; then
		kill $(pidof gl_fan) 2>/dev/null || true
	fi
	if [ -f "$ZONE/policy" ]; then
		echo user_space > "$ZONE/policy" 2>/dev/null || true
	fi
	echo "$pwm" > "$ctl" 2>/dev/null || true
}

if [ "$1" = "once" ]; then
	apply
	exit 0
fi

PID_FILE=/var/run/dagganet-fanhold.pid
printf '%s\n' $$ > "$PID_FILE"
drop_pid() {
	pid=$(cat "$PID_FILE" 2>/dev/null || true)
	[ "$pid" = "$$" ] && rm -f "$PID_FILE"
}
# A trap that only cleans up swallows the signal and the loop carries on,
# which put the old duty back after STOCK. Exit on it instead. The sleep runs
# in the background so a stop does not wait for it to finish.
SLEEP=""
trap drop_pid EXIT
trap '[ -n "$SLEEP" ] && kill "$SLEEP" 2>/dev/null; exit 0' INT TERM

while true; do
	apply
	sleep 10 &
	SLEEP=$!
	wait "$SLEEP"
done
