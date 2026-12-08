#!/usr/bin/env python3
# Windows 95 Mystify. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/mystify.py
#
# The panel update is a blocking write of the whole buffer. Drawing the next
# frame happens on the other buffer while that write is still in progress.
# There is no extra sleep after a slow frame. A frame that finishes early
# waits only the leftover time up to 60fps.

import mmap
import os
import queue
import signal
import sys
import threading
import time

import fbutil

W = fbutil.W
H = fbutil.H
COUNT = 2
SIDES = 4
TRAIL = 3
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


# Oldest outline is dim. The newest outline is full color.
COLORS = []
for age in range(TRAIL):
    level = 48 + age * (207 // (TRAIL - 1))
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
        history = HISTORY[shape]
        history.append(tuple((point[0], point[1]) for point in points))
        if len(history) > TRAIL:
            del history[0]
        base = TRAIL - len(history)
        for age, corners in enumerate(history):
            lo, hi = colors[base + age][(hue + shape * 40) % HUES]
            for side in range(SIDES):
                x0, y0 = corners[side]
                x1, y1 = corners[0 if side == last else side + 1]
                line(buf, x0, y0, x1, y1, lo, hi, offs)


def prime_left_column():
    # Same one-shot clear the marquee runs before it starts writing frames.
    # Without this flush, later full-buffer writes leave the left column stale.
    with open(fbutil.FB_DEV, "r+b") as fb:
        mm = mmap.mmap(fb.fileno(), fbutil.FB_BYTES)
        mm[:] = fbutil.BLANK
        mm.flush()
        mm.close()


def present(fd, buf):
    data = memoryview(buf)
    try:
        os.lseek(fd, 0, os.SEEK_SET)
    except OSError:
        pass
    pos = 0
    end = len(data)
    while pos < end:
        wrote = os.write(fd, data[pos:])
        if wrote <= 0:
            return
        pos += wrote


def play():
    interval = 1.0 / 60.0
    stop = threading.Event()

    def handle(signum, frame):
        stop.set()

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)
    try:
        fbutil.gl_screen("stop")
        threading.Thread(target=fbutil.watch_touch, args=(stop,), daemon=True).start()
        stop.wait(1.0)
        if stop.is_set():
            return
        prime_left_column()
        buffers = (bytearray(fbutil.FB_BYTES), bytearray(fbutil.FB_BYTES))
        jobs = queue.Queue(maxsize=1)
        fd = os.open(fbutil.FB_DEV, os.O_RDWR)

        def writer():
            while True:
                item = jobs.get()
                try:
                    if item is None:
                        return
                    present(fd, item)
                except OSError as exc:
                    sys.stderr.write("mystify write failed: %s\n" % exc)
                    stop.set()
                finally:
                    jobs.task_done()

        threading.Thread(target=writer, daemon=True).start()
        tick = 0
        draw_i = 0
        frames = 0
        stamp = time.monotonic()
        try:
            while not stop.is_set():
                start = time.monotonic()
                buf = buffers[draw_i]
                draw(buf, tick)
                jobs.join()
                if stop.is_set():
                    break
                jobs.put(buf)
                draw_i ^= 1
                tick += 1
                frames += 1
                now = time.monotonic()
                if now - stamp >= 2.0:
                    rate = "%.1f\n" % (frames / (now - stamp))
                    sys.stderr.write("mystify %s fps\n" % rate.strip())
                    sys.stderr.flush()
                    try:
                        with open("/tmp/mystify.fps", "w") as handle:
                            handle.write(rate)
                    except OSError:
                        pass
                    frames = 0
                    stamp = now
                remain = interval - (now - start)
                if remain > 0:
                    stop.wait(remain)
        finally:
            jobs.join()
            jobs.put(None)
            jobs.join()
            os.close(fd)
    finally:
        fbutil.gl_screen("start")


if __name__ == "__main__":
    play()
