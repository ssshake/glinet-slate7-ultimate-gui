#!/usr/bin/env python3
# Event screen for the Slate 7 bar. Touch SHUT DOWN to power off the Pi.
# The side switch swaps this screen with gl_screen.
#   python3 /root/dagganet/lcd/ui.py
#   python3 /root/dagganet/lcd/ui.py --debug

import fcntl
import glob
import json
import math
import os
import re
import select
import signal
import struct
import subprocess
import sys
import threading
import time
import zlib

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


# Deep green at the dim end, vivid green in the middle, white-green at full.
BRIGHT_STOPS = ((0, 52, 14), (40, 210, 60), (225, 255, 220))


def bright_color(t):
    if t <= 0.5:
        a, b, t = BRIGHT_STOPS[0], BRIGHT_STOPS[1], t * 2
    else:
        a, b, t = BRIGHT_STOPS[1], BRIGHT_STOPS[2], t * 2 - 1
    return tuple(int(lo + (hi - lo) * t) for lo, hi in zip(a, b))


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


def _unpack(buf, x, y):
    offset = fbutil.COL_OFF[x] + (y << 1)
    value = buf[offset] | (buf[offset + 1] << 8)
    return (
        ((value >> 11) & 31) * 255 // 31,
        ((value >> 5) & 63) * 255 // 63,
        (value & 31) * 255 // 31,
    )


def _blend(buf, x, y, color, alpha):
    back = _unpack(buf, x, y)
    mixed = tuple(
        (color[i] * alpha + back[i] * (255 - alpha)) // 255
        for i in range(3)
    )
    pair = fbutil.pack(mixed[0], mixed[1], mixed[2])
    offset = fbutil.COL_OFF[x] + (y << 1)
    buf[offset] = pair[0]
    buf[offset + 1] = pair[1]


def _in_round(x, y, w, h, xx, yy, radius):
    left = x + radius
    right = x + w - 1 - radius
    top = y + radius
    bottom = y + h - 1 - radius
    ix = left if xx < left else right if xx > right else xx
    iy = top if yy < top else bottom if yy > bottom else yy
    dx = xx - ix
    dy = yy - iy
    return dx * dx + dy * dy <= radius * radius


_SHARE = False


def _share():
    # Let the please-wait bar run while the home picture is built.
    if _SHARE:
        time.sleep(0)


def fill_alpha(buf, x, y, w, h, color, alpha, radius=0):
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    r = 0 if radius <= 0 else min(radius, w // 2, h // 2)
    for xx in range(x0, x1):
        for yy in range(y0, y1):
            if r and not _in_round(x, y, w, h, xx, yy, r):
                continue
            _blend(buf, xx, yy, color, alpha)
        _share()


def fill_round(buf, x, y, w, h, color, alpha, radius):
    r = max(0, min(radius, w // 2, h // 2))
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return
    if r <= 0 or alpha >= 255:
        if alpha >= 255:
            fill(buf, x, y, w, h, color)
        else:
            fill_alpha(buf, x, y, w, h, color, alpha)
        return
    left = x + r
    right = x + w - 1 - r
    top = y + r
    bottom = y + h - 1 - r
    limit = r * r
    for xx in range(x0, x1):
        ix = left if xx < left else right if xx > right else xx
        for yy in range(y0, y1):
            iy = top if yy < top else bottom if yy > bottom else yy
            dx = xx - ix
            dy = yy - iy
            if dx * dx + dy * dy <= limit:
                _blend(buf, xx, yy, color, alpha)


def fill_vgrad(buf, x, y, w, h, top, bottom, alpha=255, radius=0):
    if w <= 0 or h <= 0:
        return
    last = max(1, h - 1)
    r = 0 if radius <= 0 else min(radius, w // 2, h // 2)
    for row in range(h):
        t = row / float(last)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        yy = y + row
        if alpha >= 255 and r <= 0:
            fill(buf, x, yy, w, 1, color)
            continue
        x0 = max(0, x)
        x1 = min(W, x + w)
        if yy < 0 or yy >= H:
            continue
        for xx in range(x0, x1):
            if r and not _in_round(x, y, w, h, xx, yy, r):
                continue
            if alpha >= 255:
                fill(buf, xx, yy, 1, 1, color)
            else:
                _blend(buf, xx, yy, color, alpha)
        _share()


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


_WALL = None
_WALL_DONE = False
_PAGE_CACHE = {}
_HOME_RAW = "/tmp/dagganet-home.fb"
_HOME_META = "/tmp/dagganet-home.meta"


def _write_all(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        view = memoryview(data)
        pos = 0
        while pos < len(view):
            wrote = os.write(fd, view[pos:])
            if wrote <= 0:
                break
            pos += wrote
    finally:
        os.close(fd)


def _save_home_snapshot(buf, idle_on, status, tag):
    if status:
        return
    try:
        _write_all(_HOME_RAW, buf)
        handle = open(_HOME_META, "w")
        try:
            handle.write(("1\n" if idle_on else "0\n") + "v5\n" + tag + "\n")
        finally:
            handle.close()
    except OSError:
        pass


def load_home_snapshot(idle_on, tag):
    # The last real home screen. Showing it is a file read and one write,
    # so the panel can look ready while the buttons are built again.
    try:
        handle = open(_HOME_META, "r")
        try:
            lines = handle.read().splitlines()
        finally:
            handle.close()
        idle = lines[0].strip() if lines else ""
        layout = lines[1].strip() if len(lines) > 1 else ""
        saved_tag = lines[2].strip() if len(lines) > 2 else ""
        if layout != "v5" or idle != ("1" if idle_on else "0") or saved_tag != tag:
            return None
        if os.path.getsize(_HOME_RAW) != fbutil.FB_BYTES:
            return None
        handle = open(_HOME_RAW, "rb")
        try:
            data = handle.read()
        finally:
            handle.close()
    except OSError:
        return None
    if len(data) != fbutil.FB_BYTES:
        return None
    return data


def _grab(buf, box):
    x, y, w, h = box
    offs = fbutil.COL_OFF
    span = h << 1
    cols = []
    for xx in range(x, x + w):
        offset = offs[xx] + (y << 1)
        cols.append((offset, bytes(buf[offset:offset + span])))
    return cols


def _paste(buf, cols):
    for offset, blob in cols:
        buf[offset:offset + len(blob)] = blob


def _paeth(a, b, c):
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _png_rows(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    width = height = bit_depth = color_type = 0
    chunks = []
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type = struct.unpack(">IIBB", chunk[:10])
        elif kind == b"IDAT":
            chunks.append(chunk)
        elif kind == b"IEND":
            break
    if bit_depth != 8 or color_type not in (2, 6):
        return None
    channels = 4 if color_type == 6 else 3
    raw = zlib.decompress(b"".join(chunks))
    stride = width * channels
    rows = []
    index = 0
    prev = bytearray(stride)
    for _y in range(height):
        filt = raw[index]
        index += 1
        row = bytearray(raw[index:index + stride])
        index += stride
        if filt == 1:
            for x in range(stride):
                left = row[x - channels] if x >= channels else 0
                row[x] = (row[x] + left) & 255
        elif filt == 2:
            for x in range(stride):
                row[x] = (row[x] + prev[x]) & 255
        elif filt == 3:
            for x in range(stride):
                left = row[x - channels] if x >= channels else 0
                row[x] = (row[x] + ((left + prev[x]) // 2)) & 255
        elif filt == 4:
            for x in range(stride):
                left = row[x - channels] if x >= channels else 0
                up = prev[x]
                up_left = prev[x - channels] if x >= channels else 0
                row[x] = (row[x] + _paeth(left, up, up_left)) & 255
        prev = row
        rows.append(row)
    return width, height, channels, rows


def _bmp_rows(data):
    if data[:2] != b"BM" or len(data) < 54:
        return None
    offset = struct.unpack_from("<I", data, 10)[0]
    width = struct.unpack_from("<i", data, 18)[0]
    height = struct.unpack_from("<i", data, 22)[0]
    bpp = struct.unpack_from("<H", data, 28)[0]
    if bpp != 24 or width <= 0:
        return None
    flip = height > 0
    height = abs(height)
    stride = ((width * 3 + 3) // 4) * 4
    rows = []
    for y in range(height):
        src = height - 1 - y if flip else y
        start = offset + src * stride
        rows.append(data[start:start + width * 3])
    return width, height, 3, rows, True


def _ppm_rows(data):
    if not data.startswith(b"P6"):
        return None
    parts = []
    i = 0
    while len(parts) < 4 and i < len(data):
        if data[i] in b" \t\r\n":
            i += 1
            continue
        if data[i] == ord("#"):
            while i < len(data) and data[i] not in b"\r\n":
                i += 1
            continue
        start = i
        while i < len(data) and data[i] not in b" \t\r\n":
            i += 1
        parts.append(data[start:i])
    if len(parts) < 4:
        return None
    width = int(parts[1])
    height = int(parts[2])
    header = data.find(parts[3]) + len(parts[3])
    while header < len(data) and data[header] in b" \t\r\n":
        header += 1
    need = width * height * 3
    body = data[header:header + need]
    if len(body) < need:
        return None
    rows = [body[y * width * 3:(y + 1) * width * 3] for y in range(height)]
    return width, height, 3, rows


def _sample_image(decoded):
    bgr = False
    if len(decoded) == 5:
        width, height, channels, rows, bgr = decoded
    else:
        width, height, channels, rows = decoded

    def sample(x, y):
        row = rows[y]
        i = x * channels
        if bgr:
            return row[i + 2], row[i + 1], row[i]
        return row[i], row[i + 1], row[i + 2]

    return width, height, sample


def _fit_wallpaper(width, height, sample):
    out = bytearray(fbutil.FB_BYTES)
    scale = max(W / float(width), H / float(height))
    sw = W / scale
    sh = H / scale
    ox = (width - sw) / 2.0
    oy = (height - sh) / 2.0
    offs = fbutil.COL_OFF
    for y in range(H):
        sy = min(height - 1, int(oy + (y + 0.5) / scale))
        for x in range(W):
            sx = min(width - 1, int(ox + (x + 0.5) / scale))
            pair = fbutil.pack(*sample(sx, sy))
            offset = offs[x] + (y << 1)
            out[offset] = pair[0]
            out[offset + 1] = pair[1]
    return out


def _decode_file(path):
    try:
        handle = open(path, "rb")
    except OSError:
        return None
    try:
        data = handle.read()
    finally:
        handle.close()
    if len(data) == fbutil.FB_BYTES:
        return bytearray(data)
    if len(data) == W * H * 2:
        out = bytearray(fbutil.FB_BYTES)
        offs = fbutil.COL_OFF
        for y in range(H):
            for x in range(W):
                i = (y * W + x) * 2
                offset = offs[x] + (y << 1)
                out[offset] = data[i]
                out[offset + 1] = data[i + 1]
        return out
    decoded = _png_rows(data) or _ppm_rows(data)
    bmp = _bmp_rows(data)
    if bmp:
        decoded = bmp
    if decoded is None and (data[:2] == b"\xff\xd8" or data[:8] == b"\x89PNG\r\n\x1a\n"):
        decoded = _decode_external(path)
    if not decoded:
        return None
    width, height, sample = _sample_image(decoded)
    return _fit_wallpaper(width, height, sample)


def _decode_external(path):
    commands = (
        ["djpeg", "-pnm", path],
        ["ffmpeg", "-v", "error", "-i", path, "-f", "image2pipe", "-vcodec", "ppm", "-"],
    )
    for cmd in commands:
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            continue
        if proc.returncode == 0:
            decoded = _ppm_rows(proc.stdout)
            if decoded:
                return decoded
    return None


def _config_text():
    chunks = []
    paths = [
        "/etc/config/gl_screen",
        "/tmp/gl_screen/active_config",
        "/tmp/gl_screen/config",
        "/tmp/gl_screen/config/generic",
    ]
    index = 0
    while index < len(paths):
        path = paths[index]
        index += 1
        if os.path.isdir(path):
            try:
                names = os.listdir(path)
            except OSError:
                continue
            for name in names:
                paths.append(os.path.join(path, name))
            continue
        try:
            handle = open(path, "r")
        except OSError:
            continue
        try:
            chunks.append(handle.read())
        finally:
            handle.close()
    try:
        proc = subprocess.run(
            ["uci", "show", "gl_screen"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        if proc.returncode == 0:
            chunks.append(proc.stdout.decode("utf-8", "replace"))
    except OSError:
        pass
    return "\n".join(chunks)


def _wallpaper_candidates():
    found = [
        "/www/images/screen-bg.png",
        "/overlay/upper/www/images/screen-bg.png",
        "/etc/gl_screen/wallpaper/custom.jpg",
        "/etc/gl_screen/wallpaper/custom.png",
        "/etc/gl_screen/wallpaper/custom.jpeg",
        "/etc/gl_screen/image/wallpaper.jpg",
        "/etc/gl_screen/image/wallpaper.png",
        "/etc/gl_screen/image/custom.jpg",
        "/etc/gl_screen/image/custom.png",
        "/etc/gl_screen/wallpaper.jpg",
        "/etc/gl_screen/wallpaper.png",
        "/tmp/gl_screen/wallpaper.jpg",
        "/tmp/gl_screen/wallpaper.png",
        "/usr/share/gl_screen/wallpaper/custom.jpg",
        "/usr/share/gl_screen/wallpaper/custom.png",
    ]
    text = _config_text()
    for line in text.splitlines():
        lower = line.lower()
        if "wallpaper" not in lower and "lock" not in lower and "background" not in lower:
            continue
        for token in line.replace("'", " ").replace('"', " ").replace("=", " ").split():
            if token.startswith("/") and os.path.isfile(token):
                found.append(token)
    roots = (
        "/etc/gl_screen",
        "/tmp/gl_screen",
        "/usr/share/gl_screen",
        "/usr/share/gl-screen",
    )
    names = []
    for root in roots:
        for dirpath, _dirs, files in os.walk(root):
            if any(part in ("font", "fonts", "language", "icon", "icons") for part in dirpath.split("/")):
                continue
            for name in files:
                lower = name.lower()
                if not lower.endswith((".png", ".jpg", ".jpeg", ".bmp", ".ppm")):
                    continue
                if "wallpaper" in lower or "custom" in lower or "lock" in lower:
                    names.append(os.path.join(dirpath, name))

    def rank(path):
        lower = path.lower()
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = 0
        return (
            0 if "custom" in lower else 1,
            0 if "default" not in lower else 1,
            -mtime,
        )

    names.sort(key=rank)
    found.extend(names)
    return found


def load_wallpaper():
    global _WALL, _WALL_DONE
    if _WALL_DONE:
        return _WALL
    _WALL_DONE = True
    seen = set()
    chosen = ""
    for path in _wallpaper_candidates():
        if path in seen or not os.path.isfile(path):
            continue
        seen.add(path)
        try:
            if os.path.getsize(path) < 4096:
                continue
        except OSError:
            continue
        image = _decode_file(path)
        if image is not None:
            _WALL = image
            chosen = path
            break
    try:
        handle = open("/tmp/dagganet-wallpaper.path", "w")
        try:
            handle.write(chosen + "\n")
        finally:
            handle.close()
    except OSError:
        pass
    return _WALL


def paint_backdrop(buf):
    wall = load_wallpaper()
    if wall is None:
        fill(buf, 0, 0, W, H, (16, 17, 20))
        return
    buf[:] = wall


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
    lines = text.split("\n") if "\n" in text else text.split()
    if not lines:
        return
    x, y, w, h = box
    if scale is None:
        scale = SCALE
        if any(text_width(line, SCALE) > w - 4 for line in lines):
            scale = 1
    line_h = 7 * scale
    if len(lines) == 2:
        leading = 5
    elif len(lines) == 3:
        leading = 3
    else:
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
        self.idle_minutes = read_idle_minutes()
        self.idle_save_at = None
        self._live_labels = ()
        self.fan_stock = True
        self.fan_duty = 0
        self.bright = BRIGHT_LEVELS
        self.bright_saved = BRIGHT_LEVELS
        self.cpu_c = None
        self.rpm = None
        self.confirm_title = ""
        self.confirm_action = ""
        self.custom = {}
        self.custom_note = {}
        self.toggle_on = {}
        self._btn_tag = "unset"
        self.clock_shown = ""
        self.clients = []
        self.client_page = 0
        self.cpu_pct = None
        self.mem_pct = None
        self.up_rate = "--"
        self.down_rate = "--"
        self._cpu_prev = None
        self._wan_prev = None
        self.meter_shown = None
        self.client_count_shown = -1
        self.clients_shown = None
        self.ping = None
        self.ping_rev = 0
        self.ping_shown = -1
        self._home_base = None
        self._home_plain = None
        self._home_struct = None
        self.refresh_buttons()

    def buttons(self):
        if self.page == "confirm":
            side = 6
            bottom = 4
            top = 22
            gap = 12
            height = H - top - bottom
            width = (W - side * 2 - gap) // 2
            return (
                ("yes", "YES", LIME, (side, top, width, height)),
                ("no", "NO", ORANGE, (side + width + gap, top, W - side - (side + width + gap), height)),
            )
        if self.page == "fan":
            return self.fan_buttons()
        if self.page == "bright":
            return self.bright_buttons()
        if self.page == "savers":
            return self.show_buttons()
        if self.page == "savers2":
            return self.show_buttons_2()
        if self.page == "clients":
            return self.clients_buttons()
        if self.page == "debug":
            return (
                ("pingagain", "PING AGAIN", (58, 66, 96), self._cell(2, 1)),
                ("debugback", "BACK", (58, 66, 96), self._cell(3, 1)),
            )
        self.refresh_buttons()
        buttons = []
        slot, spec = self.primary_custom()
        if spec:
            buttons.append(("c%d" % slot, self.custom_label(slot, spec), (70, 74, 84), self._cell(0, 0)))
        else:
            buttons.append(("e0", "", (70, 74, 84), self._cell(0, 0)))
        buttons.append(("clients", self.clients_label(), (70, 74, 84), self._cell(3, 0)))
        buttons.append(("fan", "FAN", (70, 74, 84), self._cell(0, 1)))
        buttons.append(("savers", "SCREEN SAVERS", (70, 74, 84), self._cell(3, 1)))
        return tuple(buttons)

    def clock_box(self):
        fan = self._cell(0, 1)
        savers = self._cell(3, 1)
        x = fan[0] + fan[2]
        return (x, fan[1], savers[0] - x, fan[3])

    def primary_custom(self):
        for slot in range(4):
            spec = self.custom.get(slot)
            if spec:
                return slot, spec
        return None, None

    def clients_label(self):
        return "%d CLIENTS" % len(self.clients)

    def stats_box(self):
        left = self._cell(1, 0)
        right = self._cell(2, 0)
        return (left[0], left[1], right[0] + right[2] - left[0], left[3])

    def rates_box(self):
        x, y, w, h = self.stats_box()
        return (x, y, w // 2, h)

    def meter_tag(self):
        return (self.up_rate, self.down_rate, self.cpu_pct, self.cpu_c, self.mem_pct)

    def sample_meters(self):
        self.cpu_c = read_cpu_c()
        self.mem_pct = read_mem_pct()
        self.cpu_pct, self._cpu_prev = read_cpu_pct(self._cpu_prev)
        self.up_rate, self.down_rate, self._wan_prev = read_wan_rates(
            self._wan_prev, self.up_rate, self.down_rate
        )

    def clients_buttons(self):
        pages = max(1, (len(self.clients) + CLIENT_ROWS - 1) // CLIENT_ROWS)
        if self.client_page >= pages or self.client_page < 0:
            self.client_page = 0
        buttons = []
        if pages > 1:
            # Both page buttons share the top-right cell so the list keeps the rest.
            # Side by side, so each keeps the cell's full height for a finger.
            x, y, w, h = self._cell(3, 0)
            half = (w - 1) // 2
            buttons.append(("clientprev", "\u25b2", (58, 66, 96), (x, y, half, h)))
            buttons.append(("clientnext", "\u25bc", (58, 66, 96), (x + half + 1, y, w - half - 1, h)))
        buttons.append(("clientsback", "BACK", (58, 66, 96), self._cell(3, 1)))
        return tuple(buttons)

    def custom_label(self, slot, spec):
        note = self.custom_note.get(slot, "")
        if note == "FAILED":
            return "FAILED"
        if note == "OK":
            return "OK"
        if spec["mode"] == "toggle":
            state = "On" if self.toggle_on.get(spec["script"]) else "Off"
            return spec["label"] + " " + state
        return spec["label"]

    def refresh_buttons(self):
        tag = button_tag()
        if tag == self._btn_tag and self._btn_tag != "unset":
            return
        self._btn_tag = tag
        self.custom = load_custom_buttons()
        self.toggle_on = load_toggle_state()

    def _cell(self, col, row):
        margin = 0
        gap = 0 if self.page in ("home", "savers", "savers2", "debug") else 1
        span_w = W - margin * 2 - gap * 3
        span_h = H - margin * 2 - gap
        cell_w = span_w // 4
        cell_h = span_h // 2
        extra_w = span_w - cell_w * 4
        extra_h = span_h - cell_h * 2
        return (
            margin + col * (cell_w + gap),
            margin + row * (cell_h + gap),
            cell_w + (extra_w if col == 3 else 0),
            cell_h + (extra_h if row == 1 else 0),
        )

    def show_buttons(self):
        idle_label = "SCREEN SAVER ON" if self.idle_on else "SCREEN SAVER OFF"
        idle_color = LIME if self.idle_on else ORANGE
        return (
            ("idle", idle_label, idle_color, self._cell(0, 0)),
            ("marquee", "MARQUEE", CYAN, self._cell(1, 0)),
            ("matrix", "MATRIX", YELLOW, self._cell(2, 0)),
            ("saversnext", "NEXT", (58, 66, 96), self._cell(3, 0)),
            ("idletime", "TIMEOUT\n%d MIN" % self.idle_minutes, (58, 66, 96), self._cell(0, 1)),
            ("plasma", "PLASMA", ORANGE, self._cell(1, 1)),
            ("mystify", "MYSTIFY", (120, 80, 255), self._cell(2, 1)),
            ("saversback", "BACK", (58, 66, 96), self._cell(3, 1)),
        )

    def show_buttons_2(self):
        return (
            ("party", "PARTY", CYAN, self._cell(0, 0)),
            ("comet", "COMET", CYAN, self._cell(1, 0)),
            ("life", "LIFE", (72, 196, 64), self._cell(2, 0)),
            ("saversprev", "PREV", (58, 66, 96), self._cell(3, 0)),
            ("fish", "FISH", (40, 140, 220), self._cell(0, 1)),
            ("castaway", "CASTAWAY", (40, 140, 220), self._cell(1, 1)),
            ("starfield", "STARFIELD", (255, 80, 220), self._cell(2, 1)),
        )

    def fan_buttons(self):
        margin = 2
        gap = 3
        top = margin
        row = 27
        height = H - margin * 2 - gap - row
        bar_x = margin
        bar_w = W - margin * 2
        speed_w = bar_w // 6
        extra = bar_w - speed_w * 6
        def speed_cell(col):
            width = speed_w + (1 if col >= 6 - extra else 0)
            x = bar_x + col * speed_w + max(0, col - (6 - extra))
            return (x, top, width, height)
        # Green while the stock gl_fan is in charge, muted while overridden.
        stock_color = (40, 170, 70) if self.fan_stock else (42, 45, 52)
        third = (W - margin * 2 - gap * 2) // 3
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
        buttons.append(("stock", "STOCK", stock_color, (margin, y2, third, row)))
        right = margin + (third + gap) * 2
        buttons.append(("fanback", "BACK", (58, 66, 96), (right, y2, W - margin - right, row)))
        return tuple(buttons)

    def fan_info_box(self):
        buttons = self.fan_buttons()
        stock = buttons[-2][3]
        back = buttons[-1][3]
        x = stock[0] + stock[2]
        return (x, stock[1], back[0] - x, stock[3])

    def paint_fan(self, buf):
        fill(buf, 0, 0, W, H, FAN_BG)
        temp = "--C" if self.cpu_c is None else "%dC" % self.cpu_c
        rpm = "-- RPM" if self.rpm is None else "%d RPM" % self.rpm
        x, y, w, h = self.fan_info_box()
        ink = (214, 222, 236)
        block = 7 * SCALE + 3 + 7
        ty = y + max(0, (h - block) // 2)
        blit(buf, temp, x + (w - text_width(temp, SCALE)) // 2, ty, ink, SCALE)
        blit(buf, rpm, x + (w - text_width(rpm, 1)) // 2, ty + 7 * SCALE + 3, ink, 1)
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
                ink = (255, 255, 255)
            elif pressed:
                ink = (255, 255, 255)
            else:
                ink = (90, 52, 28) if index < 4 else (0, 0, 0)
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

    def bright_slider(self):
        margin = 2
        buttons = 27
        return (margin, margin, W - margin * 2, H - margin * 2 - 3 - buttons)

    def bright_buttons(self):
        margin = 2
        gap = 3
        sx, sy, sw, sh = self.bright_slider()
        y2 = sy + sh + gap
        height = H - margin - y2
        width = (W - margin * 2 - gap * 2) // 3
        return (
            ("bslider", "", FAN_BG, (sx, sy, sw, sh)),
            ("brightback", "OK", (58, 66, 96), ((W - width) // 2, y2, width, height)),
        )

    def paint_bright(self, buf):
        fill(buf, 0, 0, W, H, FAN_BG)
        x, y, w, h = self.bright_slider()
        step = w // BRIGHT_LEVELS
        extra = w - step * BRIGHT_LEVELS
        left = x
        for index in range(BRIGHT_LEVELS):
            width = step + (1 if index >= BRIGHT_LEVELS - extra else 0)
            if index < self.bright:
                color = bright_color(index / float(BRIGHT_LEVELS - 1))
            else:
                # Light enough that the black percentage still reads over it.
                color = (96, 104, 126)
            fill(buf, left, y, width - 1, h, color)
            left += width
        center_line(buf, "%d%%" % (self.bright * 100 // BRIGHT_LEVELS), (x, y, w, h), (0, 0, 0), 3)
        for name, label, color, box in self.buttons():
            if name == "bslider":
                continue
            bx, by, bw, bh = box
            if name == self.pressed:
                fill(buf, bx, by, bw, bh, (255, 255, 255))
                fill(buf, bx + 3, by + 3, bw - 6, bh - 6, (8, 10, 16))
                center_line(buf, label, box, (255, 255, 255), SCALE)
            else:
                fill(buf, bx, by, bw, bh, color)
                center_line(buf, label, box, (244, 246, 252), SCALE)

    def _draw_home(self, buf, only=None, alpha=150):
        launchers = ("marquee", "matrix", "starfield", "plasma", "mystify", "party", "comet", "life", "fish", "castaway", "clients")
        for name, label, _color, box in self.buttons():
            if only is not None and name != only:
                continue
            x, y, w, h = box
            pressed = name == self.pressed
            if pressed:
                fill_alpha(buf, x, y, w, h, (8, 10, 16), 190)
                ink = (255, 255, 255)
            elif self._custom_slot(name) is not None and self.custom_note.get(self._custom_slot(name), "") == "FAILED":
                fill_vgrad(buf, x, y, w, h, (186, 52, 46), (112, 22, 26), alpha)
                ink = (255, 236, 232)
            elif self._custom_slot(name) is not None and self._custom_lit(name):
                fill_vgrad(buf, x, y, w, h, (72, 196, 64), (28, 110, 40), alpha)
                ink = (236, 255, 232)
            elif self._custom_slot(name) is not None and self._custom_toggle(name):
                fill_vgrad(buf, x, y, w, h, (176, 104, 36), (104, 52, 22), alpha)
                ink = (255, 236, 214)
            elif name == "idle" and self.idle_on:
                fill_vgrad(buf, x, y, w, h, (64, 230, 80), (16, 150, 44), alpha)
                ink = (236, 255, 232)
            elif name == "idle":
                fill_vgrad(buf, x, y, w, h, (240, 48, 56), (150, 16, 28), alpha)
                ink = (255, 236, 232)
            elif self.page == "home":
                fill_vgrad(buf, x, y, w, h, (86, 86, 88), (38, 38, 40), alpha)
                ink = (232, 232, 234)
            elif name in launchers:
                fill_vgrad(buf, x, y, w, h, (78, 138, 150), (32, 72, 86), alpha)
                ink = (236, 238, 242)
            else:
                fill_vgrad(buf, x, y, w, h, (70, 74, 84), (32, 34, 40), alpha)
                ink = (220, 224, 232)
            if name in self._live_labels:
                continue
            text_scale = 1 if name in ("fan", "idle", "idletime", "savers", "saversback", "saversnext", "saversprev", "party", "comet", "life", "fish", "castaway", "clients", "clientsback", "clientprev", "clientnext") or self._custom_slot(name) is not None else None
            center_text(buf, label, box, ink, text_scale)
        if only is None and self.page == "home":
            # Part of the cached page, so the saved startup picture has it too.
            x, y, w, _h = self.stats_box()
            clock = self.clock_box()
            fill_alpha(buf, x, y, w, clock[1] + clock[3] - y, (6, 8, 14), 90)

    def _custom_slot(self, name):
        if len(name) == 2 and name[0] == "c" and name[1] in "0123":
            return int(name[1])
        return None

    def _custom_lit(self, name):
        slot = self._custom_slot(name)
        if self.custom_note.get(slot) == "OK":
            return True
        spec = self.custom.get(slot)
        return bool(spec and spec["mode"] == "toggle" and self.toggle_on.get(spec["script"]))

    def _custom_toggle(self, name):
        spec = self.custom.get(self._custom_slot(name))
        return bool(spec and spec["mode"] == "toggle")

    def paint_home(self, buf):
        # A finger only swaps the button. Rebuilding the shaded stats is what made the press late.
        if self.pressed and self._home_plain is not None:
            buf[:] = self._home_plain
            self._stamp_home_press(buf)
            return
        self.refresh_buttons()
        notes = tuple(self.custom_note.get(slot, "") for slot in range(4))
        toggles = tuple(
            bool(self.custom.get(slot) and self.toggle_on.get(self.custom[slot]["script"]))
            for slot in range(4)
        )
        struct = (bool(self.idle_on), self.status or "", self._btn_tag, notes, toggles, len(self.clients))
        if self._home_base is None or self._home_struct != struct:
            saved = self.pressed
            self.pressed = None
            self._paint_cached("home", self._draw_home, buf, struct)
            self._home_base = bytearray(buf)
            self._home_struct = struct
            self.pressed = saved
        else:
            buf[:] = self._home_base
        self._paint_meter_text(buf)
        label = clock_text()
        self.clock_shown = label
        self.meter_shown = self.meter_tag()
        self.client_count_shown = len(self.clients)
        center_line(buf, label, self.clock_box(), (236, 242, 248), 3)
        self._home_plain = bytearray(buf)
        if self.pressed:
            self._stamp_home_press(buf)

    def _stamp_home_press(self, buf):
        if self.pressed == "debug":
            rx, ry, rw, rh = self.rates_box()
            fill_alpha(buf, rx, ry, rw, rh, (8, 10, 16), 150)
            return
        if self.pressed == "bright":
            cx, cy, cw, ch = self.clock_box()
            fill_alpha(buf, cx, cy, cw, ch, (8, 10, 16), 150)
            return
        cache = _PAGE_CACHE.get("home")
        if not cache:
            return
        cols = cache["pressed"].get(self.pressed)
        if cols:
            _paste(buf, cols)

    def _paint_meter_text(self, buf):
        x, y, w, h = self.stats_box()
        cpu = "--" if self.cpu_pct is None else "%d%%" % self.cpu_pct
        mem = "--" if self.mem_pct is None else "%d%%" % self.mem_pct
        temp = "--C" if self.cpu_c is None else "%dC" % self.cpu_c
        ink = (236, 242, 248)
        line_h = 7
        leading = 3
        block = 3 * line_h + 2 * leading
        ty = y + max(0, (h - block) // 2)
        step = line_h + leading
        blit(buf, "\u25b2 %s" % self.up_rate, x + 16, ty, ink, 1)
        blit(buf, "\u25bc %s" % self.down_rate, x + 16, ty + step, ink, 1)
        rx = x + w // 2 + 14
        blit(buf, "CPU %s" % cpu, rx, ty, ink, 1)
        blit(buf, "MEM %s" % mem, rx, ty + step, ink, 1)
        tw = text_width(temp, 1)
        blit(buf, temp, x + (w - tw) // 2, ty + 2 * step, ink, 1)

    def paint_savers(self, buf):
        # The timeout label changes on every tap, so it stays out of the cached
        # page and is drawn on top. Rebuilding the page made each tap slow.
        self._live_labels = ("idletime",)
        try:
            self._paint_cached("savers", self._draw_home, buf, (bool(self.idle_on),))
        finally:
            self._live_labels = ()
        for name, label, _color, box in self.buttons():
            if name == "idletime":
                ink = (255, 255, 255) if name == self.pressed else (220, 224, 232)
                center_text(buf, label, box, ink, 1)

    def paint_savers2(self, buf):
        self._paint_cached("savers2", self._draw_home, buf, ())

    def _draw_clients(self, buf, only=None):
        for name, label, _color, box in self.buttons():
            if only is not None and name != only:
                continue
            x, y, w, h = box
            if name == self.pressed:
                fill_alpha(buf, x, y, w, h, (8, 10, 16), 190)
                ink = (255, 255, 255)
            else:
                fill_vgrad(buf, x, y, w, h, (70, 74, 84), (32, 34, 40), 150)
                ink = (220, 224, 232)
            center_text(buf, label, box, ink, SCALE if name in ("clientprev", "clientnext") else 1)

    def paint_clients(self, buf):
        pages = max(1, (len(self.clients) + CLIENT_ROWS - 1) // CLIENT_ROWS)
        if self.client_page >= pages:
            self.client_page = 0
        self._paint_cached("clients", self._draw_clients, buf, (self.client_page, len(self.clients)))
        fill_alpha(buf, 0, 0, W, H, (6, 8, 14), 110)
        self._draw_clients(buf)
        paint_client_lines(buf, self.clients, self.client_page, (0, 0, self._cell(3, 0)[0], H))
        self.clients_shown = tuple(self.clients)

    def paint_debug(self, buf):
        rev = self.ping_rev
        self._paint_cached("debug", self._draw_clients, buf, ())
        left = self._cell(0, 1)
        button = self._cell(2, 1)
        big = (left[0], left[1], button[0] - left[0], left[3])
        fill_alpha(buf, 0, 0, W, left[1], (6, 8, 14), 110)
        fill_alpha(buf, big[0], big[1], big[2], big[3], (6, 8, 14), 110)
        paint_ping(buf, self.ping, big)
        self.ping_shown = rev

    def _draw_confirm(self, buf, only=None):
        if only is None:
            title = self.confirm_title
            scale = 2 if text_width(title, 2) <= W - 4 else 1
            tw = text_width(title, scale)
            blit(buf, title, max(2, (W - tw) // 2), 2, (220, 224, 232), scale)
        for name, label, _color, box in self.buttons():
            if only is not None and name != only:
                continue
            x, y, w, h = box
            if name == self.pressed:
                fill_alpha(buf, x, y, w, h, (8, 10, 16), 190, 6)
                ink = (255, 255, 255)
            elif name == "yes":
                fill_vgrad(buf, x, y, w, h, (186, 52, 46), (112, 22, 26), 150, 6)
                ink = (255, 236, 232)
            else:
                fill_vgrad(buf, x, y, w, h, (70, 74, 84), (32, 34, 40), 150, 6)
                ink = (220, 224, 232)
            center_text(buf, label, box, ink, SCALE)

    def paint_confirm(self, buf):
        self._paint_cached("confirm", self._draw_confirm, buf, (self.confirm_title,))

    def _paint_cached(self, slot, draw, buf, extra):
        wall = load_wallpaper()
        key = (slot, extra, id(wall) if wall is not None else 0)
        cache = _PAGE_CACHE.get(slot)
        if cache is None or cache["key"] != key:
            saved = self.pressed
            self.pressed = None
            base = bytearray(fbutil.FB_BYTES)
            paint_backdrop(base)
            bare = {}
            buttons = self.buttons()
            for name, _label, _color, box in buttons:
                bare[name] = _grab(base, box)
            draw(base)
            pressed = {}
            for name, _label, _color, box in buttons:
                frame = bytearray(base)
                _paste(frame, bare[name])
                self.pressed = name
                draw(frame, name)
                pressed[name] = _grab(frame, box)
            self.pressed = saved
            cache = {"key": key, "base": base, "pressed": pressed}
            _PAGE_CACHE[slot] = cache
            if slot == "home" and not any(self.custom_note.values()):
                _save_home_snapshot(base, self.idle_on, self.status, self._btn_tag)
        buf[:] = cache["base"]
        cols = cache["pressed"].get(self.pressed)
        if cols:
            _paste(buf, cols)

    def paint(self, buf):
        if self.page == "fan":
            self.paint_fan(buf)
            return
        if self.page == "bright":
            self.paint_bright(buf)
            return
        if self.page == "savers":
            self.paint_savers(buf)
            return
        if self.page == "savers2":
            self.paint_savers2(buf)
            return
        if self.page == "home":
            self.paint_home(buf)
            return
        if self.page == "clients":
            self.paint_clients(buf)
            return
        if self.page == "debug":
            self.paint_debug(buf)
            return
        self.paint_confirm(buf)

    def hit(self, x, y):
        if self.page == "home":
            bx, by, bw, bh = self.rates_box()
            if bx <= x < bx + bw and by <= y < by + bh:
                return "debug"
            bx, by, bw, bh = self.clock_box()
            if bx <= x < bx + bw and by <= y < by + bh:
                return "bright"
        for name, _label, _color, box in self.buttons():
            bx, by, bw, bh = box
            if bx <= x < bx + bw and by <= y < by + bh:
                return name
        return None


def warm_home():
    # Build the real home picture, including the wallpaper, and store it.
    # Please-wait calls this so the first UI frame is already finished.
    screen = Screen()
    buf = bytearray(fbutil.FB_BYTES)
    screen.paint(buf)


def clock_text():
    now = time.localtime()
    hour = now.tm_hour % 12
    if hour == 0:
        hour = 12
    suffix = "AM" if now.tm_hour < 12 else "PM"
    return "%d:%02d %s" % (hour, now.tm_min, suffix)


_CLIENTS_AT = 0.0
_CLIENTS = []


def load_clients():
    global _CLIENTS_AT, _CLIENTS
    now = time.monotonic()
    if now - _CLIENTS_AT < 1.0:
        return _CLIENTS
    rows = _clients_from_router()
    if rows is None:
        rows = _clients_from_neigh()
    _CLIENTS = rows
    _CLIENTS_AT = now
    return _CLIENTS


def _clients_from_router():
    # GL.iNet keeps its own online flag. ARP and the lease file also list
    # devices that are only reserved or were seen earlier.
    try:
        proc = subprocess.run(
            ["ubus", "call", "clients", "get_list"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    try:
        data = json.loads(proc.stdout.decode("utf-8", "replace"))
    except ValueError:
        return None
    items = data.get("clients") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return None
    found = {}
    for item in items:
        if not isinstance(item, dict) or not item.get("online"):
            continue
        ip = str(item.get("ip") or "")
        if not ip or ":" in ip:
            continue
        name = str(item.get("name") or "")
        found[ip] = "" if name in ("*", "unknown") else name
    return [(found[ip], ip) for ip in sorted(found, key=_ip_key)]


def _lease_names():
    names = {}
    try:
        handle = open("/tmp/dhcp.leases", "r")
    except OSError:
        return names
    try:
        for line in handle:
            parts = line.split()
            if len(parts) < 4:
                continue
            host = parts[3]
            if host in ("*", ""):
                host = ""
            names[parts[2]] = host
    finally:
        handle.close()
    return names


def _wifi_macs():
    # Associated stations are online even when the neighbor entry has gone stale.
    macs = set()
    try:
        proc = subprocess.run(
            ["iw", "dev"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return macs
    if proc.returncode != 0 or not proc.stdout:
        return macs
    ifaces = []
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == "Interface":
            ifaces.append(parts[1])
    for iface in ifaces:
        try:
            dump = subprocess.run(
                ["iw", "dev", iface, "station", "dump"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=2,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if dump.returncode != 0 or not dump.stdout:
            continue
        for line in dump.stdout.decode("utf-8", "replace").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "Station":
                macs.add(parts[1].lower())
    return macs


def _clients_from_neigh():
    names = _lease_names()
    online_macs = _wifi_macs()
    found = {}
    try:
        proc = subprocess.run(
            ["ip", "-4", "neigh", "show"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0 or not proc.stdout:
        return []
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        parts = line.split()
        if "dev" not in parts or "lladdr" not in parts:
            continue
        ip = parts[0]
        dev = parts[parts.index("dev") + 1]
        mac = parts[parts.index("lladdr") + 1].lower()
        state = parts[-1]
        if not dev.startswith("br-"):
            continue
        if state not in ("REACHABLE", "DELAY", "PROBE") and mac not in online_macs:
            continue
        found[ip] = names.get(ip, "")
    return [(found[ip], ip) for ip in sorted(found, key=_ip_key)]


def _ip_key(ip):
    try:
        return tuple(int(part) for part in ip.split("."))
    except ValueError:
        return (999, 999, 999, 999)


CLIENT_ROWS = 8
CLIENT_LIST_H = 37


def paint_client_lines(buf, clients, page, box):
    bx, by, bw, bh = box
    chunk = clients[page * CLIENT_ROWS:(page + 1) * CLIENT_ROWS]
    if not chunk:
        center_line(buf, "NONE", box, (236, 242, 248), 1)
        return
    ink = (244, 247, 252)
    dim = (186, 220, 228)
    line_h = 7
    gap = 2
    block = len(chunk) * line_h + (len(chunk) - 1) * gap
    y = by + max(1, (bh - block) // 2)
    right = bx + bw - 4
    # Room for a typical 192.168.x.y address, so short ones line up.
    ip_col = right - text_width("192.168.88.888", 1)
    for host, ip in chunk:
        ip_w = text_width(ip, 1)
        ip_x = ip_col
        if ip_x + ip_w > right:
            ip_x = max(bx + 88, right - ip_w)
        room = ip_x - bx - 8
        shown = host
        while shown and text_width(shown, 1) > room:
            shown = shown[:-1]
        if shown:
            blit(buf, shown, bx + 4, y, ink, 1)
        blit(buf, ip, ip_x, y, dim, 1)
        y += line_h + gap


PING_HOST = "8.8.8.8"
PING_COUNT = 4
_PING_TIME = re.compile(r"time[=<]([\d.]+)")
_PING_SEQ = re.compile(r"(?:icmp_)?seq=(\d+)")
_PING_TTL = re.compile(r"ttl=(\d+)")
_PING_SENT = re.compile(r"(\d+) packets transmitted")


def start_ping(screen):
    if screen.ping and screen.ping["phase"] == "running":
        return
    state = {"phase": "running", "times": [], "sent": None, "last": "", "error": ""}
    screen.ping = state
    screen.ping_rev += 1
    threading.Thread(target=_ping_worker, args=(screen, state), daemon=True).start()


def _ping_worker(screen, state):
    # -w caps the whole run so a dead uplink cannot hold the page on RUNNING.
    try:
        proc = subprocess.Popen(
            ["ping", "-c", str(PING_COUNT), "-w", "10", PING_HOST],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
    except OSError:
        state["error"] = "PING NOT FOUND"
        state["phase"] = "failed"
        screen.ping_rev += 1
        return
    for raw in proc.stdout:
        line = raw.decode("utf-8", "replace").strip()
        took = _PING_TIME.search(line)
        sent = _PING_SENT.search(line)
        if took:
            ms = float(took.group(1))
            state["times"].append(ms)
            seq = _PING_SEQ.search(line)
            ttl = _PING_TTL.search(line)
            parts = []
            if seq:
                parts.append("SEQ %s" % seq.group(1))
            if ttl:
                parts.append("TTL %s" % ttl.group(1))
            parts.append("TIME %s MS" % _ms_text(ms))
            state["last"] = "  ".join(parts)
        elif sent:
            state["sent"] = int(sent.group(1))
        elif line.lower().startswith("ping:"):
            state["error"] = line[5:].strip()
        screen.ping_rev += 1
    proc.wait()
    state["phase"] = "done" if state["times"] else "failed"
    screen.ping_rev += 1


def _ms_text(ms):
    if ms < 10:
        return "%.1f" % ms
    return "%d" % int(round(ms))


def _fit(text, room):
    while text and text_width(text, 1) > room:
        text = text[:-1]
    return text


def paint_ping(buf, state, big):
    ink = (244, 247, 252)
    dim = (186, 220, 228)
    line_h = 7
    gap = 2
    step = line_h + gap
    y = max(1, (CLIENT_LIST_H - (4 * line_h + 3 * gap)) // 2)
    phase = "IDLE" if state is None else state["phase"].upper()
    status_ink = {"DONE": (120, 230, 110), "FAILED": (255, 110, 90)}.get(phase, dim)
    blit(buf, "PING " + PING_HOST, 4, y, ink, 1)
    blit(buf, phase, W - 4 - text_width(phase, 1), y, status_ink, 1)
    if state is None:
        return
    times = list(state["times"])
    got = len(times)
    blit(buf, "REPLIES %d/%d" % (got, PING_COUNT), 4, y + step, ink, 1)
    if state["phase"] != "running":
        sent = state["sent"] or PING_COUNT
        loss = "LOSS %d%%" % (100 * max(0, sent - got) // sent)
        blit(buf, loss, W - 4 - text_width(loss, 1), y + step, ink, 1)
    if times:
        rtt = "MIN %s  AVG %s  MAX %s MS" % (
            _ms_text(min(times)),
            _ms_text(sum(times) / len(times)),
            _ms_text(max(times)),
        )
        blit(buf, rtt, 4, y + 2 * step, ink, 1)
    detail = state["error"] or state["last"]
    if detail:
        blit(buf, _fit(detail.upper(), W - 8), 4, y + 3 * step, dim, 1)
    if state["phase"] == "running":
        headline = "%s MS" % _ms_text(times[-1]) if times else "WAITING"
    elif times:
        headline = "AVG %s MS" % _ms_text(sum(times) / len(times))
    else:
        headline = "NO REPLY"
    scale = 2 if text_width(headline, 2) <= big[2] - 8 else 1
    center_line(buf, headline, big, status_ink if state["phase"] != "running" else ink, scale)


def present(fd, buf):
    fbutil._present(fd, buf)


_WAIT_BASE = None


def paint_wait(buf, tick):
    global _WAIT_BASE
    if _WAIT_BASE is None:
        base = bytearray(fbutil.FB_BYTES)
        paint_backdrop(base)
        _WAIT_BASE = base
    buf[:] = _WAIT_BASE
    label = "PLEASE WAIT"
    width = text_width(label)
    blit(buf, label, max(4, (W - width) // 2), 22, (236, 242, 248))
    track_w = 140
    track_x = (W - track_w) // 2
    track_y = 48
    fill(buf, track_x, track_y, track_w, 6, (22, 52, 58))
    mark = 28
    travel = track_w - mark
    pos = (tick * 8) % (travel * 2)
    if pos > travel:
        pos = travel * 2 - pos
    fill(buf, track_x + pos, track_y, mark, 6, (72, 196, 206))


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


def stamp_loading(buf):
    label = "LOADING..."
    tw = text_width(label)
    th = 7 * SCALE
    pad = 8
    bw = tw + pad * 2
    bh = th + pad * 2
    x = max(0, (W - bw) // 2)
    y = max(0, (H - bh) // 2)
    fill_round(buf, x, y, bw, bh, (8, 10, 16), 150, 8)
    blit(buf, label, x + pad, y + pad, (236, 242, 248))
    return x, y, bw, bh


def show_loading(fd, buf):
    stamp_loading(buf)
    present(fd, buf)


IDLE_CONF = "/etc/dagganet-idle.conf"
IDLE_PID = "/var/run/dagganet-idle.pid"
IDLE_DAEMON = os.path.join(HERE, "idle_daemon.sh")
IDLE_SERVICE = "/etc/init.d/dagganet-idle"


def idle_running():
    try:
        return subprocess.call(
            ["pgrep", "-f", "/root/dagganet/lcd/idle_daemon[.]sh"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) == 0
    except OSError:
        return False


def write_idle_setting(key, value):
    lines = []
    try:
        with open(IDLE_CONF, "r") as handle:
            lines = handle.read().splitlines()
    except OSError:
        lines = []
    entry = "%s=%s" % (key, value)
    found = False
    out = []
    for line in lines:
        if line.startswith(key + "="):
            out.append(entry)
            found = True
        else:
            out.append(line)
    if not found:
        out.insert(0, entry)
    try:
        with open(IDLE_CONF, "w") as handle:
            handle.write("\n".join(out) + "\n")
    except OSError:
        pass


def write_idle_enabled(on):
    write_idle_setting("enabled", "1" if on else "0")


def read_idle_minutes():
    # Same default and limits as load_conf in idle_daemon.sh.
    try:
        with open(IDLE_CONF, "r") as handle:
            for line in handle:
                if line.startswith("minutes="):
                    value = line[len("minutes="):].strip().strip('"')
                    if value.isdigit():
                        return max(1, min(1440, int(value)))
                    break
    except OSError:
        pass
    return 1


def write_idle_minutes(minutes):
    write_idle_setting("minutes", str(minutes))


# Taps in a row only move the number. The file is written once they stop.
IDLE_SAVE_DELAY = 1.5


def cycle_idle_minutes(screen):
    # 1 to 10 in turn. A longer time set on the LuCI page goes back to 1.
    screen.idle_minutes = screen.idle_minutes + 1 if screen.idle_minutes < 10 else 1
    screen.idle_save_at = time.monotonic() + IDLE_SAVE_DELAY


def save_idle_minutes(screen, now=None):
    # Writes a pending timeout once its delay has passed. now=None forces it.
    due = screen.idle_save_at
    if due is None or (now is not None and now < due):
        return
    screen.idle_save_at = None
    write_idle_minutes(screen.idle_minutes)


def stop_legacy_idle():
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


def toggle_idle(screen):
    on = not screen.idle_on
    write_idle_enabled(on)
    if os.path.isfile(IDLE_SERVICE):
        if on:
            subprocess.call(
                [IDLE_SERVICE, "enable"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            subprocess.call(
                [IDLE_SERVICE, "restart"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.call(
                [IDLE_SERVICE, "stop"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    elif on:
        subprocess.call(
            [
                "start-stop-daemon", "-S", "-b", "-m",
                "-p", IDLE_PID, "-x", "/bin/sh", "--", IDLE_DAEMON,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        stop_legacy_idle()
    screen.idle_on = idle_running() if on else False


FAN_OVERRIDE = os.path.join(os.path.dirname(HERE), "fan", "fan_override.sh")
FAN_PWM = "/etc/dagganet-fan-pwm"
FAN_MODE = "/etc/dagganet-fan.mode"
FAN_HOLD_PID = "/var/run/dagganet-fanhold.pid"
FAN_SERVICE = "/etc/init.d/dagganet-fan"


def read_cpu_c():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as handle:
            return int(handle.read().strip()) // 1000
    except (OSError, ValueError):
        return None


def read_mem_pct():
    total = None
    avail = None
    try:
        handle = open("/proc/meminfo", "r")
    except OSError:
        return None
    try:
        for line in handle:
            if line.startswith("MemTotal:"):
                total = int(line.split()[1])
            elif line.startswith("MemAvailable:"):
                avail = int(line.split()[1])
    except (OSError, ValueError, IndexError):
        return None
    finally:
        handle.close()
    if not total or avail is None:
        return None
    used = total - avail
    if used < 0:
        used = 0
    return used * 100 // total


def read_cpu_pct(prev):
    try:
        handle = open("/proc/stat", "r")
    except OSError:
        return None, prev
    try:
        parts = handle.readline().split()
    finally:
        handle.close()
    try:
        nums = [int(part) for part in parts[1:]]
    except ValueError:
        return None, prev
    if len(nums) < 4:
        return None, prev
    idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
    total = sum(nums)
    if prev is None or total <= prev[0]:
        held = None if prev is None else prev[2]
        return held, (total, idle, held)
    spent = total - prev[0]
    idle_d = idle - prev[1]
    if idle_d < 0:
        idle_d = 0
    pct = int(round(100 * (spent - idle_d) / float(spent)))
    if pct < 0:
        pct = 0
    elif pct > 100:
        pct = 100
    return pct, (total, idle, pct)


def _rate_text(per_sec):
    # per_sec is bytes. Show kilobits, megabits, or gigabits (1000-based).
    if per_sec < 0:
        per_sec = 0
    value = float(per_sec) * 8.0
    suffix = "K"
    if value >= 1000000000:
        value /= 1000000000.0
        suffix = "G"
    elif value >= 1000000:
        value /= 1000000.0
        suffix = "M"
    else:
        value /= 1000.0
    if value >= 10:
        return "%d%s" % (int(value), suffix)
    text = "%.1f" % value
    if text.endswith(".0"):
        text = text[:-2]
    return text + suffix


def _iface_bytes(dev):
    base = "/sys/class/net/%s/statistics/" % dev
    try:
        with open(base + "tx_bytes", "r") as handle:
            tx = int(handle.read().strip())
        with open(base + "rx_bytes", "r") as handle:
            rx = int(handle.read().strip())
    except (OSError, ValueError):
        return None, None
    return tx, rx


def _wan_device():
    try:
        handle = open("/proc/net/route", "r")
    except OSError:
        return None
    try:
        handle.readline()
        for line in handle:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "00000000" and not parts[0].startswith("br-"):
                return parts[0]
    finally:
        handle.close()
    return None


def read_wan_rates(prev, up, down):
    # prev is (time, tx, rx, dev, dev_at). tx on the uplink is upload.
    now = time.monotonic()
    dev = None if prev is None else prev[3]
    dev_at = 0.0 if prev is None else prev[4]
    if not dev or now - dev_at > 15:
        found = _wan_device()
        if found:
            dev = found
        dev_at = now
    if not dev:
        return "--", "--", None
    tx, rx = _iface_bytes(dev)
    if tx is None:
        return "--", "--", (now, None, None, dev, dev_at)
    if prev is None or prev[1] is None or prev[3] != dev:
        return up, down, (now, tx, rx, dev, dev_at)
    dt = now - prev[0]
    if dt < 0.4:
        return up, down, prev
    return _rate_text((tx - prev[1]) / dt), _rate_text((rx - prev[2]) / dt), (now, tx, rx, dev, dev_at)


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


def fan_override_on():
    # The mode file is the boot setting. Trust it once the service exists,
    # including the moment before the hold process has written its pid.
    if os.path.isfile(FAN_SERVICE):
        try:
            with open(FAN_MODE, "r") as handle:
                return handle.read().strip() == "override"
        except OSError:
            return False
    return fan_hold_running()


def read_fan_duty():
    try:
        with open(FAN_PWM, "r") as handle:
            return int(handle.read().strip())
    except (OSError, ValueError):
        return 0


def refresh_fan(screen):
    screen.cpu_c = read_cpu_c()
    screen.rpm = read_rpm()
    screen.fan_stock = not fan_override_on()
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


# The GL.iNet admin panel's screen brightness, 1 to 10.
GL_SCREEN_CONF = "/etc/config/gl_screen"
BRIGHT_LEVELS = 10


def read_brightness():
    try:
        with open(GL_SCREEN_CONF, "r") as handle:
            for line in handle:
                parts = line.split()
                if len(parts) >= 3 and parts[0] == "option" and parts[1] == "BRIGHTNESS":
                    value = parts[2].strip("'\"")
                    if value.isdigit() and 1 <= int(value) <= BRIGHT_LEVELS:
                        return int(value)
    except OSError:
        pass
    return BRIGHT_LEVELS


def apply_brightness(level):
    # Same rule as set_brightness in /etc/gl_screen/platform.sh: 1 to 9 go
    # straight to the panel and 10 is its full brightness.
    for path in glob.glob("/sys/class/backlight/*/brightness"):
        try:
            with open(os.path.join(os.path.dirname(path), "max_brightness"), "r") as handle:
                top = int(handle.read().strip())
            with open(path, "w") as handle:
                handle.write("%d\n" % (top if level >= BRIGHT_LEVELS else min(level, top)))
        except (OSError, ValueError):
            continue
        return


def save_brightness(level):
    # brightness_sync.sh applies a saved change by itself, and gl_screen
    # reads it the next time it starts.
    subprocess.call(
        ["uci", "set", "gl_screen.generic.BRIGHTNESS=%d" % level],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    subprocess.call(
        ["uci", "commit", "gl_screen"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def open_brightness(screen):
    screen.bright = read_brightness()
    screen.bright_saved = screen.bright


def set_brightness(screen, level):
    level = max(1, min(BRIGHT_LEVELS, level))
    screen.bright = level
    apply_brightness(level)
    if level != screen.bright_saved:
        save_brightness(level)
        screen.bright_saved = level


def slide_brightness(screen, x):
    # Follows the finger without saving. finish_brightness saves on release.
    bx, _by, bw, _bh = screen.bright_slider()
    level = max(1, min(BRIGHT_LEVELS, 1 + (x - bx) * BRIGHT_LEVELS // bw))
    if level == screen.bright:
        return False
    screen.bright = level
    apply_brightness(level)
    return True


def finish_brightness(screen):
    set_brightness(screen, screen.bright)


SCRIPT_DIR = os.path.join(os.path.dirname(HERE), "custom-scripts")
BUTTONS_CONF = "/etc/dagganet-buttons.conf"
BUTTONS_STATE = "/etc/dagganet-button-state"
_SCRIPT_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-"
_LABEL_CHARS = _SCRIPT_CHARS[:62] + " "


def _script_name_ok(name):
    if not name or len(name) > 64:
        return False
    if name[0] not in _SCRIPT_CHARS[:62]:
        return False
    for ch in name:
        if ch not in _SCRIPT_CHARS:
            return False
    return True


def _label_ok(label):
    if not label or len(label) > 16:
        return False
    for ch in label:
        if ch not in _LABEL_CHARS:
            return False
    return True


def button_tag():
    try:
        st = os.stat(BUTTONS_CONF)
    except OSError:
        return "none"
    return "%d-%d" % (int(st.st_mtime), st.st_size)


def load_custom_buttons():
    slots = {}
    current = {}

    def take():
        raw = current.get("slot", "")
        if raw not in ("1", "2", "3", "4") or current.get("enabled") != "1":
            return
        label = current.get("label", "")
        script = current.get("script", "")
        mode = current.get("mode", "")
        if mode not in ("oneshot", "toggle"):
            return
        if not _label_ok(label) or not _script_name_ok(script):
            return
        if not os.path.isfile(os.path.join(SCRIPT_DIR, script)):
            return
        slots[int(raw) - 1] = {
            "label": label,
            "script": script,
            "mode": mode,
            "confirm": current.get("confirm", "0") == "1",
        }

    try:
        handle = open(BUTTONS_CONF, "r")
    except OSError:
        return {}
    try:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key == "slot" and current:
                take()
                current = {}
            current[key] = value.strip()
        if current:
            take()
    finally:
        handle.close()
    return slots


def load_toggle_state():
    state = {}
    try:
        handle = open(BUTTONS_STATE, "r")
    except OSError:
        return state
    try:
        for line in handle:
            if "=" not in line:
                continue
            script, value = line.strip().split("=", 1)
            if _script_name_ok(script) and value in ("on", "off"):
                state[script] = value == "on"
    finally:
        handle.close()
    return state


def save_toggle_state(state):
    lines = []
    for script in sorted(state):
        if _script_name_ok(script):
            lines.append("%s=%s" % (script, "on" if state[script] else "off"))
    try:
        handle = open(BUTTONS_STATE, "w")
    except OSError:
        return
    try:
        handle.write("\n".join(lines) + ("\n" if lines else ""))
    finally:
        handle.close()


def run_custom(screen, fd, buf, name):
    slot = screen._custom_slot(name)
    spec = None if slot is None else screen.custom.get(slot)
    screen.page = "home"
    screen.pressed = None
    if spec is None:
        return
    cmd = ["/bin/sh", os.path.join(SCRIPT_DIR, spec["script"])]
    if spec["mode"] == "toggle":
        cmd.append("off" if screen.toggle_on.get(spec["script"]) else "on")
    try:
        status = subprocess.call(cmd, timeout=30)
    except OSError:
        status = 1
    except subprocess.TimeoutExpired:
        status = 1
    if status == 0:
        if spec["mode"] == "toggle":
            screen.toggle_on[spec["script"]] = cmd[-1] == "on"
            save_toggle_state(screen.toggle_on)
            screen.custom_note[slot] = ""
        else:
            screen.custom_note[slot] = "OK"
    else:
        screen.custom_note[slot] = "FAILED"


def act(name, screen, fd, buf, x, y, raw_x, raw_y):
    if name != "idletime":
        save_idle_minutes(screen)
    if name == "no":
        screen.page = "home"
        return
    if name == "yes":
        run_custom(screen, fd, buf, screen.confirm_action)
        return
    slot = screen._custom_slot(name)
    if slot is not None:
        screen.refresh_buttons()
        spec = screen.custom.get(slot)
        if not spec:
            return
        if spec["confirm"]:
            if spec["mode"] == "toggle":
                nxt = "OFF" if screen.toggle_on.get(spec["script"]) else "ON"
                screen.confirm_title = spec["label"] + " " + nxt + "?"
            else:
                screen.confirm_title = spec["label"] + "?"
            screen.confirm_action = name
            screen.page = "confirm"
            return
        run_custom(screen, fd, buf, name)
        return
    shows = {
        "marquee": ["/bin/sh", os.path.join(HERE, "text_marquee.sh")],
        "matrix": [sys.executable, os.path.join(HERE, "demos", "matrix.py")],
        "starfield": [sys.executable, os.path.join(HERE, "demos", "starfield.py")],
        "plasma": [sys.executable, os.path.join(HERE, "demos", "plasma.py")],
        "mystify": [sys.executable, os.path.join(HERE, "demos", "mystify.py")],
        "party": [sys.executable, os.path.join(HERE, "demos", "party.py")],
        "comet": [sys.executable, os.path.join(HERE, "demos", "comet.py")],
        "life": [sys.executable, os.path.join(HERE, "demos", "life.py")],
        "fish": [sys.executable, os.path.join(HERE, "demos", "fish.py")],
        "castaway": [sys.executable, os.path.join(HERE, "demos", "castaway.py")],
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
    if name == "bright":
        screen.page = "bright"
        open_brightness(screen)
        return
    if name == "brightback":
        screen.page = "home"
        return
    if name == "savers":
        screen.page = "savers"
        screen.idle_on = idle_running()
        screen.idle_minutes = read_idle_minutes()
        return
    if name == "idletime":
        cycle_idle_minutes(screen)
        return
    if name == "saversback":
        screen.page = "home"
        return
    if name == "saversnext":
        screen.page = "savers2"
        return
    if name == "saversprev":
        screen.page = "savers"
        return
    if name == "clients":
        screen.client_page = 0
        screen.page = "clients"
        return
    if name == "clientsback":
        screen.page = "home"
        return
    if name == "debug":
        screen.page = "debug"
        start_ping(screen)
        return
    if name == "pingagain":
        start_ping(screen)
        return
    if name == "debugback":
        screen.page = "home"
        return
    if name in ("clientprev", "clientnext"):
        pages = max(1, (len(screen.clients) + CLIENT_ROWS - 1) // CLIENT_ROWS)
        step = -1 if name == "clientprev" else 1
        screen.client_page = (screen.client_page + step) % pages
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


def _live_loop(screen):
    # Stat and client reads stay off the touch loop. ubus can take a while.
    while True:
        try:
            screen.clients = load_clients()
        except Exception:
            pass
        time.sleep(1.0)
        try:
            screen.sample_meters()
        except Exception:
            pass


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
    screen = Screen()
    screen.sample_meters()
    threading.Thread(target=_live_loop, args=(screen,), daemon=True).start()
    buf = bytearray(fbutil.FB_BYTES)
    fd = os.open(fbutil.FB_DEV, os.O_RDWR)
    snap = load_home_snapshot(screen.idle_on, screen._btn_tag)
    if snap is not None:
        present(fd, snap)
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
                if screen.page == "debug":
                    wait = 0.25
                elif screen.page in ("fan", "home", "clients"):
                    wait = 1.0
                else:
                    wait = None
                if screen.idle_save_at is not None:
                    left = max(0.0, screen.idle_save_at - time.monotonic())
                    wait = left if wait is None else min(wait, left)
                ready, _write, _err = select.select([touch, wake_r], [], [], wait)
                save_idle_minutes(screen, time.monotonic())
                if not ready:
                    if screen.page == "fan" and not stop:
                        refresh_fan(screen)
                        screen.paint(buf)
                        present(fd, buf)
                    elif screen.page == "home" and not stop:
                        if clock_text() != screen.clock_shown or len(screen.clients) != screen.client_count_shown or screen.meter_tag() != screen.meter_shown:
                            screen.paint(buf)
                            present(fd, buf)
                    elif screen.page == "clients" and not stop and tuple(screen.clients) != screen.clients_shown:
                        screen.paint(buf)
                        present(fd, buf)
                    elif screen.page == "debug" and not stop and screen.ping_rev != screen.ping_shown:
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
                        if held == "bslider":
                            # The slider keeps the finger even when it slides off.
                            if slide_brightness(screen, x):
                                screen.paint(buf)
                                present(fd, buf)
                        elif held != name:
                            held = name
                            screen.pressed = name
                            if name == "bslider":
                                slide_brightness(screen, x)
                            screen.paint(buf)
                            present(fd, buf)
                    else:
                        chosen = held
                        held = None
                        screen.pressed = None
                        if chosen == "bslider":
                            finish_brightness(screen)
                        elif chosen and chosen == screen.hit(x, y):
                            act(chosen, screen, fd, buf, x, y, pending_x, pending_y)
                        screen.paint(buf)
                        present(fd, buf)
    finally:
        save_idle_minutes(screen)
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
