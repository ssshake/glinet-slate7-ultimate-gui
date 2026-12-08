#!/usr/bin/env python3
# Flight down a striped tunnel. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/tunnel.py

import math

import fbutil

COLORS = []
for i in range(256):
    if i < 48:
        COLORS.append(fbutil.pack(0, 0, 20))
    else:
        wave = i
        COLORS.append(fbutil.pack((wave * 3) & 255, (80 + wave) & 255, (180 + wave * 2) & 255))

RUNS = fbutil.block_runs(COLORS)
CELLS = [0] * (fbutil.BW * fbutil.BH)
CX = (fbutil.BW - 1) / 2.0
CY = (fbutil.BH - 1) / 2.0
SAMPLES = []
for ly in range(fbutil.BH):
    dy = ly - CY
    for lx in range(fbutil.BW):
        dx = (lx - CX) * (fbutil.BH / float(fbutil.BW))
        dist = math.hypot(dx, dy)
        if dist < 0.45:
            dist = 0.45
        angle = math.atan2(dy, dx)
        SAMPLES.append((int(28.0 / dist), int((angle + math.pi) * 8 / math.pi) & 15))


def draw(buf, tick):
    shift = tick * 3
    cells = CELLS
    for index, (depth, ang) in enumerate(SAMPLES):
        ring = (depth + shift) & 15
        if ring < 4:
            cells[index] = 0
        else:
            cells[index] = (depth + shift + ang * 10) & 255
    fbutil.paint_blocks(buf, cells, RUNS)


if __name__ == "__main__":
    fbutil.run(draw, fps=16)
