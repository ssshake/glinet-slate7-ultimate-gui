#!/usr/bin/env python3
# Pending screen while gl_screen is still shutting down. No buttons.
# Replaces this process with ui.py once the stock screen is inactive.
#   python3 /root/dagganet/lcd/handoff.py

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "demos"))

import fbutil
import ui

STATUS = "/etc/init.d/gl_screen"
LIMIT = 20
BG = (18, 22, 28)
FG = (170, 186, 198)
MARK = (120, 150, 170)


def paint_wait(buf, tick):
    ui.fill(buf, 0, 0, ui.W, ui.H, BG)
    label = "PLEASE WAIT"
    width = ui.text_width(label)
    ui.blit(buf, label, max(4, (ui.W - width) // 2), 22, FG)
    track_w = 140
    track_x = (ui.W - track_w) // 2
    track_y = 48
    ui.fill(buf, track_x, track_y, track_w, 6, (36, 42, 50))
    mark = 28
    travel = track_w - mark
    pos = (tick * 8) % (travel * 2)
    if pos > travel:
        pos = travel * 2 - pos
    ui.fill(buf, track_x + pos, track_y, mark, 6, MARK)


def gl_screen_inactive():
    try:
        proc = subprocess.run(
            [STATUS, "status"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
    except OSError:
        return False
    text = proc.stdout.decode("utf-8", "replace").lower()
    return "inactive" in text


def main():
    subprocess.Popen(
        [STATUS, "stop"],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    fbutil.prime_left_column()
    buf = bytearray(fbutil.FB_BYTES)
    fd = os.open(fbutil.FB_DEV, os.O_RDWR)
    deadline = time.monotonic() + LIMIT
    tick = 0
    try:
        while time.monotonic() < deadline:
            for _ in range(6):
                paint_wait(buf, tick)
                tick += 1
                ui.present(fd, buf)
            if gl_screen_inactive():
                break
        paint_wait(buf, tick)
        ui.present(fd, buf)
    finally:
        os.close(fd)
    os.execv(sys.executable, [sys.executable, os.path.join(HERE, "ui.py"), "--switch"])


if __name__ == "__main__":
    main()
