#!/bin/sh
# Keeps the backlight at the brightness set in the GL.iNet admin panel.
# gl_screen only applies that setting while it runs, so without this the
# custom screen, the marquee and the screen savers keep whatever level the
# panel had last.
# While gl_screen is up it owns the backlight, including its own screen
# lock and dimming, so this leaves it alone. It also undoes whatever level
# gl_screen left behind, such as a locked, dark screen.

CONF=/etc/config/gl_screen
BACKLIGHT=""
for dir in /sys/class/backlight/*; do
	[ -w "$dir/brightness" ] && BACKLIGHT=$dir && break
done
[ -n "$BACKLIGHT" ] || { echo "no backlight found" >&2; exit 1; }

read -r MAX < "$BACKLIGHT/max_brightness" || exit 1

wanted() {
	[ -f "$CONF" ] || return 1
	found=""
	while read -r kind name value; do
		[ "$kind" = option ] && [ "$name" = BRIGHTNESS ] && found=$value && break
	done < "$CONF"
	found=${found#\'}; found=${found%\'}
	found=${found#\"}; found=${found%\"}
	case $found in
		''|*[!0-9]*) return 1 ;;
	esac
	# Same rule as set_brightness in /etc/gl_screen/platform.sh: 1 to 9 go
	# straight to the panel, 10 is full brightness, anything else is ignored.
	[ "$found" -ge 1 ] && [ "$found" -le 10 ] || return 1
	level=$found
	[ "$level" -eq 10 ] && level=$MAX
	[ "$level" -gt "$MAX" ] && level=$MAX
	printf '%s' "$level"
}

# Only a saved change, a fresh start or gl_screen going away moves the
# backlight. The brightness slider in ui.py sets it live while a finger is
# down and saves on release, so enforcing the saved level would undo a drag.
applied=""
fresh=1
while true; do
	if pidof gl_screen >/dev/null 2>&1; then
		fresh=1
	else
		if level=$(wanted) && { [ "$fresh" = 1 ] || [ "$level" != "$applied" ]; }; then
			read -r now < "$BACKLIGHT/brightness"
			[ "$now" = "$level" ] || echo "$level" > "$BACKLIGHT/brightness"
			applied=$level
		fi
		fresh=0
	fi
	sleep 2
done
