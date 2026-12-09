#!/usr/bin/env python3
# Event screen for the Slate 7 bar. Touch SHUT DOWN to power off the Pi.
# The side switch swaps this screen with gl_screen.
#   python3 /root/dagganet/lcd/ui.py
#   python3 /root/dagganet/lcd/ui.py --debug

import fcntl
import glob
import math
import os
import select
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

INK = (10, 0, 20)
TITLE = (255, 245, 60)
BG = (80, 0, 120)
PINK = (255, 30, 170)
CYAN = (0, 220, 255)
YELLOW = (255, 220, 0)
LIME = (160, 255, 0)
ORANGE = (255, 110, 0)
FAN_SPEEDS = (0, 20, 40, 60, 80, 100)


def fan_pwm(percent):
    return int(math.ceil(percent * 255 / 100.0))


# Warm at 0% through a light neutral into cold at 100%.
FAN_STOPS = (
    (232, 84, 16),
    (244, 146, 28),
    (250, 206, 140),
    (148, 198, 232),
    (40, 128, 220),
    (16, 72, 196),
)
FAN_BG = (16, 20, 36)


def fan_color(index):
    return FAN_STOPS[index]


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


def range_color(t):
    pos = t * len(FAN_STOPS) - 0.5
    if pos <= 0:
        return FAN_STOPS[0]
    last = len(FAN_STOPS) - 1
    if pos >= last:
        return FAN_STOPS[last]
    index = int(pos)
    local = pos - index
    left = FAN_STOPS[index]
    right = FAN_STOPS[index + 1]
    return tuple(int(left[i] + (right[i] - left[i]) * local) for i in range(3))


def fill_vgrad(buf, x, y, w, h, top, bottom):
    if w <= 0 or h <= 0:
        return
    last = max(1, h - 1)
    for row in range(h):
        t = row / float(last)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        fill(buf, x, y + row, w, 1, color)


def fill_range(buf, x, y, w, h):
    if w <= 0 or h <= 0:
        return
    offs = fbutil.COL_OFF
    span = h << 1
    for dx in range(w):
        xx = x + dx
        if xx < 0 or xx >= W or y < 0 or y + h > H:
            continue
        color = range_color(dx / float(max(1, w - 1)))
        pair = bytes(fbutil.pack(color[0], color[1], color[2]))
        offset = offs[xx] + (y << 1)
        buf[offset:offset + span] = pair * h


def text_width(text, scale=SCALE):
    width = 0
    gap = scale
    for ch in text:
        if ch == " ":
            width += 4 * scale
            continue
        pattern = text_marquee.pattern_for(ch)
        if not pattern:
            continue
        width += len(pattern.split()) * scale + gap
    return width


def blit(buf, text, x, y, color, scale=SCALE):
    gap = scale
    for ch in text:
        if ch == " ":
            x += 4 * scale
            continue
        pattern = text_marquee.pattern_for(ch)
        if not pattern:
            continue
        for bits in pattern.split():
            for row, bit in enumerate(bits):
                if bit != "1":
                    continue
                fill(buf, x, y + row * scale, scale, scale, color)
            x += scale
        x += gap
    return x


def center_text(buf, text, box, color, scale=None):
    lines = text.split()
    if not lines:
        return
    x, y, w, h = box
    if scale is None:
        scale = SCALE
        if any(text_width(line, SCALE) > w - 4 for line in lines):
            scale = 1
    line_h = 7 * scale
    leading = 2
    block = len(lines) * line_h + (len(lines) - 1) * leading
    ty = y + max(0, (h - block) // 2)
    for line in lines:
        tw = text_width(line, scale)
        blit(buf, line, x + (w - tw) // 2, ty, color, scale)
        ty += line_h + leading


def center_line(buf, text, box, color, scale):
    x, y, w, h = box
    tw = text_width(text, scale)
    th = 7 * scale
    blit(buf, text, x + (w - tw) // 2, y + max(0, (h - th) // 2), color, scale)


def lift(color):
    return tuple(min(255, channel + 50) for channel in color)


class Screen(object):
    def __init__(self):
        self.page = "home"
        self.status = ""
        self.pressed = None
        self.idle_on = idle_running()
        self.fan_stock = True
        self.fan_duty = 0
        self.cpu_c = None
        self.rpm = None

    def buttons(self):
        if self.page == "confirm":
            top = 18
            height = H - top - 2
            gap = 4
            width = (W - 4 - gap) // 2
            return (
                ("yes", "YES", LIME, (2, top, width, height)),
                ("no", "NO", ORANGE, (2 + width + gap, top, width, height)),
            )
        if self.page == "fan":
            return self.fan_buttons()
        margin = 2
        gap = 3
        cell_w = (W - margin * 2 - gap * 3) // 4
        cell_h = (H - margin * 2 - gap) // 2
        def cell(col, row):
            return (
                margin + col * (cell_w + gap),
                margin + row * (cell_h + gap),
                cell_w,
                cell_h,
            )
        label = self.status if self.status else "SHUTDOWN PI"
        idle_label = "SCREEN SAVER ON" if self.idle_on else "SCREEN SAVER OFF"
        idle_color = LIME if self.idle_on else ORANGE
        return (
            ("down", label, PINK, cell(0, 0)),
            ("marquee", "MARQUEE", CYAN, cell(1, 0)),
            ("matrix", "MATRIX", YELLOW, cell(2, 0)),
            ("starfield", "STARFIELD", (255, 80, 220), cell(3, 0)),
            ("fan", "FAN", (0, 180, 255), cell(0, 1)),
            ("plasma", "PLASMA", ORANGE, cell(1, 1)),
            ("mystify", "MYSTIFY", (120, 80, 255), cell(2, 1)),
            ("idle", idle_label, idle_color, cell(3, 1)),
        )

    def fan_buttons(self):
        margin = 2
        gap = 3
        top = 18
        height = (H - top - margin - gap) // 2
        bar_x = margin
        bar_w = W - margin * 2
        speed_w = bar_w // 6
        extra = bar_w - speed_w * 6
        def speed_cell(col):
            width = speed_w + (1 if col >= 6 - extra else 0)
            x = bar_x + col * speed_w + max(0, col - (6 - extra))
            return (x, top, width, height)
        stock_label = "STOCK ON" if self.fan_stock else "STOCK OFF"
        stock_color = (52, 118, 186) if self.fan_stock else (214, 112, 36)
        wide = (W - margin * 2 - gap) // 2
        y2 = top + height + gap
        buttons = []
        for col, percent in enumerate(FAN_SPEEDS):
            pwm = fan_pwm(percent)
            buttons.append((
                "s%d" % pwm,
                "%d%%" % percent,
                fan_color(col),
                speed_cell(col),
            ))
        buttons.append(("stock", stock_label, stock_color, (margin, y2, wide, height)))
        buttons.append((
            "fanback",
            "BACK",
            (58, 66, 96),
            (margin + wide + gap, y2, wide, height),
        ))
        return tuple(buttons)

    def paint_fan(self, buf):
        fill(buf, 0, 0, W, H, FAN_BG)
        if self.cpu_c is None:
            temp = "--C"
        else:
            temp = "%dC" % self.cpu_c
        if self.rpm is None:
            rpm = "RPM --"
        else:
            rpm = "%d RPM" % self.rpm
        title = temp + "  " + rpm
        blit(buf, title, max(2, (W - text_width(title)) // 2), 2, (214, 222, 236))
        speeds = []
        others = []
        for name, label, color, box in self.buttons():
            if name.startswith("s") and name[1:].isdigit():
                speeds.append((name, label, color, box))
            else:
                others.append((name, label, color, box))
        if speeds:
            x0 = speeds[0][3][0]
            y0 = speeds[0][3][1]
            bar_w = speeds[-1][3][0] + speeds[-1][3][2] - x0
            bar_h = speeds[0][3][3]
            fill_range(buf, x0, y0, bar_w, bar_h)
        for name, label, color, box in speeds:
            index = FAN_SPEEDS.index(int(label[:-1]))
            x, y, w, h = box
            pressed = name == self.pressed
            chosen = (not self.fan_stock and name == "s%d" % self.fan_duty)
            if pressed:
                fill(buf, x, y, w, h, (8, 10, 16))
            if chosen:
                ink = (40, 230, 60) if index < 3 else (255, 40, 180)
            elif pressed:
                ink = (255, 255, 255)
            else:
                ink = (90, 52, 28) if index < 4 else (186, 206, 228)
            center_text(buf, label, box, ink, SCALE)
        for name, label, color, box in others:
            x, y, w, h = box
            if name == self.pressed:
                fill(buf, x, y, w, h, (255, 255, 255))
                fill(buf, x + 3, y + 3, w - 6, h - 6, (8, 10, 16))
                center_line(buf, label, box, (255, 255, 255), SCALE)
            else:
                fill(buf, x, y, w, h, color)
                center_line(buf, label, box, (244, 246, 252), SCALE)

    def paint_home(self, buf):
        fill(buf, 0, 0, W, H, (16, 17, 20))
        shows = ("marquee", "matrix", "starfield", "plasma", "mystify")
        for name, label, _color, box in self.buttons():
            x, y, w, h = box
            pressed = name == self.pressed
            if pressed:
                fill(buf, x, y, w, h, (8, 10, 16))
                ink = (255, 255, 255)
            elif name == "down":
                fill_vgrad(buf, x, y, w, h, (186, 52, 46), (112, 22, 26))
                ink = (255, 236, 232)
            elif name == "idle" and self.idle_on:
                fill_vgrad(buf, x, y, w, h, (72, 196, 64), (28, 110, 40))
                ink = (236, 255, 232)
            elif name == "idle":
                fill_vgrad(buf, x, y, w, h, (176, 104, 36), (104, 52, 22))
                ink = (255, 236, 214)
            elif name in shows:
                fill_vgrad(buf, x, y, w, h, (78, 138, 150), (32, 72, 86))
                ink = (236, 238, 242)
            else:
                fill_vgrad(buf, x, y, w, h, (70, 74, 84), (32, 34, 40))
                ink = (220, 224, 232)
            text_scale = 1 if name in ("down", "fan", "idle") else None
            center_text(buf, label, box, ink, text_scale)
        return

    def paint_confirm(self, buf):
        fill(buf, 0, 0, W, H, (16, 17, 20))
        title = "SHUT DOWN THE PI?"
        tw = text_width(title)
        blit(buf, title, max(2, (W - tw) // 2), 2, (220, 224, 232))
        for name, label, _color, box in self.buttons():
            x, y, w, h = box
            if name == self.pressed:
                fill(buf, x, y, w, h, (8, 10, 16))
                ink = (255, 255, 255)
            elif name == "yes":
                fill_vgrad(buf, x, y, w, h, (186, 52, 46), (112, 22, 26))
                ink = (255, 236, 232)
            else:
                fill_vgrad(buf, x, y, w, h, (70, 74, 84), (32, 34, 40))
                ink = (220, 224, 232)
            center_text(buf, label, box, ink, SCALE)

    def paint(self, buf):
        if self.page == "fan":
            self.paint_fan(buf)
            return
        if self.page == "home":
            self.paint_home(buf)
            return
        self.paint_confirm(buf)

    def hit(self, x, y):
        for name, _label, _color, box in self.buttons():
            bx, by, bw, bh = box
            if bx <= x < bx + bw and by <= y < by + bh:
                return name
        return None


def present(fd, buf):
    fbutil._present(fd, buf)


def paint_wait(buf, tick):
    bg = (18, 22, 28)
    fill(buf, 0, 0, W, H, bg)
    label = "PLEASE WAIT"
    width = text_width(label)
    blit(buf, label, max(4, (W - width) // 2), 22, (170, 186, 198))
    track_w = 140
    track_x = (W - track_w) // 2
    track_y = 48
    fill(buf, track_x, track_y, track_w, 6, (36, 42, 50))
    mark = 28
    travel = track_w - mark
    pos = (tick * 8) % (travel * 2)
    if pos > travel:
        pos = travel * 2 - pos
    fill(buf, track_x + pos, track_y, mark, 6, (120, 150, 170))


def play_wait(fd, seconds=1.4):
    buf = bytearray(fbutil.FB_BYTES)
    tick = 0
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        paint_wait(buf, tick)
        tick += 1
        present(fd, buf)
        try:
            time.sleep(0.05)
        except InterruptedError:
            continue


def show_loading(fd, buf):
    label = "LOADING..."
    tw = text_width(label)
    th = 7 * SCALE
    pad = 6
    bw = tw + pad * 2
    bh = th + pad * 2
    x = max(0, (W - bw) // 2)
    y = max(0, (H - bh) // 2)
    fill(buf, x, y, bw, bh, (20, 0, 30))
    blit(buf, label, x + pad, y + pad, (255, 230, 0))
    present(fd, buf)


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


IDLE_CONF = "/etc/dagganet-idle.conf"
IDLE_PID = "/var/run/dagganet-idle.pid"
IDLE_DAEMON = os.path.join(HERE, "idle_daemon.sh")


def idle_running():
    try:
        return subprocess.call(
            ["pgrep", "-f", "/root/dagganet/lcd/idle_daemon[.]sh"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) == 0
    except OSError:
        return False


def write_idle_enabled(on):
    lines = []
    try:
        with open(IDLE_CONF, "r") as handle:
            lines = handle.read().splitlines()
    except OSError:
        lines = []
    value = "enabled=1" if on else "enabled=0"
    found = False
    out = []
    for line in lines:
        if line.startswith("enabled="):
            out.append(value)
            found = True
        else:
            out.append(line)
    if not found:
        out.insert(0, value)
    try:
        with open(IDLE_CONF, "w") as handle:
            handle.write("\n".join(out) + "\n")
    except OSError:
        pass


def toggle_idle(screen):
    on = not screen.idle_on
    write_idle_enabled(on)
    if on:
        subprocess.call(
            [
                "start-stop-daemon", "-S", "-b", "-m",
                "-p", IDLE_PID, "-x", "/bin/sh", "--", IDLE_DAEMON,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        subprocess.call(
            ["start-stop-daemon", "-K", "-p", IDLE_PID],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            out = subprocess.check_output(
                ["pgrep", "-f", "/root/dagganet/lcd/idle_daemon[.]sh"],
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError):
            out = b""
        for part in out.split():
            try:
                os.kill(int(part), 15)
            except (OSError, ValueError):
                pass
        try:
            os.unlink(IDLE_PID)
        except OSError:
            pass
    screen.idle_on = idle_running() if on else False


FAN_OVERRIDE = os.path.join(os.path.dirname(HERE), "fan", "fan_override.sh")
FAN_PWM = "/etc/dagganet-fan-pwm"
FAN_HOLD_PID = "/var/run/dagganet-fanhold.pid"


def read_cpu_c():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as handle:
            return int(handle.read().strip()) // 1000
    except (OSError, ValueError):
        return None


def read_rpm():
    for path in sorted(glob.glob("/sys/class/hwmon/hwmon*/fan*_input")):
        try:
            with open(path, "r") as handle:
                return int(handle.read().strip())
        except (OSError, ValueError):
            continue
    return None


def fan_hold_running():
    try:
        with open(FAN_HOLD_PID, "r") as handle:
            pid = int(handle.read().strip())
        os.kill(pid, 0)
    except (OSError, ValueError):
        return False
    return True


def read_fan_duty():
    try:
        with open(FAN_PWM, "r") as handle:
            return int(handle.read().strip())
    except (OSError, ValueError):
        return 0


def refresh_fan(screen):
    screen.cpu_c = read_cpu_c()
    screen.rpm = read_rpm()
    screen.fan_stock = not fan_hold_running()
    screen.fan_duty = read_fan_duty()


def set_fan_speed(screen, speed):
    subprocess.call(
        ["/bin/sh", FAN_OVERRIDE, "set", str(speed)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    refresh_fan(screen)


def toggle_stock_fan(screen):
    if screen.fan_stock:
        speed = screen.fan_duty if os.path.exists(FAN_PWM) else 100
        set_fan_speed(screen, speed)
        return
    subprocess.call(
        ["/bin/sh", FAN_OVERRIDE, "stock"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    refresh_fan(screen)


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
    shows = {
        "marquee": ["/bin/sh", os.path.join(HERE, "text_marquee.sh")],
        "matrix": [sys.executable, os.path.join(HERE, "demos", "matrix.py")],
        "starfield": [sys.executable, os.path.join(HERE, "demos", "starfield.py")],
        "plasma": [sys.executable, os.path.join(HERE, "demos", "plasma.py")],
        "mystify": [sys.executable, os.path.join(HERE, "demos", "mystify.py")],
    }
    if name == "idle":
        toggle_idle(screen)
        return
    if name == "fan":
        screen.page = "fan"
        refresh_fan(screen)
        return
    if name == "fanback":
        screen.page = "home"
        return
    if name.startswith("s") and name[1:].isdigit():
        set_fan_speed(screen, int(name[1:]))
        return
    if name == "stock":
        toggle_stock_fan(screen)
        return
    if name in shows:
        show_loading(fd, buf)
        subprocess.Popen(
            shows[name],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os._exit(0)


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


def note_touch():
    try:
        fd = os.open("/tmp/lcd_last_touch", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    except OSError:
        return
    try:
        os.write(fd, str(int(time.time())).encode())
    finally:
        os.close(fd)


def mark_custom():
    try:
        fd = os.open("/var/run/dagganet-ui.mode", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    except OSError:
        return
    try:
        os.write(fd, b"custom\n")
    finally:
        os.close(fd)


def main():
    stop = False
    caught = None

    def handle(signum, _frame):
        nonlocal stop, caught
        stop = True
        caught = signum

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)
    wake_r, wake_w = os.pipe()
    os.set_blocking(wake_w, False)
    signal.set_wakeup_fd(wake_w)
    mark_custom()
    if not SWITCH:
        fbutil.gl_screen("stop")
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
    pending_x = None
    pending_y = None
    down = False
    held = None
    try:
        while not stop:
            try:
                wait = 1.0 if screen.page == "fan" else None
                ready, _write, _err = select.select([touch, wake_r], [], [], wait)
                if not ready:
                    if screen.page == "fan" and not stop:
                        refresh_fan(screen)
                        screen.paint(buf)
                        present(fd, buf)
                    continue
            except InterruptedError:
                break
            except OSError:
                break
            if stop or wake_r in ready:
                try:
                    os.read(wake_r, 64)
                except OSError:
                    pass
                if stop:
                    break
            if touch not in ready:
                continue
            try:
                data = os.read(touch, EVENT.size * 16)
            except InterruptedError:
                break
            except OSError:
                break
            if stop or not data:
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
                    if stop:
                        break
                    note_touch()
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
                        screen.paint(buf)
                        present(fd, buf)
    finally:
        if caught == signal.SIGTERM and os.path.exists("/var/run/dagganet-wait-stock"):
            play_wait(fd)
        signal.set_wakeup_fd(-1)
        os.close(wake_r)
        os.close(wake_w)
        os.close(touch)
        os.close(fd)
        if caught == signal.SIGINT and not SWITCH:
            fbutil.gl_screen("start")


if __name__ == "__main__":
    main()
