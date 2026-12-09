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

# Sixteen steps across the same black-to-white range. Eight steps jumped
# a whole band every time a drop moved one row.
SHADE_LAST = 15
SHADES = []
for level in range(SHADE_LAST + 1):
    green = 28 + level * 224 // SHADE_LAST
    red = 0 if level < 12 else (level - 11) * 35
    blue = 0 if level < 14 else (level - 13) * 25
    SHADES.append(fbutil.pack(red, min(green, 255), blue))
# The tip alone. The cell behind it keeps the brightest trail shade.
SHADES.append(fbutil.pack(230, 255, 200))
HEAD_SHADE = SHADE_LAST + 1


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
# 29 and 64 share no factors, so every column gets a different phase.
HEADS = [float((col * 29) % 64 - 40) for col in range(COLS)]
CELLS = [[(col + row * 3) % GLYPH_COUNT for row in range(ROWS)] for col in range(COLS)]
# Rows gained, and how many steps that takes. Slow is one row every two
# steps. Normal is one per step. Fast is two per step. A drop keeps one of
# these for the whole fall. The next drop in that column rolls again.
SLOW = (1, 2)
NORMAL = (1, 1)
FAST = (2, 1)
TICK = 0


def roll(col, salt):
    pick = (col * 19 + salt * 7) % 10
    if pick == 0:
        speed = SLOW
        tail = 6 + ((col + salt) % 3)
    elif pick == 1:
        speed = FAST
        tail = 20 + ((col * 3 + salt) % 9)
    else:
        speed = NORMAL
        tail = 12 + ((col * 3 + salt) % 5)
    gap = 18 + ((col * 13 + salt * 5) % 37)
    return speed, tail, gap


SPEED = []
TAILS = []
WAIT = []
LAST_HEAD = []
HELD = []
for col in range(COLS):
    speed, tail, gap = roll(col, 0)
    SPEED.append(speed)
    TAILS.append(tail)
    WAIT.append(0)
    LAST_HEAD.append(-999)
    HELD.append(0)


def advance():
    global TICK
    TICK += 1
    for col in range(COLS):
        cells = CELLS[col]
        num, den = SPEED[col]
        WAIT[col] += num
        step = WAIT[col] // den
        WAIT[col] -= step * den
        if step:
            prev = int(HEADS[col])
            head = HEADS[col] + step
            for row in range(prev + 1, int(head) + 1):
                if 0 <= row < ROWS:
                    cells[row] = (cells[row] + 1 + (col & 3)) % GLYPH_COUNT
        else:
            head = HEADS[col]
        tail = TAILS[col]
        if head - tail > ROWS:
            speed, tail, gap = roll(col, TICK)
            SPEED[col] = speed
            TAILS[col] = tail
            WAIT[col] = 0
            num, den = speed
            head = -float(gap * num) / den
        HEADS[col] = head


def draw(buf):
    buf[:] = fbutil.BLANK
    sprites = SPRITES
    yoff = YOFF
    xoff = XOFF
    rows = ROWS
    glyphs = GLYPH_COUNT
    for col in range(COLS):
        cells = CELLS[col]
        tail = TAILS[col]
        hx = int(HEADS[col])
        # Every new row already got its own character in advance(). A slow
        # drop then sits, so its tip changes again while it waits.
        if hx != LAST_HEAD[col]:
            LAST_HEAD[col] = hx
            HELD[col] = 0
        elif SPEED[col] == SLOW and 0 <= hx < rows:
            HELD[col] += 1
            if HELD[col] % 2 == 0:
                cells[hx] = (cells[hx] + 1 + (col & 3)) % glyphs
        xo = xoff[col]
        for row in range(ROWS):
            back = hx - row
            if back < 0 or back >= tail:
                continue
            if back == 0:
                shade = HEAD_SHADE
            else:
                span = tail - 1
                shade = SHADE_LAST if span <= 0 else SHADE_LAST - (back * SHADE_LAST // span)
            strips = sprites[cells[row]][shade]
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
    # The panel updates at 30fps. The drops still advance 10 times a second.
    # Each new row gets a new character. Slow tips also change while they sit.
    fbutil.play(draw, advance, step=1.0 / 10.0, fps=30)
