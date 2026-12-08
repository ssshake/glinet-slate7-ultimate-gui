#!/usr/bin/env python3
# Color plasma. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/plasma.py

import math

import fbutil

# 4px cells. 2px pinned a core, 8px was the coarse grid. Wave multipliers
# are scaled so the swirls stay the same size.
BLOCK = 4
BW = fbutil.W // BLOCK
BH = fbutil.H // BLOCK

SIN = [int(math.sin(i * math.pi * 2 / 256) * 127) for i in range(256)]
COLORS = []
for i in range(256):
    band = i & 255
    if band < 85:
        r, g, b = 255 - band * 3, band * 3, 40
    elif band < 170:
        u = band - 85
        r, g, b = 20, 255 - u * 3, u * 3
    else:
        u = band - 170
        r, g, b = u * 3, 30, 255 - u * 2
    COLORS.append(fbutil.pack(r, g, b))

RUNS = fbutil.block_runs(COLORS, BLOCK)
# Spatial phase of each cell. Only the time offset changes per frame.
OX = [((lx * BLOCK * 9) // 8) & 255 for lx in range(BW)]
OY = [((ly * BLOCK * 14) // 8) & 255 for ly in range(BH)]
OZ = [
    [((lx * BLOCK * 4 + ly * BLOCK * 6) // 8) & 255 for lx in range(BW)]
    for ly in range(BH)
]
CELLS = [0] * (BW * BH)
TICK = 0


def advance():
    global TICK
    TICK += 1


def draw(buf):
    sin = SIN
    tick = TICK
    t1 = tick & 255
    t2 = (tick * 2) & 255
    ox = OX
    oy = OY
    oz = OZ
    bw = BW
    cells = CELLS
    index = 0
    for ly in range(BH):
        wave_y = sin[(oy[ly] + t2) & 255]
        oz_row = oz[ly]
        for lx in range(bw):
            cells[index] = (
                wave_y
                + sin[(ox[lx] + t1) & 255]
                + sin[(oz_row[lx] + t2) & 255]
            ) & 255
            index += 1
    fbutil.paint_blocks(buf, cells, RUNS, BLOCK)


if __name__ == "__main__":
    fbutil.play(draw, advance, step=1.0 / 30.0, fps=30)
