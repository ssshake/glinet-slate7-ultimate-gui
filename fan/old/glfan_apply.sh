#!/bin/sh
# glfan_apply.sh TEMP INTEG DIFF
# glfan_apply.sh restore
DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
BAK=/etc/dagganet-glfan.bak

case "$1" in
restore)
	[ -s "$BAK" ] || { echo "No saved fan settings"; exit 1; }
	temperature=
	integration=
	differential=
	. "$BAK"
	;;
*)
	temperature=$1
	integration=$2
	differential=$3
	case "$temperature" in ''|*[!0-9]*) echo bad temperature; exit 2 ;; esac
	case "$integration" in ''|*[!0-9]*) echo bad integration; exit 2 ;; esac
	case "$differential" in ''|*[!0-9]*) echo bad differential; exit 2 ;; esac
	if [ ! -s "$BAK" ]; then
		{
			echo "temperature=$(uci -q get glfan.@globals[0].temperature)"
			echo "integration=$(uci -q get glfan.@globals[0].integration)"
			echo "differential=$(uci -q get glfan.@globals[0].differential)"
		} > "$BAK"
	fi
	;;
esac

uci set "glfan.@globals[0].temperature=$temperature"
uci set "glfan.@globals[0].integration=$integration"
uci set "glfan.@globals[0].differential=$differential"
uci commit glfan
[ "$1" = "restore" ] && rm -f "$BAK"

/etc/init.d/custom_fan stop 2>/dev/null || true
/bin/sh "$DIR/glfan_guard.sh" once

if ! start-stop-daemon -K -t -p /var/run/dagganet-fangard.pid 2>/dev/null; then
	start-stop-daemon -S -b -m -p /var/run/dagganet-fangard.pid -x /bin/sh -- "$DIR/glfan_guard.sh"
fi
