#!/bin/sh
# One owner for the panel. Demos, the marquee, and the idle daemon call this.
# The first acquire stops whichever UI is up and waits until it is really gone
# before returning, so nothing else is still reading touch.
# The last release starts that UI again. A switch flip during the show updates
# /var/run/dagganet-ui.mode, and release follows that.
#   sh /root/dagganet/lcd/screen_hold.sh acquire
#   sh /root/dagganet/lcd/screen_hold.sh release TOKEN

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
HOLD=/var/run/dagganet-hold
MODE=/var/run/dagganet-ui.mode
SHOWING=/var/run/dagganet-showing
UI_PID=/var/run/dagganet-ui.pid
UI=/root/dagganet/lcd/ui.py
LOCK="$HOLD/lock"

mkdir -p "$HOLD/tokens"

lock() {
	n=0
	while ! mkdir "$LOCK" 2>/dev/null; do
		n=$((n + 1))
		[ "$n" -gt 40 ] && exit 1
		sleep 1
	done
}

unlock() {
	rmdir "$LOCK" 2>/dev/null || true
}

ui_running() {
	pgrep -f '/root/dagganet/lcd/ui[.]py' >/dev/null && return 0
	pgrep -f '/root/dagganet/lcd/handoff[.]py' >/dev/null && return 0
	return 1
}

gl_screen_alive() {
	# init status can say inactive while this process is still drawing.
	pidof gl_screen >/dev/null 2>&1
}

real_gl_pids() {
	# pidof also matches /etc/init.d/gl_screen while that script is running.
	# Only the real binary should be killed.
	for p in $(pidof gl_screen 2>/dev/null); do
		exe=$(readlink "/proc/$p/exe" 2>/dev/null || true)
		case "$exe" in
			*/gl_screen) printf '%s\n' "$p" ;;
		esac
	done
}

stop_gl_screen() {
	# A plain kill is a crash: procd starts a new gl_screen. Stop the
	# service first so it will not respawn, then kill anything the switch
	# toast starts again when "toggle button on" goes away.
	clear=0
	i=0
	while [ "$i" -lt 10 ]; do
		/etc/init.d/gl_screen stop >/dev/null 2>&1 || true
		for p in $(real_gl_pids); do
			kill -9 "$p" 2>/dev/null || true
		done
		if [ -z "$(real_gl_pids)" ]; then
			clear=$((clear + 1))
			[ "$clear" -ge 2 ] && return 0
		else
			clear=0
		fi
		i=$((i + 1))
		sleep 1
	done
	return 0
}

note_live_ui() {
	if ui_running; then
		printf '%s\n' custom > "$MODE"
		return
	fi
	if gl_screen_alive; then
		printf '%s\n' stock > "$MODE"
	fi
}

stop_custom_ui() {
	if [ -f "$UI_PID" ]; then
		start-stop-daemon -K -p "$UI_PID" >/dev/null 2>&1 || true
		rm -f "$UI_PID"
	fi
	for p in $(pgrep -f '/root/dagganet/lcd/ui[.]py' || true); do
		kill "$p" 2>/dev/null || true
	done
	for p in $(pgrep -f '/root/dagganet/lcd/handoff[.]py' || true); do
		kill "$p" 2>/dev/null || true
	done
}

wait_until_clear() {
	# Redraws a short label while gl_screen is still painting over the panel.
	python3 - "$DIR" << 'PY'
import os
import subprocess
import sys
import time

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, os.path.join(sys.argv[1], "demos"))
import fbutil
import ui

LABEL = "LOADING..."
BAND = (20, 0, 30)
INK = (255, 230, 0)


def running(cmd):
    try:
        return subprocess.call(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) == 0
    except OSError:
        return False


def still_up():
    if running(["pidof", "gl_screen"]):
        return True
    if running(["pgrep", "-f", "/root/dagganet/lcd/ui[.]py"]):
        return True
    if running(["pgrep", "-f", "/root/dagganet/lcd/handoff[.]py"]):
        return True
    return False


def paint(fd):
    scale = 2
    tw = ui.text_width(LABEL, scale)
    th = 7 * scale
    pad = 6
    bw = tw + pad * 2
    bh = th + pad * 2
    x = max(0, (ui.W - bw) // 2)
    y = max(0, (ui.H - bh) // 2)
    buf = bytearray(fbutil.FB_BYTES)
    ui.fill(buf, x, y, bw, bh, BAND)
    ui.blit(buf, LABEL, x + pad, y + pad, INK, scale)
    span = bh << 1
    x1 = min(ui.W, x + bw)
    for xx in range(x, x1):
        off = fbutil.COL_OFF[xx] + (y << 1)
        os.lseek(fd, off, os.SEEK_SET)
        os.write(fd, buf[off:off + span])


if not still_up():
    raise SystemExit(0)

fd = os.open(fbutil.FB_DEV, os.O_RDWR)
deadline = time.monotonic() + 20
try:
    while time.monotonic() < deadline:
        paint(fd)
        if not still_up():
            raise SystemExit(0)
        time.sleep(0.05)
finally:
    os.close(fd)
raise SystemExit(1)
PY
}

drain_touch() {
	# A queued touch from the UI that just exited would end the show at once.
	python3 -c '
import os, select, time
try:
    fd = os.open("/dev/input/event0", os.O_RDONLY | os.O_NONBLOCK)
except OSError:
    raise SystemExit(0)
end = time.monotonic() + 0.3
try:
    while time.monotonic() < end:
        ready, _, _ = select.select([fd], [], [], 0.05)
        if not ready:
            continue
        try:
            os.read(fd, 256)
        except OSError:
            break
finally:
    os.close(fd)
' || true
}

prime_panel() {
	python3 -c '
import mmap
with open("/dev/fb0", "r+b") as f:
    mm = mmap.mmap(f.fileno(), 43168)
    mm[:] = b"\x00" * 43168
    mm.flush()
    mm.close()
'
}

restore_ui() {
	mode=$(tr -d '\r' < "$MODE" 2>/dev/null || true)
	if [ "$mode" = custom ]; then
		start-stop-daemon -S -b -m -p "$UI_PID" -x python3 -- "$UI" --switch
	else
		/etc/init.d/gl_screen start
	fi
}

new_token() {
	seq=$(cat "$HOLD/seq" 2>/dev/null || echo 0)
	seq=$((seq + 1))
	printf '%s\n' "$seq" > "$HOLD/seq"
	: > "$HOLD/tokens/$seq"
	printf '%s\n' "$seq"
}

tokens_left() {
	left=0
	for token_path in "$HOLD/tokens/"*; do
		[ -e "$token_path" ] || continue
		left=$((left + 1))
	done
	printf '%s' "$left"
}

wait_ready() {
	n=0
	while [ ! -f "$HOLD/ready" ]; do
		n=$((n + 1))
		[ "$n" -gt 25 ] && exit 1
		sleep 1
	done
}

acquire() {
	lock
	if [ ! -f "$HOLD/busy" ] && [ ! -f "$HOLD/ready" ]; then
		left=$(tokens_left)
		if [ "$left" -eq 0 ]; then
			rm -f "$SHOWING"
		fi
	fi
	if [ -f "$HOLD/ready" ]; then
		token=$(new_token)
		unlock
		printf '%s\n' "$token"
		return 0
	fi
	if [ -f "$HOLD/busy" ]; then
		unlock
		wait_ready
		lock
		token=$(new_token)
		unlock
		printf '%s\n' "$token"
		return 0
	fi
	: > "$HOLD/busy"
	: > "$SHOWING"
	unlock

	note_live_ui
	stop_custom_ui
	if gl_screen_alive; then
		stop_gl_screen
	fi
	if ! wait_until_clear; then
		rm -f "$HOLD/busy" "$SHOWING"
		exit 1
	fi
	drain_touch
	prime_panel || true

	lock
	token=$(new_token)
	rm -f "$HOLD/busy"
	: > "$HOLD/ready"
	unlock
	printf '%s\n' "$token"
}

release() {
	token=$1
	[ -n "$token" ] || return 0
	lock
	rm -f "$HOLD/tokens/$token"
	left=$(tokens_left)
	if [ "$left" -gt 0 ]; then
		unlock
		return 0
	fi
	rm -f "$HOLD/ready" "$HOLD/busy"
	unlock
	restore_ui
	rm -f "$SHOWING"
}

case "$1" in
	acquire) acquire ;;
	release) release "$2" ;;
	stop-gl) stop_gl_screen ;;
	*)
		echo "usage: $0 acquire | release TOKEN | stop-gl" >&2
		exit 1
		;;
esac
