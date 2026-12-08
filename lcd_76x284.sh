#!/bin/sh
/etc/init.d/gl_screen stop

W=76
H=284
BYTES=2

# Clear screen to black (exact 43,168 bytes)
dd if=/dev/zero of=/dev/fb0 bs=43168 count=1 2>/dev/null

# Helper to draw a rectangle with a 2-byte RGB565 hex color (e.g. \377\377 for white)
draw_rect() {
    X=$1; Y=$2; RW=$3; RH=$4; C1=$5; C2=$6
    LINE=$(awk -v n=$RW -v c1="$C1" -v c2="$C2" 'BEGIN{for(i=0;i<n;i++) printf "%c%c", c1, c2}')
    r=0
    while [ $r -lt $RH ]; do
        OFFSET=$(( ((Y + r) * W + X) * BYTES ))
        printf "%s" "$LINE" | dd of=/dev/fb0 bs=1 seek=$OFFSET conv=notrunc 2>/dev/null
        r=$((r + 1))
    done
}

# 1. Draw Red, Green, Blue color test bars (RGB565 little-endian)
draw_rect 0 0   76 90 0x00 0xF8   # Red
draw_rect 0 95  76 90 0xE0 0x07   # Green
draw_rect 0 190 76 94 0x1F 0x00   # Blue
sleep 2

# Clear to black
dd if=/dev/zero of=/dev/fb0 bs=43168 count=1 2>/dev/null

# 2. Draw "HI!" sideways so it reads horizontally on the wide screen
# "H" (top/left area)
draw_rect 15 30 46 10 0xFF 0xFF   # H left vertical
draw_rect 33 40 10 20 0xFF 0xFF   # H crossbar
draw_rect 15 60 46 10 0xFF 0xFF   # H right vertical

# "I" (middle)
draw_rect 15 95 46 10 0xFF 0xFF   # I bar

# "!" (bottom/right area)
draw_rect 30 130 31 10 0xFF 0xFF  # ! top stroke
draw_rect 15 130 10 10 0xFF 0xFF  # ! dot

sleep 5
/etc/init.d/gl_screen start
