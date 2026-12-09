#!/bin/sh
# Install the screensaver and fan override as boot services.
# Run on the router after this repo is at /root/dagganet:
#   sh /root/dagganet/install-services.sh
# setup-ui.sh and luci/install.sh call this too.

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

if [ ! -f "$ROOT/lcd/idle_daemon.sh" ] || [ ! -f "$ROOT/fan/fan_hold.sh" ]; then
	echo "Copy this repo to /root/dagganet first." >&2
	exit 1
fi

install_one() {
	name=$1
	src=$2
	cp "$src" "/etc/init.d/$name"
	chmod 755 "/etc/init.d/$name"
}

install_one dagganet-idle "$ROOT/lcd/init.d/dagganet-idle"
install_one dagganet-fan "$ROOT/fan/init.d/dagganet-fan"

# A screensaver that was started from the web page has no boot link.
# Hand it to the service when the saved config says it is on.
if [ -f /var/run/dagganet-idle.pid ]; then
	start-stop-daemon -K -p /var/run/dagganet-idle.pid >/dev/null 2>&1 || true
	rm -f /var/run/dagganet-idle.pid
fi
/etc/init.d/dagganet-idle enable
idle=$(sed -n 's/^enabled=//p' /etc/dagganet-idle.conf 2>/dev/null | head -n 1 | tr -d '\r" ')
if [ "$idle" = 1 ]; then
	/etc/init.d/dagganet-idle restart
else
	/etc/init.d/dagganet-idle stop >/dev/null 2>&1 || true
fi

# The hold process is the sign that an override is active. The duty file
# also remains after a return to stock, so it is not the signal.
if [ -f /var/run/dagganet-fanhold.pid ] && kill -0 "$(cat /var/run/dagganet-fanhold.pid)" 2>/dev/null; then
	printf '%s\n' override > /etc/dagganet-fan.mode
fi
/etc/init.d/dagganet-fan enable
mode=$(tr -d ' \r\n' < /etc/dagganet-fan.mode 2>/dev/null || true)
if [ "$mode" = override ]; then
	/etc/init.d/gl_fan disable 2>/dev/null || true
	/etc/init.d/gl_fan stop 2>/dev/null || true
	/etc/init.d/dagganet-fan restart
else
	/etc/init.d/dagganet-fan stop >/dev/null 2>&1 || true
fi

echo "Screensaver and fan override are boot services."
echo "Each one starts on boot only while that feature is turned on."
