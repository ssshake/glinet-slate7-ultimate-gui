cat << 'EOF' > /etc/init.d/custom_fan
#!/bin/sh /etc/rc.common

START=99
USE_PROCD=1

start_service() {
    /etc/init.d/gl_fan stop 2>/dev/null
    procd_open_instance
    procd_set_param command /usr/bin/custom_fan.sh
    procd_set_param respawn
    procd_close_instance
}
EOF
chmod +x /etc/init.d/custom_fan
/etc/init.d/gl_fan disable
/etc/init.d/custom_fan enable
/etc/init.d/custom_fan start

