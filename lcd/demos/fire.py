#!/usr/bin/env python3
# Rising fire, drawn as chunky pixels. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/fire.py

import fbutil

PW = fbutil.BW
PH = fbutil.BH
HEAT = [0] * (PW * PH)
NOISE = [(i * 47 + 13) & 255 for i in range(1024)]
# 0 is black. Higher indexes climb through red, orange, yellow, white.
FIRE = [
    (0, 0, 0),
    (50, 0, 0),
    (110, 0, 0),
    (180, 0, 0),
    (240, 20, 0),
    (255, 70, 0),
    (255, 130, 0),
    (255, 190, 0),
    (255, 230, 40),
    (255, 255, 140),
    (255, 255, 220),
    (255, 255, 255),
]
RUNS = fbutil.block_runs([fbutil.pack(r, g, b) for r, g, b in FIRE])
HOT = len(FIRE) - 1


def draw(buf, tick):
    heat = HEAT
    noise = NOISE
    bottom = (PH - 1) * PW
    for x in range(PW):
        roll = noise[(x * 3 + tick) & 1023]
        if roll > 150:
            heat[bottom + x] = HOT
        elif roll > 70:
            heat[bottom + x] = HOT - 3
        else:
            heat[bottom + x] = 0
    y = PH - 2
    while y >= 0:
        row = y * PW
        below = row + PW
        for x in range(PW):
            drift = (noise[(x + y + tick) & 1023] % 3) - 1
            src = x + drift
            if src < 0:
                src = 0
            elif src >= PW:
                src = PW - 1
            value = heat[below + src] - 2
            if noise[(x * 5 + y + tick) & 1023] & 1:
                value -= 1
            if value < 0:
                value = 0
            heat[row + x] = value
        y -= 1
    fbutil.paint_blocks(buf, heat, RUNS)


if __name__ == "__main__":
    fbutil.run(draw, fps=16)
