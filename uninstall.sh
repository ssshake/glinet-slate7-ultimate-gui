#!/bin/sh
# Remove DaGGaNet and put the router back the way GL.iNet ships it.
# Run on the router:
#   sh /root/dagganet/uninstall.sh
# Add -y to skip the question.

say() {
	echo ""
	echo "$1"
}

# Everything that keeps running lives under lcd/ or fan/.
# A screen saver that is stopped can start the custom screen again on its
# way out, so this runs more than once.
stop_programs() {
	for pid in $(pgrep -f '/root/dagganet/lcd/' 2>/dev/null) $(pgrep -f '/root/dagganet/fan/' 2>/dev/null); do
		kill "$pid" 2>/dev/null
	done
	sleep 1
	# Anything that ignored the polite stop, like the fan hold loop from
	# older versions, is ended for good.
	for pid in $(pgrep -f '/root/dagganet/lcd/' 2>/dev/null) $(pgrep -f '/root/dagganet/fan/' 2>/dev/null); do
		kill -9 "$pid" 2>/dev/null
	done
}

echo "This removes DaGGaNet from the router:"
echo "  - the custom touch screen, screen savers and marquee"
echo "  - the fan override (the stock fan control comes back)"
echo "  - the DaGGaNet page in the LuCI web admin"
echo "  - all DaGGaNet settings"
echo "The side switch and the stock GL.iNet screen go back to normal."

if [ "$1" != "-y" ]; then
	echo ""
	printf "Continue? Type yes and press Enter: "
	read -r answer
	if [ "$answer" != "yes" ]; then
		echo "Nothing was changed."
		exit 0
	fi
fi

say "Stopping the custom screen, screen savers and marquee..."
stop_programs
stop_programs

say "Removing the screen saver, fan and brightness boot services..."
for service in dagganet-idle dagganet-fan dagganet-brightness; do
	if [ -f "/etc/init.d/$service" ]; then
		sh /etc/rc.common "/etc/init.d/$service" stop >/dev/null 2>&1
		sh /etc/rc.common "/etc/init.d/$service" disable >/dev/null 2>&1
		rm -f "/etc/init.d/$service"
	fi
done

say "Giving fan control back to the stock GL.iNet fan service..."
if [ -f /sys/class/thermal/thermal_zone0/policy ]; then
	echo step_wise > /sys/class/thermal/thermal_zone0/policy 2>/dev/null
fi
/etc/init.d/gl_fan enable >/dev/null 2>&1
/etc/init.d/gl_fan restart >/dev/null 2>&1

say "Unhooking the side switch..."
rm -f /etc/gl-switch.d/Custom_LCD_UI.sh
if [ "$(uci -q get switch-button.@main[0].func)" = "Custom_LCD_UI" ]; then
	uci delete switch-button.@main[0].func
	uci commit switch-button
	echo "The side switch now does nothing. Pick a new job for it in the"
	echo "GL.iNet admin panel under System -> Toggle Button Settings."
fi

say "Turning the stock GL.iNet screen back on, now and at every boot..."
stop_programs
/etc/init.d/gl_screen enable >/dev/null 2>&1
/etc/init.d/gl_screen restart >/dev/null 2>&1

say "Removing the DaGGaNet page from the LuCI web admin..."
rm -f /usr/share/luci/menu.d/luci-app-dagganet.json
rm -f /usr/share/rpcd/acl.d/luci-app-dagganet.json
rm -f /www/luci-static/resources/view/dagganet.js
rm -f /tmp/luci-indexcache
rm -rf /tmp/luci-modulecache
/etc/init.d/rpcd restart >/dev/null 2>&1

say "Deleting DaGGaNet settings and temporary files..."
rm -rf /etc/dagganet-* /var/run/dagganet-* /tmp/dagganet-* /tmp/lcd_last_touch

say "DaGGaNet is uninstalled."
echo "The program files are still in /root/dagganet, in case you want to"
echo "install again later. To delete them too, run:"
echo "  rm -rf /root/dagganet"
echo "If the DaGGaNet page still shows in LuCI, log out and log back in."
