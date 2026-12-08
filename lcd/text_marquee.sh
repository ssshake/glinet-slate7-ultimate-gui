#!/bin/sh
# Scroll whatever text was written to /tmp/dagganet-marquee.txt.
# Same framebuffer layout as play.sh. Touch the screen, or kill this process, to stop.

TEXT_FILE="/tmp/dagganet-marquee.txt"
FB_DEV="/dev/fb0"
TOUCH_DEV="/dev/input/event0"
STOP_FLAG="/tmp/mq_text_stop_$$"
SPEED_US=35000
TMP="/tmp/mq_text_$$"
WATCHER_PID=""

cleanup() {
	[ -n "$WATCHER_PID" ] && kill "$WATCHER_PID" 2>/dev/null
	rm -f "$STOP_FLAG"
	rm -rf "$TMP"
	/etc/init.d/gl_screen start
	exit 0
}
trap cleanup INT TERM EXIT

[ -s "$TEXT_FILE" ] || exit 1

mkdir -p "$TMP"
dd if=/dev/zero bs=152 count=1 2>/dev/null > "$TMP/BLK"
dd if=/dev/zero bs=20 count=1 2>/dev/null > "$TMP/BLK20"
dd if=/dev/zero bs=16 count=1 2>/dev/null > "$TMP/BLK16"
printf '\377\007\377\007\377\007\377\007\377\007\377\007\377\007\377\007' > "$TMP/CYN16"
printf '\037\370\037\370\037\370\037\370\037\370\037\370\037\370\037\370' > "$TMP/MAG16"
printf '\340\007\340\007\340\007\340\007\340\007\340\007\340\007\340\007' > "$TMP/GRN16"
printf '\340\377\340\377\340\377\340\377\340\377\340\377\340\377\340\377' > "$TMP/YEL16"
: > "$TMP/fwd"

glyph() {
	cols=""
	case "$1" in
	A) cols='0111111 1001000 1001000 1001000 0111111' ;;
	B) cols='1111111 1001001 1001001 1001001 0110110' ;;
	C) cols='0111110 1000001 1000001 1000001 0100010' ;;
	D) cols='1111111 1000001 1000001 1000001 0111110' ;;
	E) cols='1111111 1001001 1001001 1001001 1000001' ;;
	F) cols='1111111 1001000 1001000 1001000 1000000' ;;
	G) cols='0111110 1000001 1001001 1001001 0101111' ;;
	H) cols='1111111 0001000 0001000 0001000 1111111' ;;
	I) cols='1000001 1000001 1111111 1000001 1000001' ;;
	J) cols='0000010 0000001 1000001 1111110 1000000' ;;
	K) cols='1111111 0001000 0010100 0100010 1000001' ;;
	L) cols='1111111 0000001 0000001 0000001 0000001' ;;
	M) cols='1111111 0100000 0010000 0100000 1111111' ;;
	N) cols='1111111 0100000 0010000 0001000 1111111' ;;
	O) cols='0111110 1000001 1000001 1000001 0111110' ;;
	P) cols='1111111 1001000 1001000 1001000 0110000' ;;
	Q) cols='0111110 1000001 1000101 1000010 0111101' ;;
	R) cols='1111111 1001000 1001100 1001010 0110001' ;;
	S) cols='0110001 1001001 1001001 1001001 1000110' ;;
	T) cols='1000000 1000000 1111111 1000000 1000000' ;;
	U) cols='1111110 0000001 0000001 0000001 1111110' ;;
	V) cols='1111100 0000010 0000001 0000010 1111100' ;;
	W) cols='1111111 0000010 0001100 0000010 1111111' ;;
	X) cols='1100011 0010100 0001000 0010100 1100011' ;;
	Y) cols='1100000 0010000 0001111 0010000 1100000' ;;
	Z) cols='1000011 1000101 1001001 1010001 1100001' ;;
	0) cols='0111110 1000101 1001001 1010001 0111110' ;;
	1) cols='0000000 0100001 1111111 0000001 0000000' ;;
	2) cols='0100001 1000011 1000101 1001001 0110001' ;;
	3) cols='1000010 1000001 1010001 1101001 1000110' ;;
	4) cols='0001100 0010100 0100100 1111111 0000100' ;;
	5) cols='1110010 1010001 1010001 1010001 1001110' ;;
	6) cols='0011110 0101001 1001001 1001001 0000110' ;;
	7) cols='1000000 1000111 1001000 1010000 1100000' ;;
	8) cols='0110110 1001001 1001001 1001001 0110110' ;;
	9) cols='0110000 1001001 1001001 1001010 0111100' ;;
	"!") cols='0000000 0000000 1111101 0000000 0000000' ;;
	"?") cols='0100000 1000000 1000101 1001000 0110000' ;;
	"-") cols='0001000 0001000 0001000 0001000 0001000' ;;
	",") cols='0000000 0000101 0000110 0000000 0000000' ;;
	":") cols='0000000 0110110 0110110 0000000 0000000' ;;
	"/") cols='0000011 0000100 0001000 0010000 1100000' ;;
	"(") cols='0000000 0011100 0100010 1000001 0000000' ;;
	")") cols='0000000 1000001 0100010 0011100 0000000' ;;
	".") cols='0000000 0000011 0000011 0000000' ;;
	"@") cols='0111110 1000001 1011101 1010101 0111100' ;;
	"#") cols='0010100 1111111 0010100 1111111 0010100' ;;
	'$') cols='0010010 0101010 1111111 0101010 0100100' ;;
	"%") cols='1100001 1100110 0001000 0110011 1000011' ;;
	"^") cols='0010000 0100000 1000000 0100000 0010000' ;;
	"&") cols='0110110 1001001 1010101 0100010 0000101' ;;
	"*") cols='0010100 0001000 0111110 0001000 0010100' ;;
	"_") cols='0000001 0000001 0000001 0000001 0000001' ;;
	"=") cols='0010100 0010100 0010100 0010100 0010100' ;;
	"+") cols='0001000 0001000 0111110 0001000 0001000' ;;
	"[") cols='0000000 1111111 1000001 1000001 0000000' ;;
	"]") cols='0000000 1000001 1000001 1111111 0000000' ;;
	"{") cols='0000000 0001000 1110111 1000001 0000000' ;;
	"}") cols='0000000 1000001 1110111 0001000 0000000' ;;
	"\\") cols='1000000 0110000 0001000 0000110 0000001' ;;
	"|") cols='0000000 0000000 1111111 0000000 0000000' ;;
	";") cols='0000000 0000001 0110110 0110100 0000000' ;;
	"'") cols='0000000 0010000 1100000 0000000 0000000' ;;
	'"') cols='0010000 1100000 0010000 1100000 0000000' ;;
	"<") cols='0001000 0010100 0100010 1000001 0000000' ;;
	">") cols='0000000 1000001 0100010 0010100 0001000' ;;
	'`') cols='0000000 1000000 0100000 0010000 0000000' ;;
	"~") cols='0001000 0010000 0001000 0001000 0010000' ;;
	*) return 1 ;;
	esac
	printf '%s\n' "$cols"
}

make_col() {
	bits="$1"
	row="$2"
	cat "$TMP/BLK20" > "$TMP/tmp_col"
	i=1
	while [ "$i" -le 7 ]; do
		b=$(printf '%s' "$bits" | cut -c"$i")
		if [ "$b" = "1" ]; then
			cat "$TMP/$row" >> "$TMP/tmp_col"
		else
			cat "$TMP/BLK16" >> "$TMP/tmp_col"
		fi
		i=$((i + 1))
	done
	cat "$TMP/BLK20" >> "$TMP/tmp_col"
}

add_slice() {
	n=0
	while [ "$n" -lt 6 ]; do
		cat "$TMP/$1" >> "$TMP/fwd"
		n=$((n + 1))
		IDX=$((IDX + 1))
	done
}

draw_chars() {
	text="$1"
	row="$2"
	pos=1
	len=$(($(printf '%s' "$text" | wc -c)))
	while [ "$pos" -le "$len" ]; do
		ch=$(printf '%s' "$text" | cut -c"$pos")
		pos=$((pos + 1))
		if [ "$ch" = " " ]; then
			add_slice BLK
			add_slice BLK
			continue
		fi
		cols=$(glyph "$ch") || continue
		for bits in $cols; do
			make_col "$bits" "$row"
			add_slice tmp_col
		done
		add_slice BLK
	done
}

# One segment per line: COLOR:text  (CYN, MAG, GRN, or YEL).
# A line with no known color prefix is drawn in cyan.
IDX=0
used=0
while IFS= read -r line || [ -n "$line" ]; do
	[ -n "$line" ] || continue
	color=${line%%:*}
	case "$line" in
	*:*)
		case "$color" in
		CYN|MAG|GRN|YEL) text=${line#*:} ;;
		*)
			text=$line
			color=CYN
			;;
		esac
		;;
	*)
		text=$line
		color=CYN
		;;
	esac
	text=$(printf '%s' "$text" | tr -cd '\40-\176' | tr 'a-z' 'A-Z')
	[ -n "$text" ] || continue
	n=$(($(printf '%s' "$text" | wc -c)))
	room=$((80 - used))
	[ "$room" -le 0 ] && break
	if [ "$n" -gt "$room" ]; then
		text=$(printf '%s' "$text" | cut -c1-"$room")
		n=$room
	fi
	used=$((used + n))
	draw_chars "$text" "${color}16"
done < "$TEXT_FILE"

[ "$IDX" -gt 0 ] || exit 1

pad=0
while [ "$pad" -lt 48 ]; do
	cat "$TMP/BLK" >> "$TMP/fwd"
	IDX=$((IDX + 1))
	pad=$((pad + 1))
done

: > "$TMP/once"
i=$IDX
while [ "$i" -gt 0 ]; do
	i=$((i - 1))
	dd if="$TMP/fwd" bs=152 skip="$i" count=1 >> "$TMP/once" 2>/dev/null
done
cat "$TMP/once" "$TMP/once" > "$TMP/strip"

/etc/init.d/gl_screen stop
sleep 1

rm -f "$STOP_FLAG"
if [ -e "$TOUCH_DEV" ]; then
	(
		head -c 16 "$TOUCH_DEV" >/dev/null 2>&1
		usleep 200000 2>/dev/null
		touch "$STOP_FLAG"
	) &
	WATCHER_PID=$!
fi

TOTAL=$IDX
OFFSET=$TOTAL
while [ ! -f "$STOP_FLAG" ]; do
	dd if="$TMP/strip" of="$FB_DEV" bs=152 skip="$OFFSET" count=284 2>/dev/null
	OFFSET=$((OFFSET - 2))
	[ "$OFFSET" -le 0 ] && OFFSET=$TOTAL
	usleep "$SPEED_US" 2>/dev/null
done
