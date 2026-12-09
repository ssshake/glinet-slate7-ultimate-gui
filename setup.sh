#!/bin/sh
# Fresh install on the router. Copy this repo to /root/dagganet, then:
#   sh /root/dagganet/setup.sh
#
# This runs the web UI installer and the screen setup.
# Both of those install the screensaver and fan boot services.

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

if [ "$DIR" != /root/dagganet ]; then
	echo "Copy this repo to /root/dagganet and run sh /root/dagganet/setup.sh" >&2
	exit 1
fi

sh "$DIR/luci/install.sh"
sh "$DIR/lcd/setup-ui.sh"

echo "Setup finished."
echo "Log out of LuCI and log back in, then open Services -> Dagganet."
echo "Flip the side switch once so the screen matches it."
