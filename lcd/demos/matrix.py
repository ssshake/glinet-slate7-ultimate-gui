#!/usr/bin/env python3
# Matrix trails. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/matrix.py

import fbutil

CELL_W = 12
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

# Head, mid trail, dim trail. Three glyphs per column, not a full-frame fade.
SHADES = (
    fbutil.pack(0, 48, 0),
    fbutil.pack(0, 150, 0),
    fbutil.pack(190, 255, 190),
)


def lit_pixels(rows):
    points = []
    for ry, bits in enumerate(rows):
        bit = 16
        for rx in range(5):
            if bits & bit:
                points.append((rx, ry))
            bit >>= 1
    return tuple(points)


LIT = tuple(lit_pixels(rows) for rows in GLYPHS)
GLYPH_COUNT = len(GLYPHS)
HEADS = [float((col * 3) % ROWS) for col in range(COLS)]
SPEEDS = [0.28 + (col % 5) * 0.06 for col in range(COLS)]
CELLS = [[(col * 3 + row) % GLYPH_COUNT for row in range(ROWS)] for col in range(COLS)]
STEPS = ((0, 2), (2, 1), (4, 0))


def draw(buf, tick):
    buf[:] = fbutil.BLANK
    offs = fbutil.COL_OFF
    lit = LIT
    shades = SHADES
    for col in range(COLS):
        head = HEADS[col] + SPEEDS[col]
        if head > ROWS + 4:
            head = -3.0
            SPEEDS[col] = 0.28 + ((col + tick) % 5) * 0.06
        HEADS[col] = head
        cells = CELLS[col]
        hx = int(head)
        if 0 <= hx < ROWS and ((tick + col) & 3) == 0:
            cells[hx] = (cells[hx] + 3) % GLYPH_COUNT
        x0 = col * CELL_W
        for back, shade in STEPS:
            row = hx - back
            if row < 0 or row >= ROWS:
                continue
            lo, hi = shades[shade]
            y0 = ORIGIN_Y + row * CELL_H
            for rx, ry in lit[cells[row]]:
                px = x0 + rx
                py = y0 + ry
                offset = offs[px] + (py << 1)
                buf[offset] = lo
                buf[offset + 1] = hi


if __name__ == "__main__":
    fbutil.run(draw, fps=16)
