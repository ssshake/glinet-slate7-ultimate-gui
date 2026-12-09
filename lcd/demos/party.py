#!/usr/bin/env python3
# Addressable LED strip. One row of lamps scrolls a rainbow.
# Touch or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/party.py

import fbutil

W = fbutil.W
H = fbutil.H
COUNT = 24
LAMP_W = 8
LAMP_H = H - 4
GAP = 3
CORE_W = 4
CORE_H = LAMP_H - 8
SPAN = COUNT * LAMP_W + (COUNT - 1) * GAP
ORIGIN_X = (W - SPAN) // 2
ORIGIN_Y = (H - LAMP_H) // 2
CORE_X = (LAMP_W - CORE_W) // 2
CORE_Y = ORIGIN_Y + (LAMP_H - CORE_H) // 2

XS = tuple(ORIGIN_X + i * (LAMP_W + GAP) for i in range(COUNT))


def wheel(pos):
    pos &= 255
    if pos < 85:
        return 255 - pos * 3, pos * 3, 0
    if pos < 170:
        pos -= 85
        return 0, 255 - pos * 3, pos * 3
    pos -= 170
    return pos * 3, 0, 255 - pos * 3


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
for hue in range(256):
    red, green, blue = wheel(hue)
    BODY.append(blob(red, green, blue, LAMP_H))
    core = mix_white(red, green, blue)
    GLOW.append(blob(core[0], core[1], core[2], CORE_H))

STATE = {"hue": 0}


def advance():
    STATE["hue"] = (STATE["hue"] + 3) & 255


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
    hue = STATE["hue"]
    step = 256 // COUNT
    for index in range(COUNT):
        color = (hue + index * step) & 255
        stamp(buf, index, BODY[color], GLOW[color], offs)


if __name__ == "__main__":
    fbutil.play(draw, advance, step=1.0 / 30.0, fps=30)
