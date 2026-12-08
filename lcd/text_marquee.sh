#!/bin/sh
# Byte-wise, so the symbol patterns below match the pasted UTF-8 bytes.
LC_ALL=C
export LC_ALL
# Scroll whatever text was written to /etc/dagganet-marquee.txt.
# Same framebuffer layout as play.sh. Touch the screen, or kill this process, to stop.

TEXT_FILE="/etc/dagganet-marquee.txt"
[ -s "$TEXT_FILE" ] || TEXT_FILE="/tmp/dagganet-marquee.txt"
[ -s "$TEXT_FILE" ] || { echo "marquee text file is empty" > /tmp/dagganet-marquee.err; exit 1; }
FB_DEV="/dev/fb0"
TOUCH_DEV="/dev/input/event0"
STOP_FLAG="/tmp/mq_text_stop_$$"
SPEED_US=35000
MAX_CHARS=1000
TMP="/tmp/mq_text_$$"
WATCHER_PID=""
IDLE=0
for arg in "$@"; do
	[ "$arg" = "--idle" ] && IDLE=1
done

cleanup() {
	[ -n "$WATCHER_PID" ] && kill "$WATCHER_PID" 2>/dev/null
	rm -f "$STOP_FLAG"
	rm -rf "$TMP"
	[ "$IDLE" = 1 ] || /etc/init.d/gl_screen start
	exit 0
}
trap cleanup INT TERM EXIT

mkdir -p "$TMP"
# 16-byte color rows as printf escapes. A slice is 20 black bytes, 7 rows, 20 black bytes.
C_black='\000\000\000\000\000\000\000\000\000\000\000\000\000\000\000\000'
C_silver='\030\306\030\306\030\306\030\306\030\306\030\306\030\306\030\306'
C_gray='\020\204\020\204\020\204\020\204\020\204\020\204\020\204\020\204'
C_white='\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377\377'
C_maroon='\000\200\000\200\000\200\000\200\000\200\000\200\000\200\000\200'
C_red='\000\370\000\370\000\370\000\370\000\370\000\370\000\370\000\370'
C_purple='\020\200\020\200\020\200\020\200\020\200\020\200\020\200\020\200'
C_fuchsia='\037\370\037\370\037\370\037\370\037\370\037\370\037\370\037\370'
C_green='\000\004\000\004\000\004\000\004\000\004\000\004\000\004\000\004'
C_lime='\340\007\340\007\340\007\340\007\340\007\340\007\340\007\340\007'
C_olive='\000\204\000\204\000\204\000\204\000\204\000\204\000\204\000\204'
C_yellow='\340\377\340\377\340\377\340\377\340\377\340\377\340\377\340\377'
C_navy='\020\000\020\000\020\000\020\000\020\000\020\000\020\000\020\000'
C_blue='\037\000\037\000\037\000\037\000\037\000\037\000\037\000\037\000'
C_teal='\020\004\020\004\020\004\020\004\020\004\020\004\020\004\020\004'
C_aqua='\377\007\377\007\377\007\377\007\377\007\377\007\377\007\377\007'
BLK16=$C_black
BLK20='\000\000\000\000\000\000\000\000\000\000\000\000\000\000\000\000\000\000\000\000'
BLANK=$BLK20$BLK16$BLK16$BLK16$BLK16$BLK16$BLK16$BLK16$BLK20
E2=$(printf '\342')
: > "$TMP/manifest"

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
	COLS=$cols
}

# Three-byte UTF-8 symbols. Bit 1 in each column is the top row.
glyph_sym() {
	cols=""
	case "$1" in
	'☺') cols='0111110 1000001 1010011 1000011 1010011 1000001 0111110' ;;
	'☻') cols='0111110 1101111 1111101 1101101 1111101 1101111 0111110' ;;
	'▀') cols='1111000 1111000 1111000 1111000 1111000' ;;
	'▄') cols='0001111 0001111 0001111 0001111 0001111' ;;
	'█') cols='1111111 1111111 1111111 1111111 1111111' ;;
	'▌') cols='1111111 1111111 1111111 0000000 0000000' ;;
	'▐') cols='0000000 0000000 1111111 1111111 1111111' ;;
	'░') cols='1010101 0101010 1010101 0101010 1010101' ;;
	'▒') cols='1110111 0101000 1110111 0001010 1111111' ;;
	'▓') cols='1111111 1011111 1110111 1111101 1111111' ;;
	'■') cols='0111110 0111110 0111110 0111110 0111110' ;;
	'□') cols='1111111 1000001 1000001 1000001 1111111' ;;
	'▪') cols='0000000 0011100 0011100 0011100 0000000' ;;
	'▫') cols='0000000 0011100 0010100 0011100 0000000' ;;
	'▬') cols='0011100 0011100 0011100 0011100 0011100' ;;
	'▲') cols='0011110 0111110 1111110 0111110 0011110' ;;
	'►') cols='1111111 0111110 0011100 0001000 0000000' ;;
	'▼') cols='0111100 0111110 0111111 0111110 0111100' ;;
	'◄') cols='0000000 0001000 0011100 0111110 1111111' ;;
	'♫') cols='1111100 0100110 0011100 0100000 1110000' ;;
	'♪') cols='0000100 0000110 0011100 1100000 1110000' ;;
	'↑') cols='0010000 0110000 1111111 0110000 0010000' ;;
	'●') cols='0011100 0111110 1111111 1111111 1111111 0111110 0011100' ;;
	'♦') cols='0001000 0011100 0111110 1111111 0111110 0011100 0001000' ;;
	*) return 1 ;;
	esac
	COLS=$cols
}

emit_blanks() {
	printf '%s\n' "$1 1 $BLANK" >> "$TMP/manifest"
	IDX=$((IDX + $1))
}

emit_col() {
	local bits fmt rest n bit
	bits=$1
	fmt=$BLK20
	rest=$bits
	n=0
	while [ "$n" -lt 7 ]; do
		if [ -n "$rest" ]; then
			bit=${rest%"${rest#?}"}
			rest=${rest#?}
		else
			bit=0
		fi
		if [ "$bit" = 1 ]; then
			fmt=$fmt$ROWESC
		else
			fmt=$fmt$BLK16
		fi
		n=$((n + 1))
	done
	fmt=$fmt$BLK20
	if [ "$blink" -eq 1 ]; then
		printf '%s\n' "6 0 $fmt" >> "$TMP/manifest"
	else
		printf '%s\n' "6 1 $fmt" >> "$TMP/manifest"
	fi
	IDX=$((IDX + 6))
}

draw_chars() {
	local rest ch bits b2 b3
	rest=$1
	while [ -n "$rest" ]; do
		[ "$used" -ge "$MAX_CHARS" ] && return
		ch=${rest%"${rest#?}"}
		rest=${rest#?}
		if [ "$ch" = " " ]; then
			emit_blanks 12
			used=$((used + 1))
			continue
		fi
		if [ "$ch" = "$E2" ]; then
			b2=${rest%"${rest#?}"}
			rest=${rest#?}
			b3=${rest%"${rest#?}"}
			rest=${rest#?}
			glyph_sym "$ch$b2$b3" || continue
		else
			glyph "$ch" || continue
		fi
		for bits in $COLS; do
			emit_col "$bits"
		done
		emit_blanks 6
		used=$((used + 1))
	done
}

# Reverse the manifest and expand it into a doubled strip. mode "off" blanks blinking slices.
render_strip() {
	local mode dest count rest flag fmt n line
	mode=$1
	dest=$2
	awk '{ a[NR] = $0 } END { for (i = NR; i >= 1; i--) print a[i] }' "$TMP/manifest" > "$TMP/rev"
	while IFS= read -r line; do
		count=${line%% *}
		rest=${line#* }
		flag=${rest%% *}
		fmt=${rest#* }
		n=0
		while [ "$n" -lt "$count" ]; do
			if [ "$mode" = off ] && [ "$flag" = 0 ]; then
				printf "$BLANK"
			else
				printf "$fmt"
			fi
			n=$((n + 1))
		done
	done < "$TMP/rev" > "$TMP/once"
	cat "$TMP/once" "$TMP/once" > "$dest"
}

# One segment per line: COLOR:text, or COLOR!:text to blink.
# COLOR is one of the 16 HTML colors. Older CYN MAG GRN YEL lines still load.
IDX=0
used=0
any_blink=0
while IFS= read -r line || [ -n "$line" ]; do
	[ -n "$line" ] || continue
	blink=0
	color=${line%%:*}
	case "$color" in
	CYN) color=aqua ;;
	CYN!) color=aqua! ;;
	MAG) color=fuchsia ;;
	MAG!) color=fuchsia! ;;
	GRN) color=lime ;;
	GRN!) color=lime! ;;
	YEL) color=yellow ;;
	YEL!) color=yellow! ;;
	grey) color=gray ;;
	grey!) color=gray! ;;
	esac
	case "$color" in
	black!|silver!|gray!|white!|maroon!|red!|purple!|fuchsia!|green!|lime!|olive!|yellow!|navy!|blue!|teal!|aqua!)
		blink=1
		color=${color%!}
		;;
	esac
	case "$line" in
	*:*)
		case "$color" in
		black|silver|gray|white|maroon|red|purple|fuchsia|green|lime|olive|yellow|navy|blue|teal|aqua)
			text=${line#*:}
			;;
		*)
			text=$line
			color=aqua
			blink=0
			;;
		esac
		;;
	*)
		text=$line
		color=aqua
		blink=0
		;;
	esac
	text=$(printf '%s' "$text" | tr 'a-z' 'A-Z')
	[ -n "$text" ] || continue
	[ "$used" -ge "$MAX_CHARS" ] && break
	case "$color" in
	black) ROWESC=$C_black ;;
	silver) ROWESC=$C_silver ;;
	gray) ROWESC=$C_gray ;;
	white) ROWESC=$C_white ;;
	maroon) ROWESC=$C_maroon ;;
	red) ROWESC=$C_red ;;
	purple) ROWESC=$C_purple ;;
	fuchsia) ROWESC=$C_fuchsia ;;
	green) ROWESC=$C_green ;;
	lime) ROWESC=$C_lime ;;
	olive) ROWESC=$C_olive ;;
	yellow) ROWESC=$C_yellow ;;
	navy) ROWESC=$C_navy ;;
	blue) ROWESC=$C_blue ;;
	teal) ROWESC=$C_teal ;;
	*) ROWESC=$C_aqua ;;
	esac
	[ "$blink" -eq 1 ] && any_blink=1
	draw_chars "$text"
done < "$TEXT_FILE"

[ "$IDX" -gt 0 ] || { echo "nothing to draw from $TEXT_FILE" > /tmp/dagganet-marquee.err; exit 1; }

emit_blanks 48

render_strip on "$TMP/strip"
if [ "$any_blink" -eq 1 ]; then
	render_strip off "$TMP/strip_off"
fi

if [ "$IDLE" != 1 ]; then
	/etc/init.d/gl_screen stop
	sleep 1
	python3 -c '
import mmap
with open("/dev/fb0", "r+b") as f:
    mm = mmap.mmap(f.fileno(), 43168)
    mm[:] = b"\x00" * 43168
    mm.flush()
    mm.close()
'
fi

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
SHOW="$TMP/strip"
phase=0
while [ ! -f "$STOP_FLAG" ]; do
	dd if="$SHOW" of="$FB_DEV" bs=152 skip="$OFFSET" count=284 2>/dev/null
	OFFSET=$((OFFSET - 2))
	[ "$OFFSET" -le 0 ] && OFFSET=$TOTAL
	if [ "$any_blink" -eq 1 ]; then
		phase=$((phase + 1))
		if [ "$phase" -ge 12 ]; then
			phase=0
			if [ "$SHOW" = "$TMP/strip" ]; then
				SHOW="$TMP/strip_off"
			else
				SHOW="$TMP/strip"
			fi
		fi
	fi
	usleep "$SPEED_US" 2>/dev/null
done
