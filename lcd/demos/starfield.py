#!/usr/bin/env python3
# Windows 95 starfield. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/starfield.py

import random

import fbutil

# A 76px-tall bar reads as a blizzard once every star is a blob.
# Points with a short radial streak match the screensaver.
COUNT = 42
CX = (fbutil.W - 1) / 2.0
CY = (fbutil.H - 1) / 2.0
# Distant stars stay bright enough to see. Near stars are pure white.
SHADES = [fbutil.pack(level, level, level) for level in (168, 200, 228, 246, 255)]
LAST = len(SHADES) - 1
WHITE = SHADES[-1]


def make_star(far):
    x = random.uniform(-1, 1)
    y = random.uniform(-1, 1)
    if abs(x) < 0.08 and abs(y) < 0.08:
        x = 0.4 if x >= 0 else -0.4
    z = random.uniform(0.2, 1.0) if far else 1.0
    sx = int(CX + x / z * CX)
    sy = int(CY + y / z * CY)
    return [x, y, z, sx, sy]


STARS = [make_star(True) for _ in range(COUNT)]


def streak(buf, x0, y0, x1, y1, lo, hi, plot):
    dx = x1 - x0
    dy = y1 - y0
    adx = dx if dx >= 0 else -dx
    ady = dy if dy >= 0 else -dy
    span = adx if adx > ady else ady
    if span > 8:
        x0 = x1 - (dx * 8 // span)
        y0 = y1 - (dy * 8 // span)
        dx = x1 - x0
        dy = y1 - y0
        adx = dx if dx >= 0 else -dx
        ady = dy if dy >= 0 else -dy
        span = adx if adx > ady else ady
    if span <= 0:
        plot(buf, x1, y1, lo, hi)
        return
    step_x = 1 if x0 < x1 else -1
    step_y = 1 if y0 < y1 else -1
    err = adx - ady
    x = x0
    y = y0
    for _ in range(span + 1):
        plot(buf, x, y, lo, hi)
        if x == x1 and y == y1:
            return
        twice = err << 1
        if twice > -ady:
            err -= ady
            x += step_x
        if twice < adx:
            err += adx
            y += step_y


def draw(buf, tick):
    buf[:] = fbutil.BLANK
    plot = fbutil.plot
    shades = SHADES
    last = LAST
    white = WHITE
    width = fbutil.W
    height = fbutil.H
    cx = CX
    cy = CY
    for star in STARS:
        x, y, z, px, py = star
        z -= 0.008 + (1.0 - z) * 0.018
        if z <= 0.05:
            star[:] = make_star(False)
            continue
        sx = int(cx + x / z * cx)
        sy = int(cy + y / z * cy)
        if sx < -2 or sy < -2 or sx >= width + 2 or sy >= height + 2:
            star[:] = make_star(False)
            continue
        star[2] = z
        star[3] = sx
        star[4] = sy
        shade = int((1.0 - z) * (1.0 - z) * last)
        lo, hi = shades[shade]
        if z > 0.62:
            plot(buf, sx, sy, lo, hi)
            continue
        dim = shades[shade >> 1]
        streak(buf, px, py, sx, sy, dim[0], dim[1], plot)
        plot(buf, sx, sy, white[0], white[1])
        if z < 0.22:
            plot(buf, sx - 1, sy, white[0], white[1])
            plot(buf, sx + 1, sy, white[0], white[1])
            plot(buf, sx, sy - 1, white[0], white[1])
            plot(buf, sx, sy + 1, white[0], white[1])


if __name__ == "__main__":
    fbutil.run(draw, fps=30)
