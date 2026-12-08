#!/bin/sh

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
STRIP="$DIR/oldnet_strip.bin"
FB_DEV="/dev/fb0"
TOUCH_DEV="/dev/input/event0"
STOP_FLAG="/tmp/mq_stop_$$"
SPEED_US=35000

[ -f "$STRIP" ] || "$DIR/build.sh"

WATCHER_PID=""
cleanup() {
    [ -n "$WATCHER_PID" ] && kill "$WATCHER_PID" 2>/dev/null
    rm -f "$STOP_FLAG"
    /etc/init.d/gl_screen start
    exit 0
}
trap cleanup INT TERM EXIT

rm -f "$STOP_FLAG"

# Stop gl_screen and wait 1s so procd finishes terminating the UI daemon cleanly
/etc/init.d/gl_screen stop
sleep 1

# Background watcher: waits for 16 bytes from touchscreen, then creates STOP_FLAG
if [ -e "$TOUCH_DEV" ]; then
    (
        head -c 16 "$TOUCH_DEV" >/dev/null 2>&1
        usleep 200000 2>/dev/null
        touch "$STOP_FLAG"
    ) &
    WATCHER_PID=$!
fi

BYTES=$(wc -c < "$STRIP")
TOTAL=$(( (BYTES / 2) / 152 ))

OFFSET=$TOTAL
while [ ! -f "$STOP_FLAG" ]; do
    dd if="$STRIP" of="$FB_DEV" bs=152 skip=$OFFSET count=284 2>/dev/null
    OFFSET=$(( OFFSET - 2 ))
    [ $OFFSET -le 0 ] && OFFSET=$TOTAL
    usleep "$SPEED_US" 2>/dev/null
done
