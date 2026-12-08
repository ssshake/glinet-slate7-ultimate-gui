#!/usr/bin/env python3
# Matrix trails. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/matrix.py

import fbutil

CELL_W = 6
CELL_H = 8
COLS = fbutil.W // CELL_W
ROWS = fbutil.H // CELL_H
ORIGIN_Y = (fbutil.H - ROWS * CELL_H) // 2


def glyph(*rows):
    return tuple(int(row, 2) for row in rows)


GLYPHS = [
    glyph("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    glyph("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    glyph("11111", "00001", "00001", "11111", "10000", "10000", "11111"),
    glyph("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    glyph("10001", "10001", "10001", "11111", "00001", "00001", "00001"),
    glyph("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    glyph("11111", "10000", "10000", "11110", "10001", "10001", "01110"),
    glyph("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    glyph("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    glyph("01110", "10001", "10001", "01111", "00001", "00001", "11110"),
    glyph("00100", "01110", "10101", "00100", "00100", "00100", "00100"),
    glyph("10001", "01010", "00100", "00100", "00100", "01010", "10001"),
    glyph("00000", "00100", "01110", "11111", "01110", "00100", "00000"),
    glyph("11111", "10001", "10101", "10101", "10101", "10001", "11111"),
    glyph("01010", "11111", "01010", "01010", "11111", "01010", "01010"),
    glyph("00100", "00100", "11111", "00100", "00100", "01110", "10001"),
]

SHADES = []
for level in range(8):
    green = 28 + level * 32
    red = 0 if level < 6 else (level - 5) * 70
    blue = 0 if level < 7 else 50
    SHADES.append(fbutil.pack(red, min(green, 255), blue))


SPAN = 14


def bake_strips(rows, lo, hi):
    strips = []
    for rx in range(5):
        mask = 16 >> rx
        col = bytearray(SPAN)
        for ry, bits in enumerate(rows):
            if bits & mask:
                at = ry * 2
                col[at] = lo
                col[at + 1] = hi
        strips.append(bytes(col))
    return tuple(strips)


SPRITES = []
for rows in GLYPHS:
    SPRITES.append(tuple(bake_strips(rows, lo, hi) for lo, hi in SHADES))

YOFF = tuple((ORIGIN_Y + row * CELL_H) << 1 for row in range(ROWS))
XOFF = tuple(
    tuple(fbutil.COL_OFF[col * CELL_W + rx] for rx in range(5))
    for col in range(COLS)
)
GLYPH_COUNT = len(GLYPHS)
# Spread across a long off-screen gap so only some columns are falling.
HEADS = [float((col * 7) % 42 - 28) for col in range(COLS)]
# One row per frame. Trail length is the old 4 to 8 glyphs.
TAILS = [4 + (col % 5) for col in range(COLS)]
CELLS = [[(col + row * 3) % GLYPH_COUNT for row in range(ROWS)] for col in range(COLS)]
# Glyph is chosen once, when the head enters that row.
SEEN = [int(head) for head in HEADS]


def draw(buf, tick):
    buf[:] = fbutil.BLANK
    sprites = SPRITES
    yoff = YOFF
    xoff = XOFF
    for col in range(COLS):
        head = HEADS[col] + 1
        tail = TAILS[col]
        if head - tail > ROWS:
            head = -float(20 + ((col * 5 + tick) % 21))
            tail = 4 + ((col + tick) % 5)
            TAILS[col] = tail
        HEADS[col] = head
        cells = CELLS[col]
        hx = int(head)
        if hx != SEEN[col]:
            SEEN[col] = hx
            if 0 <= hx < ROWS:
                cells[hx] = (cells[hx] + 1 + (col & 3)) % GLYPH_COUNT
        xo = xoff[col]
        for row in range(ROWS):
            back = hx - row
            if back < 0 or back >= tail:
                continue
            strips = sprites[cells[row]][7 - (back * 7 // tail)]
            base = yoff[row]
            o0 = xo[0] + base
            buf[o0:o0 + SPAN] = strips[0]
            o1 = xo[1] + base
            buf[o1:o1 + SPAN] = strips[1]
            o2 = xo[2] + base
            buf[o2:o2 + SPAN] = strips[2]
            o3 = xo[3] + base
            buf[o3:o3 + SPAN] = strips[3]
            o4 = xo[4] + base
            buf[o4:o4 + SPAN] = strips[4]


if __name__ == "__main__":
    fbutil.run(draw, fps=24)
