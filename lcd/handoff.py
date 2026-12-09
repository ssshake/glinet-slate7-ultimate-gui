#!/usr/bin/env python3
# Pending screen while gl_screen is still shutting down. No buttons.
# Replaces this process with ui.py once the stock screen is gone.
#   python3 /root/dagganet/lcd/handoff.py

import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "demos"))

import fbutil
import ui

def animate_until(done):
    buf = bytearray(fbutil.FB_BYTES)
    # Decode and draw the wallpaper before touching the panel, so the
    # transition opens on that picture instead of a black frame.
    ui.paint_wait(buf, 0)
    fbutil.flash(buf)
    # Build the button picture while the bar keeps moving.
    ui._SHARE = True
    worker = threading.Thread(target=ui.warm_home)
    worker.start()
    fd = os.open(fbutil.FB_DEV, os.O_RDWR)
    tick = 1
    deadline = time.monotonic() + 20
    try:
        while time.monotonic() < deadline:
            ui.paint_wait(buf, tick)
            tick += 1
            ui.present(fd, buf)
            if done() and not worker.is_alive():
                break
            time.sleep(0.05)
    finally:
        worker.join()
        os.close(fd)


def main():
    proc = subprocess.Popen(
        ["/bin/sh", os.path.join(HERE, "screen_hold.sh"), "stop-gl"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        animate_until(lambda: proc.poll() is not None)
    finally:
        proc.wait()
    os.execv(sys.executable, [sys.executable, os.path.join(HERE, "ui.py"), "--switch"])


if __name__ == "__main__":
    main()
