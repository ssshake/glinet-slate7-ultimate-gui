#!/bin/sh
set -e

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

mkdir -p /usr/share/luci/menu.d /usr/share/rpcd/acl.d /www/luci-static/resources/view

cp -a "$DIR/usr/." /usr/
cp -a "$DIR/www/." /www/

rm -f \
	/usr/share/luci/menu.d/luci-app-oldnet.json \
	/usr/share/rpcd/acl.d/luci-app-oldnet.json \
	/www/luci-static/resources/view/oldnet.js \
	/tmp/luci-indexcache
rm -rf /tmp/luci-modulecache

/etc/init.d/rpcd restart

sh "$DIR/../install-services.sh"

echo "Dagganet is installed. Log out of LuCI and log back in, then open Services -> Dagganet."
