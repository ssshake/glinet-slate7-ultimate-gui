#!/bin/sh

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
TOUCH_DEV="/dev/input/event0"
IDLE_TIMEOUT=60   # Seconds of inactivity before marquee starts
LAST_TOUCH_FILE="/tmp/lcd_last_touch"

# Background loop: updates timestamp whenever the screen is touched
touch_monitor() {
    while true; do
        if [ -e "$TOUCH_DEV" ]; then
            head -c 16 "$TOUCH_DEV" >/dev/null 2>&1
            date +%s > "$LAST_TOUCH_FILE"
            # Brief debounce so one tap doesn't spin the loop
            sleep 1
        else
            sleep 5
        fi
    done
}

cleanup() {
    [ -n "$MON_PID" ] && kill "$MON_PID" 2>/dev/null
    rm -f "$LAST_TOUCH_FILE"
    exit 0
}
trap cleanup INT TERM EXIT

date +%s > "$LAST_TOUCH_FILE"
touch_monitor &
MON_PID=$!

while true; do
    sleep 2
    NOW=$(date +%s)
    LAST=$(cat "$LAST_TOUCH_FILE" 2>/dev/null || echo "$NOW")
    DIFF=$(( NOW - LAST ))

    if [ "$DIFF" -ge "$IDLE_TIMEOUT" ]; then
        # Pause touch monitor so play.sh has exclusive access to /dev/input/event0
        kill "$MON_PID" 2>/dev/null
        wait "$MON_PID" 2>/dev/null

        # Run marquee (blocks until user taps screen to exit)
        "$DIR/play.sh"

        # Reset timer and resume monitoring once user taps out of marquee
        date +%s > "$LAST_TOUCH_FILE"
        touch_monitor &
        MON_PID=$!
    fi
done
