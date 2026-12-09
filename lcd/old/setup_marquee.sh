#!/bin/sh
set -e

cat << 'EOF' > /etc/init.d/lcd_marquee
#!/bin/sh /etc/rc.common

START=99
USE_PROCD=1

start_service() {
    procd_open_instance
    procd_set_param command /root/dagganet/lcd/idle_daemon.sh
    procd_set_param respawn
    procd_close_instance
}
EOF

chmod +x /etc/init.d/lcd_marquee
/etc/init.d/lcd_marquee enable
/etc/init.d/lcd_marquee start

