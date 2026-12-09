#!/usr/bin/env python3
# Conway's Game of Life. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/life.py

import random
import time

import fbutil

# Between the 4px full-screen grid and the 8px patch.
PITCH = 6
LIT = 5
BW = fbutil.W // PITCH
BH = fbutil.H // PITCH
CELLS = BW * BH
ORIGIN_X = (fbutil.W - BW * PITCH) // 2
ORIGIN_Y = (fbutil.H - BH * PITCH) // 2
# A repeated pattern is a still life or a short loop. Show it briefly, then reseed.
HISTORY = []
HISTORY_LIMIT = 32
REPEAT_LIMIT = 10
# Hold the fresh layout still so it can be read, then step.
PAUSE = 1.5
NEED_PAUSE = False
RESUME_AT = 0.0

BG = (4, 8, 18)
# Young cells flash white-blue, then settle from bright blue to deep blue.
LIVE_COLORS = (
    (214, 236, 255),
    (120, 196, 255),
    (48, 144, 240),
    (24, 92, 214),
    (14, 48, 156),
)
FADE_COLORS = (
    (22, 52, 110),
    (14, 34, 78),
    (10, 22, 52),
    (6, 12, 28),
)

_PACKED = {}


def packed(color):
    item = _PACKED.get(color)
    if item is None:
        item = fbutil.pack(*color)
        _PACKED[color] = item
    return item


def _frame(color):
    lo, hi = packed(color)
    column = bytes((lo, hi)) * fbutil.H
    buf = bytearray(fbutil.FB_BYTES)
    offs = fbutil.COL_OFF
    span = fbutil.H * 2
    for x in range(fbutil.W):
        start = offs[x]
        buf[start:start + span] = column
    return buf


BG_FRAME = _frame(BG)

# Eight neighbor indexes per cell, wrapped so gliders can leave one side
# and come back on the other.
NEI = []
for _y in range(BH):
    for _x in range(BW):
        around = []
        for _dy in (-1, 0, 1):
            for _dx in (-1, 0, 1):
                if _dx == 0 and _dy == 0:
                    continue
                around.append(((_y + _dy) % BH) * BW + ((_x + _dx) % BW))
        NEI.append(tuple(around))

LIVE = [0] * CELLS
NEXT = [0] * CELLS
AGE = [0] * CELLS
FADE = [0] * CELLS
STILL = 0


def _stamp(cells):
    for x, y in cells:
        if 0 <= x < BW and 0 <= y < BH:
            i = y * BW + x
            LIVE[i] = 1
            AGE[i] = 1
            FADE[i] = 0


def _pattern(origin_x, origin_y, rows):
    cells = []
    for dy, row in enumerate(rows):
        for dx, bit in enumerate(row):
            if bit == "1":
                cells.append((origin_x + dx, origin_y + dy))
    return cells


def reseed():
    global STILL, NEED_PAUSE
    for i in range(CELLS):
        LIVE[i] = 1 if random.random() < 0.08 else 0
        AGE[i] = 1 if LIVE[i] else 0
        FADE[i] = 0
    _stamp(_pattern(random.randrange(0, BW - 3), random.randrange(0, BH - 2), ("010", "001", "111")))
    _stamp(_pattern(random.randrange(0, BW - 3), random.randrange(0, BH - 2), ("111", "100", "010")))
    STILL = 0
    del HISTORY[:]
    NEED_PAUSE = True


def _pattern_key():
    parts = []
    bits = 0
    count = 0
    for alive in LIVE:
        bits = (bits << 1) | alive
        count += 1
        if count == 32:
            parts.append(bits)
            bits = 0
            count = 0
    parts.append(bits)
    return tuple(parts)


def step():
    global STILL
    live = LIVE
    nxt = NEXT
    age = AGE
    fade = FADE
    nei = NEI
    pop = 0
    for i in range(CELLS):
        n = 0
        for j in nei[i]:
            n += live[j]
        if live[i]:
            if n == 2 or n == 3:
                nxt[i] = 1
                age[i] = age[i] + 1 if age[i] < 40 else 40
                fade[i] = 0
                pop += 1
            else:
                nxt[i] = 0
                age[i] = 0
                fade[i] = 4
        elif n == 3:
            nxt[i] = 1
            age[i] = 1
            fade[i] = 0
            pop += 1
        else:
            nxt[i] = 0
            if fade[i]:
                fade[i] -= 1
    LIVE[:] = nxt
    if pop == 0:
        reseed()
        return
    # Age is not part of this. A still life or a blinker repeats the same cells.
    key = _pattern_key()
    if key in HISTORY:
        STILL += 1
    else:
        STILL = 0
        HISTORY.append(key)
        if len(HISTORY) > HISTORY_LIMIT:
            del HISTORY[0]
    if STILL >= REPEAT_LIMIT:
        reseed()


# One vertical strip per color, copied across the three lit columns.
_BLOBS = [b""]
for _fade in reversed(FADE_COLORS):
    _lo, _hi = packed(_fade)
    _BLOBS.append(bytes((_lo, _hi)) * LIT)
for _live in LIVE_COLORS:
    _lo, _hi = packed(_live)
    _BLOBS.append(bytes((_lo, _hi)) * LIT)
COLOR = [0] * CELLS


def _paint_index(i):
    if LIVE[i]:
        age = AGE[i]
        if age <= 1:
            COLOR[i] = 5
        elif age <= 3:
            COLOR[i] = 6
        elif age <= 8:
            COLOR[i] = 7
        elif age <= 16:
            COLOR[i] = 8
        else:
            COLOR[i] = 9
    elif FADE[i]:
        COLOR[i] = FADE[i]
    else:
        COLOR[i] = 0


def advance():
    global NEED_PAUSE, RESUME_AT
    if NEED_PAUSE:
        RESUME_AT = time.monotonic() + PAUSE
        NEED_PAUSE = False
    if time.monotonic() < RESUME_AT:
        return
    step()
    for i in range(CELLS):
        _paint_index(i)


def draw(buf):
    buf[:] = BG_FRAME
    offs = fbutil.COL_OFF
    color = COLOR
    blobs = _BLOBS
    bw = BW
    pitch = PITCH
    lit = LIT
    ox = ORIGIN_X
    for y in range(BH):
        dest = (ORIGIN_Y + y * pitch) << 1
        row = y * bw
        px = ox
        for x in range(bw):
            blob = blobs[color[row + x]]
            if blob:
                span = len(blob)
                for dx in range(lit):
                    base = offs[px + dx] + dest
                    buf[base:base + span] = blob
            px += pitch


reseed()
for _i in range(CELLS):
    _paint_index(_i)

if __name__ == "__main__":
    # Same path as starfield and comet: one full-buffer write, no mmap.
    # Generations are slow. The screen still refreshes between them.
    fbutil.play(draw, advance, step=1.0 / 8.0, fps=28)
