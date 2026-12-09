#!/bin/sh
# Hold the fan off while the CPU is below glfan's temperature setting.
# gl_fan only runs once the CPU is at least that hot.
# One pass: glfan_guard.sh once

fan_off() {
	zone="$1"
	if [ -n "$zone" ] && [ -f "$zone/policy" ]; then
		echo user_space > "$zone/policy" 2>/dev/null || true
	fi
	for d in /sys/class/hwmon/hwmon*; do
		[ -f "$d/name" ] || continue
		name=$(cat "$d/name" 2>/dev/null)
		echo "$name" | grep -q -i fan || continue
		[ -f "$d/pwm1_enable" ] && echo 1 > "$d/pwm1_enable" 2>/dev/null || true
		[ -f "$d/pwm1" ] && echo 0 > "$d/pwm1" 2>/dev/null || true
	done
	for c in /sys/class/thermal/cooling_device*; do
		[ -f "$c/type" ] || continue
		type=$(cat "$c/type" 2>/dev/null)
		echo "$type" | grep -q -i fan || continue
		echo 0 > "$c/cur_state" 2>/dev/null || true
	done
}

enforce() {
	setp=$(uci -q get glfan.@globals[0].temperature)
	case "$setp" in
	''|*[!0-9]*) return 0 ;;
	esac
	sysfs=$(uci -q get glfan.@globals[0].sysfs)
	[ -n "$sysfs" ] && [ -f "$sysfs" ] || sysfs=/sys/class/thermal/thermal_zone0/temp
	[ -f "$sysfs" ] || return 0
	div=$(uci -q get glfan.@globals[0].div)
	case "$div" in
	''|*[!0-9]*) div=1000 ;;
	esac
	raw=$(cat "$sysfs" 2>/dev/null) || return 0
	temp=$((raw / div))
	zone=${sysfs%/temp}
	if [ "$temp" -lt "$setp" ]; then
		/etc/init.d/custom_fan stop 2>/dev/null || true
		pidof gl_fan >/dev/null 2>&1 && /etc/init.d/gl_fan stop 2>/dev/null || true
		fan_off "$zone"
	else
		/etc/init.d/custom_fan stop 2>/dev/null || true
		pidof gl_fan >/dev/null 2>&1 || /etc/init.d/gl_fan start 2>/dev/null || true
	fi
}

if [ "$1" = "once" ]; then
	enforce
	exit 0
fi

while true; do
	enforce
	sleep 5
done
