#!/usr/bin/env python3
# Event screen for the Slate 7 bar. Touch SHUT DOWN to power off the Pi.
# The side switch swaps this screen with gl_screen.
#   python3 /root/dagganet/lcd/ui.py
#   python3 /root/dagganet/lcd/ui.py --debug

import fcntl
import os
import signal
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "demos"))

import fbutil
import text_marquee

W = fbutil.W
H = fbutil.H
SCALE = 2
EV_KEY = 1
EV_ABS = 3
EV_SYN = 0
ABS_X = 0x00
ABS_Y = 0x01
ABS_MT_X = 0x35
ABS_MT_Y = 0x36
ABS_MT_TRACKING_ID = 0x39
BTN_TOUCH = 0x14A
EVENT = struct.Struct("QQHHi")
ABSINFO = struct.Struct("iiiiii")
SWITCH = "--switch" in sys.argv
DEBUG = "--debug" in sys.argv
MIRROR_X = "--flip-x" in sys.argv
SHUTDOWN = "/root/dagganet/pi/shutdown.sh"

WHITE = (255, 255, 255)
STATUS = (190, 225, 255)
RED = (150, 28, 28)
SLATE = (32, 40, 54)


def ioc_read(nr, size):
    return (2 << 30) | (size << 16) | (ord("E") << 8) | nr


def read_axis(fd, axis):
    try:
        raw = fcntl.ioctl(fd, ioc_read(0x40 + axis, ABSINFO.size), b"\0" * ABSINFO.size)
    except OSError:
        return 0, 1
    _value, minimum, maximum, _fuzz, _flat, _resolution = ABSINFO.unpack(raw)
    if maximum <= minimum:
        return 0, 1
    return minimum, maximum


def fill(buf, x, y, w, h, color):
    if w <= 0 or h <= 0:
        return
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return
    pair = bytes(fbutil.pack(color[0], color[1], color[2]))
    blob = pair * (y1 - y0)
    span = (y1 - y0) << 1
    offs = fbutil.COL_OFF
    for xx in range(x0, x1):
        offset = offs[xx] + (y0 << 1)
        buf[offset:offset + span] = blob


def text_width(text):
    width = 0
    gap = SCALE
    for ch in text:
        if ch == " ":
            width += 4 * SCALE
            continue
        pattern = text_marquee.pattern_for(ch)
        if not pattern:
            continue
        width += len(pattern.split()) * SCALE + gap
    return width


def blit(buf, text, x, y, color):
    gap = SCALE
    for ch in text:
        if ch == " ":
            x += 4 * SCALE
            continue
        pattern = text_marquee.pattern_for(ch)
        if not pattern:
            continue
        for bits in pattern.split():
            for row, bit in enumerate(bits):
                if bit != "1":
                    continue
                fill(buf, x, y + row * SCALE, SCALE, SCALE, color)
            x += SCALE
        x += gap
    return x


def center_text(buf, text, box, color):
    x, y, w, h = box
    tw = text_width(text)
    th = 7 * SCALE
    blit(buf, text, x + max(0, (w - tw) // 2), y + max(0, (h - th) // 2), color)


def bright(color):
    return tuple(min(255, channel + 80) for channel in color)


class Screen(object):
    def __init__(self):
        self.page = "home"
        self.status = "PI 10.0.4.2"
        self.pressed = None

    def buttons(self):
        top = 20
        height = H - top - 4
        gap = 8
        width = (W - 12 - gap) // 2
        left = (6, top, width, height)
        right = (6 + width + gap, top, width, height)
        if self.page == "confirm":
            return (
                ("yes", "YES", RED, left),
                ("no", "NO", SLATE, right),
            )
        return (
            ("down", "SHUT DOWN", RED, left),
            ("test", "TEST", SLATE, right),
        )

    def paint(self, buf):
        buf[:] = fbutil.BLANK
        title = "SHUT DOWN THE PI?" if self.page == "confirm" else self.status
        tw = text_width(title)
        blit(buf, title, max(4, (W - tw) // 2), 3, STATUS)
        for name, label, color, box in self.buttons():
            fill(buf, box[0], box[1], box[2], box[3], bright(color) if name == self.pressed else color)
            center_text(buf, label, box, WHITE)

    def hit(self, x, y):
        for name, _label, _color, box in self.buttons():
            bx, by, bw, bh = box
            if bx <= x < bx + bw and by <= y < by + bh:
                return name
        return None


def present(fd, buf):
    fbutil._present(fd, buf)


def shutdown_pi(screen, fd, buf):
    screen.page = "home"
    screen.status = "SENDING"
    screen.pressed = None
    screen.paint(buf)
    present(fd, buf)
    try:
        status = subprocess.call([SHUTDOWN])
    except OSError:
        status = 1
    screen.status = "SENT" if status == 0 else "FAILED"


def act(name, screen, fd, buf, x, y, raw_x, raw_y):
    if name == "down":
        screen.page = "confirm"
        return
    if name == "no":
        screen.page = "home"
        return
    if name == "yes":
        shutdown_pi(screen, fd, buf)
        return
    if name == "test":
        screen.page = "home"
        screen.status = "T M%d %d R%d %d" % (x, y, raw_x, raw_y)


def map_point(raw_x, raw_y):
    # This panel is 76x284 in memory and rotated 90 degrees on the bar.
    # GL.iNet's evdev setup for it swaps the axes, then maps touch Y from
    # 283 at the visual left edge down to 0 at the right, and touch X from
    # 0 at the top to 75 at the bottom.
    x = (283 - raw_y) * (W - 1) // 283
    y = raw_x * (H - 1) // 75
    if MIRROR_X:
        x = W - 1 - x
    if x < 0:
        x = 0
    elif x >= W:
        x = W - 1
    if y < 0:
        y = 0
    elif y >= H:
        y = H - 1
    return x, y


def wait_for_gl_screen():
    # The init script returns while the process is still painting.
    for _ in range(20):
        if subprocess.call(
            ["pidof", "gl_screen"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) != 0:
            break
        time.sleep(0.5)
    time.sleep(1)


def main():
    stop = False
    caught = None

    def handle(signum, _frame):
        nonlocal stop, caught
        stop = True
        caught = signum

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)
    if not SWITCH:
        fbutil.gl_screen("stop")
    wait_for_gl_screen()
    fbutil.prime_left_column()
    screen = Screen()
    buf = bytearray(fbutil.FB_BYTES)
    fd = os.open(fbutil.FB_DEV, os.O_RDWR)
    touch = os.open(fbutil.TOUCH_DEV, os.O_RDONLY)
    x_axis = read_axis(touch, ABS_X)
    y_axis = read_axis(touch, ABS_Y)
    mt_x = read_axis(touch, ABS_MT_X)
    mt_y = read_axis(touch, ABS_MT_Y)
    if DEBUG:
        sys.stderr.write("axis x=%s y=%s mt=%s %s\n" % (x_axis, y_axis, mt_x, mt_y))
    screen.paint(buf)
    present(fd, buf)
    # A last stock frame can still be in flight. Draw again after it lands.
    time.sleep(1)
    if not stop:
        screen.paint(buf)
        present(fd, buf)
    pending_x = None
    pending_y = None
    down = False
    held = None
    try:
        while not stop:
            try:
                data = os.read(touch, EVENT.size * 16)
            except InterruptedError:
                break
            except OSError:
                break
            if not data:
                break
            view = data
            while len(view) >= EVENT.size:
                _sec, _usec, kind, code, value = EVENT.unpack_from(view)
                view = view[EVENT.size:]
                if kind == EV_ABS and code in (ABS_X, ABS_MT_X):
                    pending_x = value
                elif kind == EV_ABS and code in (ABS_Y, ABS_MT_Y):
                    pending_y = value
                elif kind == EV_ABS and code == ABS_MT_TRACKING_ID:
                    down = value >= 0
                elif kind == EV_KEY and code == BTN_TOUCH:
                    down = value != 0
                elif kind == EV_SYN and code == 0:
                    if pending_x is None or pending_y is None:
                        continue
                    x, y = map_point(pending_x, pending_y)
                    if DEBUG:
                        sys.stderr.write(
                            "touch raw %s %s -> %s %s down=%s\n"
                            % (pending_x, pending_y, x, y, down)
                        )
                    name = screen.hit(x, y) if down else None
                    if down:
                        if held != name:
                            held = name
                            screen.pressed = name
                            screen.paint(buf)
                            present(fd, buf)
                    else:
                        chosen = held
                        held = None
                        screen.pressed = None
                        if chosen and chosen == screen.hit(x, y):
                            act(chosen, screen, fd, buf, x, y, pending_x, pending_y)
                        elif screen.page == "home":
                            screen.status = "M%d %d R%d %d" % (x, y, pending_x, pending_y)
                        screen.paint(buf)
                        present(fd, buf)
    finally:
        os.close(touch)
        os.close(fd)
        if caught == signal.SIGINT and not SWITCH:
            fbutil.gl_screen("start")


if __name__ == "__main__":
    main()
