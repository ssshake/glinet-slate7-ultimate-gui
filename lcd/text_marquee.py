#!/usr/bin/env python3
# Side port of text_marquee.sh. The web UI still runs the shell script.
# On the router: python3 /root/dagganet/lcd/text_marquee.py

import mmap
import os
import signal
import subprocess
import sys
import threading
import time

TEXT_FILE = "/etc/dagganet-marquee.txt"
TEXT_FALLBACK = "/tmp/dagganet-marquee.txt"
ERR_FILE = "/tmp/dagganet-marquee.err"
FB_DEV = "/dev/fb0"
TOUCH_DEV = "/dev/input/event0"
FB_SIZE = 43168
STRIDE = 152
WINDOW = 284
SPEED_S = 0.035
MAX_CHARS = 1000
BLK16 = bytes(16)
BLK20 = bytes(20)
BLANK = bytes(STRIDE)

COLORS = {
    "black": (0x00, 0x00),
    "silver": (0x18, 0xC6),
    "gray": (0x10, 0x84),
    "white": (0xFF, 0xFF),
    "maroon": (0x00, 0x80),
    "red": (0x00, 0xF8),
    "purple": (0x10, 0x80),
    "fuchsia": (0x1F, 0xF8),
    "green": (0x00, 0x04),
    "lime": (0xE0, 0x07),
    "olive": (0x00, 0x84),
    "yellow": (0xE0, 0xFF),
    "navy": (0x10, 0x00),
    "blue": (0x1F, 0x00),
    "teal": (0x10, 0x04),
    "aqua": (0xFF, 0x07),
}

LEGACY = {
    "CYN": "aqua",
    "CYN!": "aqua!",
    "MAG": "fuchsia",
    "MAG!": "fuchsia!",
    "GRN": "lime",
    "GRN!": "lime!",
    "YEL": "yellow",
    "YEL!": "yellow!",
    "grey": "gray",
    "grey!": "gray!",
}

GLYPHS = {
    "A": "0111111 1001000 1001000 1001000 0111111",
    "B": "1111111 1001001 1001001 1001001 0110110",
    "C": "0111110 1000001 1000001 1000001 0100010",
    "D": "1111111 1000001 1000001 1000001 0111110",
    "E": "1111111 1001001 1001001 1001001 1000001",
    "F": "1111111 1001000 1001000 1001000 1000000",
    "G": "0111110 1000001 1001001 1001001 0101111",
    "H": "1111111 0001000 0001000 0001000 1111111",
    "I": "1000001 1000001 1111111 1000001 1000001",
    "J": "0000010 0000001 1000001 1111110 1000000",
    "K": "1111111 0001000 0010100 0100010 1000001",
    "L": "1111111 0000001 0000001 0000001 0000001",
    "M": "1111111 0100000 0010000 0100000 1111111",
    "N": "1111111 0100000 0010000 0001000 1111111",
    "O": "0111110 1000001 1000001 1000001 0111110",
    "P": "1111111 1001000 1001000 1001000 0110000",
    "Q": "0111110 1000001 1000101 1000010 0111101",
    "R": "1111111 1001000 1001100 1001010 0110001",
    "S": "0110001 1001001 1001001 1001001 1000110",
    "T": "1000000 1000000 1111111 1000000 1000000",
    "U": "1111110 0000001 0000001 0000001 1111110",
    "V": "1111100 0000010 0000001 0000010 1111100",
    "W": "1111111 0000010 0001100 0000010 1111111",
    "X": "1100011 0010100 0001000 0010100 1100011",
    "Y": "1100000 0010000 0001111 0010000 1100000",
    "Z": "1000011 1000101 1001001 1010001 1100001",
    "0": "0111110 1000101 1001001 1010001 0111110",
    "1": "0000000 0100001 1111111 0000001 0000000",
    "2": "0100001 1000011 1000101 1001001 0110001",
    "3": "1000010 1000001 1010001 1101001 1000110",
    "4": "0001100 0010100 0100100 1111111 0000100",
    "5": "1110010 1010001 1010001 1010001 1001110",
    "6": "0011110 0101001 1001001 1001001 0000110",
    "7": "1000000 1000111 1001000 1010000 1100000",
    "8": "0110110 1001001 1001001 1001001 0110110",
    "9": "0110000 1001001 1001001 1001010 0111100",
    "!": "0000000 0000000 1111101 0000000 0000000",
    "?": "0100000 1000000 1000101 1001000 0110000",
    "-": "0001000 0001000 0001000 0001000 0001000",
    ",": "0000000 0000101 0000110 0000000 0000000",
    ":": "0000000 0110110 0110110 0000000 0000000",
    "/": "0000011 0000100 0001000 0010000 1100000",
    "(": "0000000 0011100 0100010 1000001 0000000",
    ")": "0000000 1000001 0100010 0011100 0000000",
    ".": "0000000 0000011 0000011 0000000",
    "@": "0111110 1000001 1011101 1010101 0111100",
    "#": "0010100 1111111 0010100 1111111 0010100",
    "$": "0010010 0101010 1111111 0101010 0100100",
    "%": "1100001 1100110 0001000 0110011 1000011",
    "^": "0010000 0100000 1000000 0100000 0010000",
    "&": "0110110 1001001 1010101 0100010 0000101",
    "*": "0010100 0001000 0111110 0001000 0010100",
    "_": "0000001 0000001 0000001 0000001 0000001",
    "=": "0010100 0010100 0010100 0010100 0010100",
    "+": "0001000 0001000 0111110 0001000 0001000",
    "[": "0000000 1111111 1000001 1000001 0000000",
    "]": "0000000 1000001 1000001 1111111 0000000",
    "{": "0000000 0001000 1110111 1000001 0000000",
    "}": "0000000 1000001 1110111 0001000 0000000",
    "\\": "1000000 0110000 0001000 0000110 0000001",
    "|": "0000000 0000000 1111111 0000000 0000000",
    ";": "0000000 0000001 0110110 0110100 0000000",
    "'": "0000000 0010000 1100000 0000000 0000000",
    '"': "0010000 1100000 0010000 1100000 0000000",
    "<": "0001000 0010100 0100010 1000001 0000000",
    ">": "0000000 1000001 0100010 0010100 0001000",
    "`": "0000000 1000000 0100000 0010000 0000000",
    "~": "0001000 0010000 0001000 0001000 0010000",
}

SYMBOLS = {
    "☺": "0111110 1000001 1010101 1000011 1010101 1000001 0111110",
    "☻": "0111110 1111111 1101011 1111101 1101011 1111111 0111110",
    "▀": "1111000 1111000 1111000 1111000 1111000",
    "▄": "0001111 0001111 0001111 0001111 0001111",
    "█": "1111111 1111111 1111111 1111111 1111111",
    "▌": "1111111 1111111 1111111 0000000 0000000",
    "▐": "0000000 0000000 1111111 1111111 1111111",
    "░": "1010101 0000000 1010101 0000000 1010101",
    "▒": "1010101 0101010 1010101 0101010 1010101",
    "▓": "0101010 1111111 0101010 1111111 0101010",
    "■": "0111110 0111110 0111110 0111110 0111110",
    "□": "1111111 1000001 1000001 1000001 1111111",
    "▪": "0000000 0011100 0011100 0011100 0000000",
    "▫": "0000000 0011100 0010100 0011100 0000000",
    "▬": "0011100 0011100 0011100 0011100 0011100",
    "▲": "0000100 0001100 0011100 0111100 0011100 0001100 0000100",
    "►": "1111111 0111110 0011100 0001000 0000000",
    "▼": "0010000 0011000 0011100 0011110 0011100 0011000 0010000",
    "◄": "0000000 0001000 0011100 0111110 1111111",
    "♫": "0000110 1111110 1000000 1000110 1111110",
    "♪": "0000010 0000111 1111110 0100000 0010000",
    "↑": "0010000 0110000 1111111 0110000 0010000",
    "●": "0011100 0111110 1111111 1111111 1111111 0111110 0011100",
    "♦": "0001000 0011100 0111110 1111111 0111110 0011100 0001000",
}

UPPER = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def color_bytes(name):
    lo, hi = COLORS[name]
    return bytes((lo, hi)) * 8


def column_slice(bits, ink):
    parts = [BLK20]
    for i in range(7):
        bit = bits[i] if i < len(bits) else "0"
        parts.append(ink if bit == "1" else BLK16)
    parts.append(BLK20)
    blob = b"".join(parts)
    if len(blob) != STRIDE:
        raise RuntimeError("column is %s bytes" % len(blob))
    return blob


def pattern_for(ch):
    if ch in SYMBOLS:
        return SYMBOLS[ch]
    glyph = GLYPHS.get(ch)
    if glyph is None and ch.isalpha():
        glyph = GLYPHS.get(ch.upper())
    return glyph


class Builder(object):
    def __init__(self):
        self.entries = []
        self.idx = 0
        self.used = 0
        self.any_blink = False
        self.ink = color_bytes("aqua")
        self.blink = False

    def blanks(self, count):
        self.entries.append((count, True, BLANK))
        self.idx += count

    def column(self, bits):
        self.entries.append((6, not self.blink, column_slice(bits, self.ink)))
        self.idx += 6

    def draw(self, text):
        for ch in text:
            if self.used >= MAX_CHARS:
                return
            if ch == " ":
                self.blanks(12)
                self.used += 1
                continue
            pattern = pattern_for(ch)
            if not pattern:
                continue
            for bits in pattern.split():
                self.column(bits)
            self.blanks(6)
            self.used += 1

    def add_line(self, line):
        if not line or self.used >= MAX_CHARS:
            return
        color = line.split(":", 1)[0]
        color = LEGACY.get(color, color)
        blink = False
        if color.endswith("!") and color[:-1] in COLORS:
            blink = True
            color = color[:-1]
        if ":" in line and color in COLORS:
            text = line.split(":", 1)[1]
        else:
            text = line
            color = "aqua"
            blink = False
        text = text.translate(UPPER)
        if not text:
            return
        self.ink = color_bytes(color)
        self.blink = blink
        if blink:
            self.any_blink = True
        self.draw(text)


def expand(entries, off):
    chunks = []
    for count, keep, data in reversed(entries):
        piece = data if keep or not off else BLANK
        chunks.append(piece * count)
    once = b"".join(chunks)
    return once + once


def frame_at(strip, offset):
    start = offset * STRIDE
    need = WINDOW * STRIDE
    chunk = strip[start:start + need]
    if len(chunk) < need:
        chunk += bytes(need - len(chunk))
    return chunk


def text_path():
    try:
        if os.path.getsize(TEXT_FILE) > 0:
            return TEXT_FILE
    except OSError:
        pass
    try:
        if os.path.getsize(TEXT_FALLBACK) > 0:
            return TEXT_FALLBACK
    except OSError:
        pass
    return None


def load_lines(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    return raw.decode("utf-8").splitlines()


def compile_text(lines):
    builder = Builder()
    for line in lines:
        builder.add_line(line)
    if builder.idx <= 0:
        return None
    builder.blanks(48)
    on = expand(builder.entries, False)
    off = expand(builder.entries, True) if builder.any_blink else None
    return on, off, builder.idx, builder.any_blink


def fail(message):
    try:
        with open(ERR_FILE, "w") as fh:
            fh.write(message + "\n")
    except OSError:
        pass
    sys.stderr.write(message + "\n")
    sys.exit(1)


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
                # One event is 24 bytes on this router. A shorter read
                # returns EINVAL and must not be treated as a touch.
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


def hold_script():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, "screen_hold.sh")


def screen_acquire():
    try:
        out = subprocess.check_output(
            ["/bin/sh", hold_script(), "acquire"],
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return ""
    return out.decode().strip()


def screen_release(token):
    if not token:
        return
    subprocess.call(
        ["/bin/sh", hold_script(), "release", token],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def play(on, off, total, any_blink):
    stop = threading.Event()

    def handle(signum, frame):
        stop.set()

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)
    token = screen_acquire()
    if not token:
        return
    try:
        _play(stop, on, off, total, any_blink)
    finally:
        screen_release(token)


def _play(stop, on, off, total, any_blink):
    threading.Thread(target=watch_touch, args=(stop,), daemon=True).start()
    show = on
    offset = total
    phase = 0
    with open(FB_DEV, "r+b") as fb:
        mm = mmap.mmap(fb.fileno(), FB_SIZE)
        try:
            while not stop.is_set():
                mm[:] = frame_at(show, offset)
                mm.flush()
                offset -= 2
                if offset <= 0:
                    offset = total
                if any_blink:
                    phase += 1
                    if phase >= 12:
                        phase = 0
                        show = off if show is on else on
                stop.wait(SPEED_S)
        finally:
            mm.close()


def main():
    path = text_path()
    if not path:
        fail("marquee text file is empty")
    lines = load_lines(path)
    compiled = compile_text(lines)
    if not compiled:
        fail("nothing to draw from %s" % path)
    on, off, total, any_blink = compiled
    play(on, off, total, any_blink)


if __name__ == "__main__":
    main()
