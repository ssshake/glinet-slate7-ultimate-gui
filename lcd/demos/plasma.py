#!/usr/bin/env python3
# Color plasma. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/plasma.py

import math

import fbutil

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

RUNS = fbutil.block_runs(COLORS)
CELLS = [0] * (fbutil.BW * fbutil.BH)


def draw(buf, tick):
    sin = SIN
    t1 = tick & 255
    t2 = (tick * 2) & 255
    bw = fbutil.BW
    cells = CELLS
    index = 0
    for ly in range(fbutil.BH):
        sy = sin[(ly * 14 + t2) & 255]
        for lx in range(bw):
            value = sy
            value += sin[(lx * 9 + t1) & 255]
            value += sin[(lx * 4 + ly * 6 + t2) & 255]
            cells[index] = value & 255
            index += 1
    fbutil.paint_blocks(buf, cells, RUNS)


if __name__ == "__main__":
    fbutil.run(draw, fps=16)
