# Framebuffer helpers for the Slate 7 bar.
# Memory row 0 is the visual right edge. Row 282 is the visual left edge.
# Row 283 is unused. Pixel 0 inside a row is the top. mmap flush is what
# actually updates the left column.

import mmap
import os
import signal
import subprocess
import threading
import time

W = 283
H = 76
STRIDE = 152
FB_BYTES = 284 * STRIDE
FB_DEV = "/dev/fb0"
TOUCH_DEV = "/dev/input/event0"
BLANK = bytes(FB_BYTES)
COL_OFF = tuple((282 - x) * STRIDE for x in range(W))


def pack(r, g, b):
    value = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | ((b & 0xF8) >> 3)
    return value & 0xFF, (value >> 8) & 0xFF


def plot(buf, x, y, lo, hi):
    if x < 0 or y < 0 or x >= W or y >= H:
        return
    offset = COL_OFF[x] + (y << 1)
    buf[offset] = lo
    buf[offset + 1] = hi


def gl_screen(action):
    subprocess.call(
        ["/etc/init.d/gl_screen", action],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def watch_touch(stop):
    if not os.path.exists(TOUCH_DEV):
        return
    try:
        fd = os.open(TOUCH_DEV, os.O_RDONLY)
    except OSError:
        return
    try:
        while not stop.is_set():
            try:
                data = os.read(fd, 64)
            except InterruptedError:
                continue
            except OSError:
                return
            if not data:
                return
            time.sleep(0.2)
            stop.set()
            return
    finally:
        os.close(fd)


def run(draw, fps=30):
    delay = 1.0 / fps
    stop = threading.Event()

    def handle(signum, frame):
        stop.set()

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)
    try:
        gl_screen("stop")
        threading.Thread(target=watch_touch, args=(stop,), daemon=True).start()
        stop.wait(1.0)
        if stop.is_set():
            return
        buf = bytearray(FB_BYTES)
        tick = 0
        with open(FB_DEV, "r+b") as fb:
            mm = mmap.mmap(fb.fileno(), FB_BYTES)
            try:
                while not stop.is_set():
                    draw(buf, tick)
                    tick += 1
                    mm[:] = buf
                    mm.flush()
                    stop.wait(delay)
            finally:
                mm.close()
    finally:
        gl_screen("start")
