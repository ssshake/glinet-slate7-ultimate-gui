#!/bin/sh
set -e

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
OUT_BIN="$DIR/oldnet_strip.bin"
TMP_DIR="/tmp/mq_slices_$$"

rm -rf "$TMP_DIR" && mkdir -p "$TMP_DIR"
trap 'rm -rf "$TMP_DIR"' EXIT

dd if=/dev/zero bs=152 count=1 2>/dev/null > "$TMP_DIR/BLK"
printf "$(printf '\\xff\\x07%.0s' $(seq 1 76))" > "$TMP_DIR/CYN"
printf "$(printf '\\x1f\\xf8%.0s' $(seq 1 76))" > "$TMP_DIR/MAG"
printf "$(printf '\\xe0\\x07%.0s' $(seq 1 76))" > "$TMP_DIR/GRN"
printf "$(printf '\\xe0\\xff%.0s' $(seq 1 76))" > "$TMP_DIR/YEL"

make_col() {
    OUT="$TMP_DIR/$1"; COL="$TMP_DIR/$2"; BITS="$3"
    dd if="$TMP_DIR/BLK" bs=20 count=1 2>/dev/null > "$OUT"
    for i in 1 2 3 4 5 6 7; do
        B=$(echo "$BITS" | cut -c$i)
        if [ "$B" = "1" ]; then
            dd if="$COL" bs=16 count=1 2>/dev/null >> "$OUT"
        else
            dd if="$TMP_DIR/BLK" bs=16 count=1 2>/dev/null >> "$OUT"
        fi
    done
    dd if="$TMP_DIR/BLK" bs=20 count=1 2>/dev/null >> "$OUT"
}

IDX=0
add_slice() {
    for s in 1 2 3 4 5 6; do
        cp "$TMP_DIR/$1" "$TMP_DIR/f_$(printf '%04d' $IDX)"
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

for g in $(seq 1 48); do
    cp "$TMP_DIR/BLK" "$TMP_DIR/f_$(printf '%04d' $IDX)"
    IDX=$((IDX + 1))
done

ls -r "$TMP_DIR"/f_* | xargs cat > "$TMP_DIR/strip_once"
cat "$TMP_DIR/strip_once" "$TMP_DIR/strip_once" > "$OUT_BIN"
echo "Built $OUT_BIN"
