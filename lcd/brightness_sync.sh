#!/bin/sh
# Keeps the backlight at the brightness set in the GL.iNet admin panel.
# gl_screen only applies that setting while it runs, so without this the
# custom screen, the marquee and the screen savers keep whatever level the
# panel had last.
# While gl_screen is up it owns the backlight, including its own screen
# lock and dimming, so this leaves it alone.

CONF=/etc/config/gl_screen
BACKLIGHT=""
for dir in /sys/class/backlight/*; do
	[ -w "$dir/brightness" ] && BACKLIGHT=$dir && break
done
[ -n "$BACKLIGHT" ] || { echo "no backlight found" >&2; exit 1; }

read -r MAX < "$BACKLIGHT/max_brightness" || exit 1
# The admin panel saves 0 to 10.
SCALE=10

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
	level=$(( (found * MAX + SCALE / 2) / SCALE ))
	# Level 0 turns the panel off, which looks broken rather than dim.
	[ "$level" -lt 1 ] && level=1
	[ "$level" -gt "$MAX" ] && level=$MAX
	printf '%s' "$level"
}

while true; do
	if ! pidof gl_screen >/dev/null 2>&1; then
		level=$(wanted) && {
			read -r now < "$BACKLIGHT/brightness"
			[ "$now" = "$level" ] || echo "$level" > "$BACKLIGHT/brightness"
		}
	fi
	sleep 2
done
