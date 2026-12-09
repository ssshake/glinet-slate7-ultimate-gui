#!/bin/sh

STRIP="/root/dagganet/lcd/oldnet_strip.bin"

if [ ! -f "$STRIP" ]; then
    echo "Error: $STRIP not found!"
    exit 1
fi

cleanup() {
    echo ""
    echo "Stopping marquee and restoring GL screen..."
    /etc/init.d/gl_screen start
    exit 0
}
trap cleanup INT TERM

/etc/init.d/gl_screen stop

# Automatically calculate total slices from half the doubled strip file size
BYTES=$(wc -c < "$STRIP")
TOTAL=$(( (BYTES / 2) / 152 ))

OFFSET=$TOTAL
while true; do
    dd if="$STRIP" of=/dev/fb0 bs=152 skip=$OFFSET count=284 2>/dev/null
    OFFSET=$(( OFFSET - 2 ))
    if [ $OFFSET -le 0 ]; then
        OFFSET=$TOTAL
    fi
    usleep 35000 2>/dev/null
done
