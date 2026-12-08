#!/usr/bin/env python3
# Windows 95 Mystify. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/mystify.py
#
import fbutil

W = fbutil.W
H = fbutil.H
COUNT = 1
SIDES = 4
# Frozen outlines behind the live quad. A copy is kept every other step,
# so the gap is two moves instead of one.
TRAIL = 8
GAP = 2
HUES = 96


def hsv(hue, level):
    sector = hue // 256
    rest = hue % 256
    down = 255 - rest
    if sector == 0:
        red, green, blue = 255, rest, 0
    elif sector == 1:
        red, green, blue = down, 255, 0
    elif sector == 2:
        red, green, blue = 0, 255, rest
    elif sector == 3:
        red, green, blue = 0, down, 255
    elif sector == 4:
        red, green, blue = rest, 0, 255
    else:
        red, green, blue = 255, 0, down
    return fbutil.pack(
        red * level // 255,
        green * level // 255,
        blue * level // 255,
    )


# Index 0 is the oldest ghost. The last row is the live quad at full color.
COLORS = []
for age in range(TRAIL + 1):
    level = 48 + (age * 207) // TRAIL
    COLORS.append(tuple(hsv(hue * (1536 // HUES), level) for hue in range(HUES)))


def make_shape(seed):
    points = []
    for side in range(SIDES):
        x = 8 + ((seed * 47 + side * 61) % (W - 16))
        y = 4 + ((seed * 19 + side * 23) % (H - 8))
        dx = 2 + ((seed + side) % 3)
        dy = 2 + ((seed * 3 + side) % 2)
        if (seed + side) & 1:
            dx = -dx
        if (seed + side) & 2:
            dy = -dy
        points.append([x, y, dx, dy])
    return points


SHAPES = [make_shape(seed) for seed in range(COUNT)]
HISTORY = [[] for _ in range(COUNT)]
LIVE = [None] * COUNT
TICK = 0


def bounce(points):
    limit_x = W - 1
    limit_y = H - 1
    for point in points:
        x, y, dx, dy = point
        x += dx
        if x < 0:
            x = -x
            dx = -dx
        elif x > limit_x:
            x = limit_x - (x - limit_x)
            dx = -dx
        y += dy
        if y < 0:
            y = -y
            dy = -dy
        elif y > limit_y:
            y = limit_y - (y - limit_y)
            dy = -dy
        point[0] = x
        point[1] = y
        point[2] = dx
        point[3] = dy


def line(buf, x0, y0, x1, y1, lo, hi, offs):
    dx = x1 - x0
    dy = y1 - y0
    adx = dx if dx >= 0 else -dx
    ady = dy if dy >= 0 else -dy
    step_x = 1 if x0 < x1 else -1
    step_y = 1 if y0 < y1 else -1
    err = adx - ady
    while True:
        offset = offs[x0] + (y0 << 1)
        buf[offset] = lo
        buf[offset + 1] = hi
        if x0 == x1 and y0 == y1:
            return
        twice = err << 1
        if twice > -ady:
            err -= ady
            x0 += step_x
        if twice < adx:
            err += adx
            y0 += step_y


def advance():
    global TICK
    TICK += 1
    commit = TICK % GAP == 0
    for shape, points in enumerate(SHAPES):
        previous = LIVE[shape]
        bounce(points)
        corners = tuple((point[0], point[1]) for point in points)
        if commit and previous is not None:
            history = HISTORY[shape]
            history.append(previous)
            if len(history) > TRAIL:
                del history[0]
        LIVE[shape] = corners


def paint(buf, corners, lo, hi, offs, last):
    for side in range(SIDES):
        x0, y0 = corners[side]
        nxt = corners[0 if side == last else side + 1]
        line(buf, x0, y0, nxt[0], nxt[1], lo, hi, offs)


def draw(buf):
    buf[:] = fbutil.BLANK
    offs = fbutil.COL_OFF
    colors = COLORS
    hue = TICK % HUES
    last = SIDES - 1
    for shape, live in enumerate(LIVE):
        if live is None:
            continue
        history = HISTORY[shape]
        base = TRAIL - len(history)
        band = (hue + shape * 40) % HUES
        for age, corners in enumerate(history):
            lo, hi = colors[base + age][band]
            paint(buf, corners, lo, hi, offs, last)
        lo, hi = colors[-1][band]
        paint(buf, live, lo, hi, offs, last)


if __name__ == "__main__":
    fbutil.play(draw, advance, step=1.0 / 20.0, fps=30)
