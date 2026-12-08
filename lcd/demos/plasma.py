#!/usr/bin/env python3
# Color plasma. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/plasma.py

import math

import fbutil

# 2px cells. The old grid was 8px. Wave multipliers are scaled so the
# swirls stay the same size and just get smoother.
BLOCK = 2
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
    bw = BW
    cells = CELLS
    index = 0
    for ly in range(BH):
        sy = sin[((ly * BLOCK * 14) // 8 + t2) & 255]
        for lx in range(bw):
            value = sy
            value += sin[((lx * BLOCK * 9) // 8 + t1) & 255]
            value += sin[((lx * BLOCK * 4 + ly * BLOCK * 6) // 8 + t2) & 255]
            cells[index] = value & 255
            index += 1
    fbutil.paint_blocks(buf, cells, RUNS, BLOCK)


if __name__ == "__main__":
    fbutil.play(draw, advance, step=1.0 / 30.0, fps=30)
