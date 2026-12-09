#!/bin/sh

cleanup() {
    echo ""
    echo "Stopping marquee and restoring GL screen..."
    rm -rf /tmp/mq_slices
    /etc/init.d/gl_screen start
    exit 0
}
trap cleanup INT TERM

/etc/init.d/gl_screen stop
rm -rf /tmp/mq_slices && mkdir -p /tmp/mq_slices

# Pre-make solid 76-pixel (152-byte) color rows
dd if=/dev/zero bs=152 count=1 2>/dev/null > /tmp/mq_slices/BLK
printf "$(printf '\\xff\\x07%.0s' $(seq 1 76))" > /tmp/mq_slices/CYN
printf "$(printf '\\x1f\\xf8%.0s' $(seq 1 76))" > /tmp/mq_slices/MAG
printf "$(printf '\\xe0\\x07%.0s' $(seq 1 76))" > /tmp/mq_slices/GRN
printf "$(printf '\\xe0\\xff%.0s' $(seq 1 76))" > /tmp/mq_slices/YEL

# Helper: build one 152-byte vertical column slice (upright orientation: 1 -> 7)
make_col() {
    OUT="/tmp/mq_slices/$1"
    COL="/tmp/mq_slices/$2"
    BITS="$3"
    dd if=/tmp/mq_slices/BLK bs=20 count=1 2>/dev/null > "$OUT"
    for i in 1 2 3 4 5 6 7; do
        B=$(echo "$BITS" | cut -c$i)
        if [ "$B" = "1" ]; then
            dd if="$COL" bs=16 count=1 2>/dev/null >> "$OUT"
        else
            dd if=/tmp/mq_slices/BLK bs=16 count=1 2>/dev/null >> "$OUT"
        fi
    done
    dd if=/tmp/mq_slices/BLK bs=20 count=1 2>/dev/null >> "$OUT"
}

echo "Building upright letter bitmaps..."
IDX=0
add_slice() {
    for s in 1 2 3 4 5 6; do
        cp "/tmp/mq_slices/$1" "/tmp/mq_slices/f_$(printf '%04d' $IDX)"
        IDX=$((IDX + 1))
    done
}

add_letter() {
    C="$1"; shift
    for COL_BITS in "$@"; do
        make_col "tmp_col" "$C" "$COL_BITS"
        add_slice "tmp_col"
    done
    add_slice "BLK"
}

# Build "THEOLDNET.COM"
add_letter CYN "1000000" "1000000" "1111111" "1000000" "1000000"   # T
add_letter CYN "1111111" "0001000" "0001000" "0001000" "1111111"   # H
add_letter CYN "1111111" "1001001" "1001001" "1001001" "1000001"   # E

add_letter MAG "0111110" "1000001" "1000001" "1000001" "0111110"   # O
add_letter MAG "1111111" "0000001" "0000001" "0000001" "0000001"   # L
add_letter MAG "1111111" "1000001" "1000001" "1000001" "0111110"   # D

add_letter GRN "1111111" "0100000" "0010000" "0001000" "1111111"   # N
add_letter GRN "1111111" "1001001" "1001001" "1001001" "1000001"   # E
add_letter GRN "1000000" "1000000" "1111111" "1000000" "1000000"   # T

add_letter YEL "0000000" "0000011" "0000011" "0000000"             # .
add_letter YEL "0111110" "1000001" "1000001" "1000001" "0100010"   # C
add_letter YEL "0111110" "1000001" "1000001" "1000001" "0111110"   # O
add_letter YEL "1111111" "0100000" "0010000" "0100000" "1111111"   # M

# Add trailing blank padding before wrap-around
for g in $(seq 1 48); do
    cp /tmp/mq_slices/BLK "/tmp/mq_slices/f_$(printf '%04d' $IDX)"
    IDX=$((IDX + 1))
done

TOTAL=$IDX
echo "Ready! Scrolling THEOLDNET.COM smoothly... Press Ctrl+C to stop."

# Reverse slice order so text scrolls naturally left-to-right across the rotated framebuffer
ls -r /tmp/mq_slices/f_* | xargs cat > /tmp/mq_slices/strip_once
cat /tmp/mq_slices/strip_once /tmp/mq_slices/strip_once > /tmp/mq_slices/strip_loop

OFFSET=$TOTAL
while true; do
    dd if=/tmp/mq_slices/strip_loop of=/dev/fb0 bs=152 skip=$OFFSET count=284 2>/dev/null
    OFFSET=$(( OFFSET - 2 ))
    if [ $OFFSET -le 0 ]; then
        OFFSET=$TOTAL
    fi
    usleep 35000 2>/dev/null
done
