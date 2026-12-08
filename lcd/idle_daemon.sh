#!/bin/sh
# Idle screen. After the configured number of quiet minutes, show the
# built-in marquee, the text marquee, one demo, or rotate a list.
# A touch ends the show and the timer starts again.

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
CONF="/etc/dagganet-idle.conf"
TOUCH_DEV="/dev/input/event0"
LAST_TOUCH_FILE="/tmp/lcd_last_touch"
MON_PID=""
SHOW_PID=""
SHOW_STARTED=0
CYCLE_AT=0

cleanup() {
	[ -n "$MON_PID" ] && kill "$MON_PID" 2>/dev/null
	[ -n "$SHOW_PID" ] && kill "$SHOW_PID" 2>/dev/null
	wait 2>/dev/null
	exit 0
}
trap cleanup INT TERM EXIT
set -f

conf_get() {
	key=$1
	def=$2
	val=""
	if [ -f "$CONF" ]; then
		val=$(sed -n "s/^${key}=//p" "$CONF" | head -n 1 | tr -d '\r"')
	fi
	[ -n "$val" ] || val=$def
	printf '%s' "$val"
}

load_conf() {
	enabled=$(conf_get enabled 0)
	minutes=$(conf_get minutes 1)
	mode=$(conf_get mode single)
	show=$(conf_get show marquee)
	cycle=$(conf_get cycle "marquee,starfield,matrix,plasma,fire,tunnel,mystify")
	case $minutes in
		''|*[!0-9]*) minutes=1 ;;
	esac
	[ "$minutes" -lt 1 ] && minutes=1
	[ "$minutes" -gt 1440 ] && minutes=1440
	IDLE_TIMEOUT=$((minutes * 60))
	case $mode in
		cycle) ;;
		*) mode=single ;;
	esac
}

valid_show() {
	case "$1" in
		marquee|text|starfield|matrix|plasma|fire|tunnel|mystify) return 0 ;;
		*) return 1 ;;
	esac
}

touch_monitor() {
	while true; do
		if [ -e "$TOUCH_DEV" ]; then
			head -c 16 "$TOUCH_DEV" >/dev/null 2>&1
			date +%s > "$LAST_TOUCH_FILE"
			sleep 1
		else
			sleep 5
		fi
	done
}

start_monitor() {
	touch_monitor &
	MON_PID=$!
}

stop_monitor() {
	[ -n "$MON_PID" ] && kill "$MON_PID" 2>/dev/null
	wait "$MON_PID" 2>/dev/null
	MON_PID=""
}

show_busy() {
	pgrep -f '/root/dagganet/lcd/play[.]sh' >/dev/null && return 0
	pgrep -f '/root/dagganet/lcd/text_marquee[.]sh' >/dev/null && return 0
	pgrep -f '/root/dagganet/lcd/demos/starfield[.]py' >/dev/null && return 0
	pgrep -f '/root/dagganet/lcd/demos/matrix[.]py' >/dev/null && return 0
	pgrep -f '/root/dagganet/lcd/demos/plasma[.]py' >/dev/null && return 0
	pgrep -f '/root/dagganet/lcd/demos/fire[.]py' >/dev/null && return 0
	pgrep -f '/root/dagganet/lcd/demos/tunnel[.]py' >/dev/null && return 0
	pgrep -f '/root/dagganet/lcd/demos/mystify[.]py' >/dev/null && return 0
	return 1
}

run_blocking() {
	id=$1
	valid_show "$id" || return
	stop_monitor
	started=$(date +%s)
	case "$id" in
		marquee) "$DIR/play.sh" ;;
		text) "$DIR/text_marquee.sh" ;;
		*) python3 "$DIR/demos/$id.py" ;;
	esac
	now=$(date +%s)
	if [ $((now - started)) -ge 2 ]; then
		date +%s > "$LAST_TOUCH_FILE"
	else
		sleep 5
	fi
	start_monitor
}

begin_show() {
	case "$1" in
		marquee) "$DIR/play.sh" & ;;
		text) "$DIR/text_marquee.sh" & ;;
		starfield|matrix|plasma|fire|tunnel|mystify)
			python3 "$DIR/demos/$1.py" & ;;
		*) return 1 ;;
	esac
	SHOW_PID=$!
	SHOW_STARTED=$(date +%s)
}

cycle_count() {
	n=0
	oldifs=$IFS
	IFS=,
	# shellcheck disable=SC2086
	set -- $cycle
	IFS=$oldifs
	for id in "$@"; do
		valid_show "$id" && n=$((n + 1))
	done
	printf '%s' "$n"
}

cycle_at() {
	want=$1
	i=0
	oldifs=$IFS
	IFS=,
	# shellcheck disable=SC2086
	set -- $cycle
	IFS=$oldifs
	for id in "$@"; do
		valid_show "$id" || continue
		if [ "$i" -eq "$want" ]; then
			printf '%s' "$id"
			return 0
		fi
		i=$((i + 1))
	done
	return 1
}

hold_show() {
	n=0
	while [ "$n" -lt 60 ]; do
		if ! kill -0 "$SHOW_PID" 2>/dev/null; then
			now=$(date +%s)
			if [ $((now - SHOW_STARTED)) -ge 2 ]; then
				return 0
			fi
			return 2
		fi
		sleep 1
		n=$((n + 1))
	done
	kill "$SHOW_PID" 2>/dev/null
	wait "$SHOW_PID" 2>/dev/null
	SHOW_PID=""
	return 1
}

cycle_session() {
	stop_monitor
	while true; do
		load_conf
		[ "$enabled" = 1 ] || break
		[ "$mode" = cycle ] || break
		count=$(cycle_count)
		[ "$count" -gt 0 ] || break
		[ "$CYCLE_AT" -ge "$count" ] && CYCLE_AT=0
		id=$(cycle_at "$CYCLE_AT") || break
		CYCLE_AT=$((CYCLE_AT + 1))
		begin_show "$id" || {
			sleep 5
			continue
		}
		hold_show
		status=$?
		if [ "$status" -eq 0 ]; then
			date +%s > "$LAST_TOUCH_FILE"
			break
		fi
		if [ "$status" -eq 2 ]; then
			sleep 5
		fi
	done
	SHOW_PID=""
	start_monitor
}

date +%s > "$LAST_TOUCH_FILE"
start_monitor

while true; do
	load_conf
	if [ "$enabled" != 1 ]; then
		sleep 2
		continue
	fi
	sleep 2
	if show_busy; then
		date +%s > "$LAST_TOUCH_FILE"
		continue
	fi
	NOW=$(date +%s)
	LAST=$(cat "$LAST_TOUCH_FILE" 2>/dev/null || echo "$NOW")
	DIFF=$((NOW - LAST))
	if [ "$DIFF" -ge "$IDLE_TIMEOUT" ]; then
		if [ "$mode" = cycle ]; then
			cycle_session
		else
			run_blocking "$show"
		fi
	fi
done
