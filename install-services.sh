#!/bin/sh
# Install the screensaver, fan override and brightness sync as boot services.
# Run on the router after this repo is at /root/dagganet:
#   sh /root/dagganet/install-services.sh
# setup-ui.sh and luci/install.sh call this too.

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

if [ ! -f "$ROOT/lcd/idle_daemon.sh" ] || [ ! -f "$ROOT/fan/fan_hold.sh" ]; then
	echo "Copy this repo to /root/dagganet first." >&2
	exit 1
fi

fail() {
	echo "$1" >&2
	exit 1
}

install_one() {
	name=$1
	src=$2
	[ -f "$src" ] || fail "Missing $src"
	# A CR on the first line makes the router look for an interpreter that
	# does not exist, and the only message is "not found".
	tr -d '\r' < "$src" > "/etc/init.d/$name" || fail "Could not install $name"
	chmod 755 "/etc/init.d/$name"
	sh /etc/rc.common "/etc/init.d/$name" enable || fail "Could not enable $name"
}

install_one dagganet-idle "$ROOT/lcd/init.d/dagganet-idle"
install_one dagganet-fan "$ROOT/fan/init.d/dagganet-fan"
install_one dagganet-brightness "$ROOT/lcd/init.d/dagganet-brightness"

sh /etc/rc.common /etc/init.d/dagganet-brightness restart || fail "Brightness sync did not start"
echo "The custom screen follows the brightness set in the GL.iNet admin panel."

# A screensaver that was started from the web page has no boot link.
# Hand it to the service when the saved config says it is on.
if [ -f /var/run/dagganet-idle.pid ]; then
	start-stop-daemon -K -p /var/run/dagganet-idle.pid >/dev/null 2>&1 || true
	rm -f /var/run/dagganet-idle.pid
fi
idle=$(sed -n 's/^enabled=//p' /etc/dagganet-idle.conf 2>/dev/null | head -n 1 | tr -d '\r" ')
if [ "$idle" = 1 ]; then
	sh /etc/rc.common /etc/init.d/dagganet-idle restart || fail "Screensaver service did not start"
	echo "Screensaver will start on boot."
else
	sh /etc/rc.common /etc/init.d/dagganet-idle stop >/dev/null 2>&1 || true
	echo "Screensaver service is installed. It stays off until you turn it on."
fi

# The hold process is the sign that an override is active. The duty file
# also remains after a return to stock, so it is not the signal.
if [ -f /var/run/dagganet-fanhold.pid ] && kill -0 "$(cat /var/run/dagganet-fanhold.pid)" 2>/dev/null; then
	printf '%s\n' override > /etc/dagganet-fan.mode
fi
mode=$(tr -d ' \r\n' < /etc/dagganet-fan.mode 2>/dev/null || true)
if [ "$mode" = override ]; then
	sh /etc/rc.common /etc/init.d/dagganet-fan restart || fail "Fan override did not start"
	echo "Fan override will start on boot."
else
	sh /etc/rc.common /etc/init.d/dagganet-fan stop >/dev/null 2>&1 || true
	echo "Fan service is installed. Set a speed once and it will stay across a reboot."
fi
