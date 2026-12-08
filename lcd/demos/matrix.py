#!/usr/bin/env python3
# Matrix trails. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/matrix.py

import random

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


def blit(buf, x, y, rows, lo, hi):
    for ry, bits in enumerate(rows):
        py = y + ry
        if py < 0 or py >= fbutil.H:
            continue
        bit = 16
        for rx in range(5):
            if bits & bit:
                px = x + rx
                if 0 <= px < fbutil.W:
                    offset = fbutil.COL_OFF[px] + (py << 1)
                    buf[offset] = lo
                    buf[offset + 1] = hi
            bit >>= 1


HEADS = [random.uniform(0, ROWS) for _ in range(COLS)]
SPEEDS = [random.uniform(0.18, 0.55) for _ in range(COLS)]
TAILS = [random.randint(3, ROWS) for _ in range(COLS)]
CELLS = [[random.randrange(len(GLYPHS)) for _ in range(ROWS)] for _ in range(COLS)]


def draw(buf, tick):
    buf[:] = fbutil.BLANK
    for col in range(COLS):
        HEADS[col] += SPEEDS[col]
        if HEADS[col] - TAILS[col] > ROWS:
            HEADS[col] = -random.uniform(1, ROWS)
            SPEEDS[col] = random.uniform(0.18, 0.55)
            TAILS[col] = random.randint(4, ROWS)
        head = int(HEADS[col])
        if 0 <= head < ROWS and (tick + col) % 2 == 0:
            CELLS[col][head] = random.randrange(len(GLYPHS))
        tail = TAILS[col]
        for row in range(ROWS):
            dist = HEADS[col] - row
            if dist < 0 or dist >= tail:
                continue
            shade = 7 - int(dist / tail * 7)
            blit(
                buf,
                col * CELL_W,
                ORIGIN_Y + row * CELL_H,
                GLYPHS[CELLS[col][row]],
                SHADES[shade][0],
                SHADES[shade][1],
            )


if __name__ == "__main__":
    fbutil.run(draw, fps=14)
