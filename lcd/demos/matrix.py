#!/usr/bin/env python3
# Matrix trails. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/matrix.py

import fbutil

# Glyphs are 5x7 pictures inside a 6x8 cell, so each column and row keeps
# one dark pixel of padding. SPAN is one glyph column in framebuffer bytes.
GLYPH_W = 5
GLYPH_H = 7
CELL_W = 6
CELL_H = 8
PIXEL_BYTES = 2
SPAN = GLYPH_H * PIXEL_BYTES
GLYPH_BIT = 1 << (GLYPH_W - 1)

# How many times a second the panel is drawn, and how many times a second
# the drops actually move. A slow tip changes character on every other wait.
PANEL_FPS = 30
DROP_HZ = 10
SLOW_FLICKER = 2

# Trail brightness. SHADE_LAST is the brightest green behind the head.
# The head itself is one step past that. Green climbs from GREEN_FLOOR.
# Red and blue only mix in near the head, so the tail stays green.
SHADE_COUNT = 16
SHADE_LAST = SHADE_COUNT - 1
GREEN_FLOOR = 28
GREEN_RISE = 224
RED_START = 12
RED_STEP = 35
BLUE_START = 14
BLUE_STEP = 25
HEAD_COLOR = (230, 255, 200)

# First drop in each column. STRIDE and MOD share no factors, so neighboring
# columns start out of step. LEAD parks that head above the panel.
PHASE_STRIDE = 29
PHASE_MOD = 64
PHASE_LEAD = 40

# One roll in SPEED_SIDES: SLOW_SIDE is slow, FAST_SIDE is fast, the rest
# are normal. Each speed is (rows gained, steps that takes). A drop keeps
# one speed for the whole fall. Tails and the empty gap before the next
# drop are in rows.
SLOW = (1, 2)
NORMAL = (1, 1)
FAST = (2, 1)
SPEED_SIDES = 10
SLOW_SIDE = 0
FAST_SIDE = 1
SLOW_TAIL = 6
SLOW_TAIL_SPAN = 3
NORMAL_TAIL = 12
NORMAL_TAIL_SPAN = 5
FAST_TAIL = 20
FAST_TAIL_SPAN = 9
GAP_ROWS = 18
GAP_SPAN = 37

# Spread the rolls across columns. These are not the look of the rain.
ROLL_COL = 19
ROLL_SALT = 7
TAIL_COL = 3
GAP_COL = 13
GAP_SALT = 5
GLYPH_ROW = 3
GLYPH_NUDGE = 4
HEAD_UNSEEN = -999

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
for level in range(SHADE_LAST + 1):
    green = GREEN_FLOOR + level * GREEN_RISE // SHADE_LAST
    red = 0 if level < RED_START else (level - (RED_START - 1)) * RED_STEP
    blue = 0 if level < BLUE_START else (level - (BLUE_START - 1)) * BLUE_STEP
    SHADES.append(fbutil.pack(red, min(green, 255), blue))
# The tip alone. The cell behind it keeps the brightest trail shade.
SHADES.append(fbutil.pack(*HEAD_COLOR))
HEAD_SHADE = SHADE_LAST + 1


def bake_strips(rows, lo, hi):
    strips = []
    for rx in range(GLYPH_W):
        mask = GLYPH_BIT >> rx
        col = bytearray(SPAN)
        for ry, bits in enumerate(rows):
            if bits & mask:
                at = ry * PIXEL_BYTES
                col[at] = lo
                col[at + 1] = hi
        strips.append(bytes(col))
    return tuple(strips)


SPRITES = []
for rows in GLYPHS:
    SPRITES.append(tuple(bake_strips(rows, lo, hi) for lo, hi in SHADES))

YOFF = tuple((ORIGIN_Y + row * CELL_H) << 1 for row in range(ROWS))
XOFF = tuple(
    tuple(fbutil.COL_OFF[col * CELL_W + rx] for rx in range(GLYPH_W))
    for col in range(COLS)
)
GLYPH_COUNT = len(GLYPHS)
HEADS = [float((col * PHASE_STRIDE) % PHASE_MOD - PHASE_LEAD) for col in range(COLS)]
CELLS = [[(col + row * GLYPH_ROW) % GLYPH_COUNT for row in range(ROWS)] for col in range(COLS)]
TICK = 0


def roll(col, salt):
    pick = (col * ROLL_COL + salt * ROLL_SALT) % SPEED_SIDES
    if pick == SLOW_SIDE:
        speed = SLOW
        tail = SLOW_TAIL + ((col + salt) % SLOW_TAIL_SPAN)
    elif pick == FAST_SIDE:
        speed = FAST
        tail = FAST_TAIL + ((col * TAIL_COL + salt) % FAST_TAIL_SPAN)
    else:
        speed = NORMAL
        tail = NORMAL_TAIL + ((col * TAIL_COL + salt) % NORMAL_TAIL_SPAN)
    gap = GAP_ROWS + ((col * GAP_COL + salt * GAP_SALT) % GAP_SPAN)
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
    LAST_HEAD.append(HEAD_UNSEEN)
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
                    cells[row] = (cells[row] + 1 + (col % GLYPH_NUDGE)) % GLYPH_COUNT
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
            if HELD[col] % SLOW_FLICKER == 0:
                cells[hx] = (cells[hx] + 1 + (col % GLYPH_NUDGE)) % glyphs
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
    fbutil.play(draw, advance, step=1.0 / DROP_HZ, fps=PANEL_FPS)
