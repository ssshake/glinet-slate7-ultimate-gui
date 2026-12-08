#!/usr/bin/env python3
# Windows 95 Mystify. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/mystify.py

import fbutil

W = fbutil.W
H = fbutil.H
COUNT = 1
SIDES = 4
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


COLORS = tuple(hsv(hue * (1536 // HUES), 255) for hue in range(HUES))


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


def draw(buf, tick):
    buf[:] = fbutil.BLANK
    offs = fbutil.COL_OFF
    colors = COLORS
    hue = tick % HUES
    last = SIDES - 1
    for shape, points in enumerate(SHAPES):
        bounce(points)
        lo, hi = colors[(hue + shape * 40) % HUES]
        for side in range(SIDES):
            x0, y0 = points[side][0], points[side][1]
            nxt = points[0 if side == last else side + 1]
            line(buf, x0, y0, nxt[0], nxt[1], lo, hi, offs)


if __name__ == "__main__":
    fbutil.run(draw, fps=20)
