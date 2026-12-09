#!/bin/sh
# Bind the side switch to the event screen on a stock GL.iNet firmware 4 router.
# Run on the router, from this repo copied to /root/dagganet:
#   sh /root/dagganet/lcd/setup-ui.sh
#
# Switch on (left): event screen. Switch off (right): stock gl_screen.
# gl_screen is disabled at boot. The firmware applies the switch position
# on startup, so a reboot matches the switch.

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
UI=/root/dagganet/lcd/ui.py
HOOK=/etc/gl-switch.d/Custom_LCD_UI.sh

if [ ! -f "$UI" ]; then
	echo "Copy this repo to /root/dagganet first. Missing $UI" >&2
	exit 1
fi
if [ "$DIR/ui.py" != "$UI" ]; then
	echo "Run sh /root/dagganet/lcd/setup-ui.sh" >&2
	exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
	echo "python3 is not installed" >&2
	exit 1
fi
if [ ! -d /etc/gl-switch.d ]; then
	echo "This firmware has no /etc/gl-switch.d." >&2
	echo "The side switch hook is not the one this script knows." >&2
	exit 1
fi
if [ ! -x /etc/init.d/gl_screen ]; then
	echo "missing /etc/init.d/gl_screen" >&2
	exit 1
fi

cp "$DIR/gl-switch.d/Custom_LCD_UI.sh" "$HOOK"
chmod 755 "$HOOK"
rm -f /etc/gl-switch.d/screen.sh "/etc/gl-switch.d/Custom LCD UI.sh"

if [ ! -f /etc/config/switch-button ]; then
	touch /etc/config/switch-button
fi
if ! uci -q get switch-button.@main[0] >/dev/null; then
	uci add switch-button main >/dev/null
fi
uci set switch-button.@main[0].func='Custom_LCD_UI'
uci commit switch-button

/etc/init.d/gl_screen disable

sh "$DIR/../install-services.sh"

echo "Side switch is bound to the event screen."
echo "On (left) shows the event screen. Off (right) shows the stock screen."
echo "gl_screen will not start by itself at boot."
echo "Flip the switch once so the screen matches it now."
