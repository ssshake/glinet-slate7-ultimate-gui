#!/usr/bin/env python3
# Addressable LED strip. A white head runs the row and leaves a cyan tail.
# Touch or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/comet.py

import fbutil

W = fbutil.W
H = fbutil.H
COUNT = 24
LAMP_W = 8
LAMP_H = H - 4
GAP = 3
CORE_W = 4
CORE_H = LAMP_H - 8
TAIL = 8
SPAN = COUNT * LAMP_W + (COUNT - 1) * GAP
ORIGIN_X = (W - SPAN) // 2
ORIGIN_Y = (H - LAMP_H) // 2
CORE_X = (LAMP_W - CORE_W) // 2
CORE_Y = ORIGIN_Y + (LAMP_H - CORE_H) // 2

XS = tuple(ORIGIN_X + i * (LAMP_W + GAP) for i in range(COUNT))


def mix_white(red, green, blue):
    return (
        (red + 255) // 2,
        (green + 255) // 2,
        (blue + 255) // 2,
    )


def blob(red, green, blue, height):
    return bytes(fbutil.pack(red, green, blue)) * height


BODY = []
GLOW = []
for step in range(TAIL + 1):
    level = 255 * (TAIL - step) // TAIL
    red = 40 * level // 255
    green = 210 * level // 255
    blue = 255 * level // 255
    if step == 0:
        red, green, blue = 255, 255, 255
    BODY.append(blob(red, green, blue, LAMP_H))
    core = mix_white(red, green, blue)
    GLOW.append(blob(core[0], core[1], core[2], CORE_H))

STATE = {"head": 0}


def advance():
    STATE["head"] += 1
    if STATE["head"] >= COUNT + TAIL:
        STATE["head"] = 0


def stamp(buf, index, body, glow, offs):
    x = XS[index]
    yoff = ORIGIN_Y << 1
    span = LAMP_H << 1
    for dx in range(LAMP_W):
        offset = offs[x + dx] + yoff
        buf[offset:offset + span] = body
    cx = x + CORE_X
    coff = CORE_Y << 1
    cspan = CORE_H << 1
    for dx in range(CORE_W):
        offset = offs[cx + dx] + coff
        buf[offset:offset + cspan] = glow


def draw(buf):
    buf[:] = fbutil.BLANK
    offs = fbutil.COL_OFF
    head = STATE["head"]
    for index in range(COUNT):
        behind = head - index
        if behind < 0 or behind > TAIL:
            continue
        stamp(buf, index, BODY[behind], GLOW[behind], offs)


if __name__ == "__main__":
    fbutil.play(draw, advance, step=1.0 / 30.0, fps=30)
