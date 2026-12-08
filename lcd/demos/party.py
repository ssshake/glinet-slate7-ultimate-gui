#!/usr/bin/env python3
# Party lights. A few large orbs pulse in place. Touch or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/party.py

import math

import fbutil

W = fbutil.W
H = fbutil.H
R_MIN = 14
R_MAX = 34


def scale(red, green, blue, level):
    return fbutil.pack(
        red * level // 255,
        green * level // 255,
        blue * level // 255,
    )


# Halo, body, core. Cores stay near white so the bar throws light.
LAMPS = (
    ((255, 30, 40), (255, 70, 60), (255, 230, 220)),
    ((20, 255, 60), (80, 255, 120), (230, 255, 230)),
    ((30, 60, 255), (80, 120, 255), (220, 230, 255)),
    ((255, 20, 200), (255, 80, 220), (255, 220, 250)),
    ((255, 140, 0), (255, 190, 40), (255, 250, 210)),
)
LEVELS = (150, 220, 255)


def make_disc(radius, color):
    pair = bytes(color)
    cols = []
    r2 = radius * radius
    for dx in range(-radius, radius + 1):
        span = r2 - dx * dx
        if span < 0:
            continue
        height = int(math.sqrt(span))
        cols.append((dx, -height, pair * (height * 2 + 1)))
    return tuple(cols)


DISCS = {}
for lamp in LAMPS:
    for red, green, blue in lamp:
        for level in LEVELS:
            color = scale(red, green, blue, level)
            for radius in range(R_MIN // 3, R_MAX + 1):
                DISCS[(radius, color)] = make_disc(radius, color)


def disc(radius, color):
    if radius < 2:
        radius = 2
    if radius > R_MAX:
        radius = R_MAX
    got = DISCS.get((radius, color))
    if got is None:
        got = make_disc(radius, color)
        DISCS[(radius, color)] = got
    return got


# One lamp per color, spread across the bar, each with its own pulse.
ORBS = []
for index, lamp in enumerate(LAMPS):
    colors = tuple(scale(red, green, blue, LEVELS[layer]) for layer, (red, green, blue) in enumerate(lamp))
    ORBS.append({
        "x": 30 + index * 56,
        "y": H // 2,
        "phase": index * 50,
        "speed": 3 + (index % 3),
        "colors": colors,
    })

SINE = [int((math.sin(i * math.pi * 2 / 256) + 1) * 127.5) for i in range(256)]


def advance():
    for orb in ORBS:
        orb["phase"] = (orb["phase"] + orb["speed"]) & 255


def stamp(buf, cx, cy, columns, offs):
    width = W
    height = H
    for dx, y0, blob in columns:
        x = cx + dx
        if x < 0 or x >= width:
            continue
        y = cy + y0
        count = len(blob) >> 1
        src = 0
        if y < 0:
            src = -y
            y = 0
        if y >= height:
            continue
        if y + (count - src) > height:
            count = height - y + src
        pixels = count - src
        if pixels <= 0:
            continue
        offset = offs[x] + (y << 1)
        start = src << 1
        buf[offset:offset + (pixels << 1)] = blob[start:start + (pixels << 1)]


def draw(buf):
    buf[:] = fbutil.BLANK
    offs = fbutil.COL_OFF
    sine = SINE
    for orb in ORBS:
        radius = R_MIN + sine[orb["phase"]] * (R_MAX - R_MIN) // 255
        colors = orb["colors"]
        layers = (
            (radius, colors[0]),
            (radius * 2 // 3, colors[1]),
            (radius // 3, colors[2]),
        )
        for size, color in layers:
            stamp(buf, orb["x"], orb["y"], disc(size, color), offs)


if __name__ == "__main__":
    fbutil.play(draw, advance, step=1.0 / 30.0, fps=30)
