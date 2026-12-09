# Framebuffer helpers for the Slate 7 bar.
# Memory row 0 is the visual right edge. Row 282 is the visual left edge.
# Row 283 is unused. Pixel 0 inside a row is the top. mmap flush is what
# actually updates the left column.

import mmap
import os
import queue
import signal
import subprocess
import sys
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


# Chunky 8x8 cells. Plasma, tunnel, and fire draw this grid, then one
# column copy per cell instead of one Python write per pixel.
BLOCK = 8
BW = W // BLOCK
BH = H // BLOCK


def block_runs(colors, block=BLOCK):
    return [bytes((lo, hi)) * block for lo, hi in colors]


_GRIDS = {}


def _grid(block):
    grid = _GRIDS.get(block)
    if grid is not None:
        return grid
    bw = W // block
    bh = H // block
    step = block * 2
    span = bh * step
    bias = ((H - bh * block) // 2) << 1
    grid = (bw, bh, span, step, bias, [bytearray(span) for _ in range(bw)])
    _GRIDS[block] = grid
    return grid


def paint_blocks(buf, cells, runs, block=BLOCK):
    bw, bh, span, step, bias, strips = _grid(block)
    offs = COL_OFF
    for lx in range(bw):
        strip = strips[lx]
        pos = 0
        for ly in range(bh):
            strip[pos:pos + step] = runs[cells[ly * bw + lx]]
            pos += step
        x0 = lx * block
        for dx in range(block):
            offset = offs[x0 + dx] + bias
            buf[offset:offset + span] = strip


def gl_screen(action):
    subprocess.call(
        ["/etc/init.d/gl_screen", action],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def idle_mode():
    return "--idle" in sys.argv


def _hold_script():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(os.path.join(here, "..", "screen_hold.sh"))


def screen_acquire():
    # Blocks until gl_screen and the event screen are gone, then returns a
    # token. Touch must be opened only after this returns.
    try:
        out = subprocess.check_output(
            ["/bin/sh", _hold_script(), "acquire"],
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return ""
    return out.decode().strip()


def screen_release(token):
    if not token:
        return
    subprocess.call(
        ["/bin/sh", _hold_script(), "release", token],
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
    token = screen_acquire()
    if not token:
        return
    try:
        threading.Thread(target=watch_touch, args=(stop,), daemon=True).start()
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
                    if len(buf) != FB_BYTES:
                        if len(buf) > FB_BYTES:
                            del buf[FB_BYTES:]
                        else:
                            buf.extend(BLANK[len(buf):])
                    mm[:] = buf
                    mm.flush()
                    stop.wait(delay)
            finally:
                mm.close()
    finally:
        screen_release(token)


def prime_left_column():
    # The marquee runs this once before any full-frame write. Without the
    # flush, later writes leave the left column on the previous image.
    with open(FB_DEV, "r+b") as fb:
        mm = mmap.mmap(fb.fileno(), FB_BYTES)
        mm[:] = BLANK
        mm.flush()
        mm.close()


def flash(buf):
    # One flush of a finished frame. Used so a transition can show that
    # picture immediately instead of clearing the panel to black first.
    with open(FB_DEV, "r+b") as fb:
        mm = mmap.mmap(fb.fileno(), FB_BYTES)
        mm[:] = buf
        mm.flush()
        mm.close()


def _present(fd, buf):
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


def play(draw, advance, step, fps=60):
    # advance() moves the scene. draw(buf) only paints. Frames are written
    # with a single full-buffer write while the next frame is drawn into the
    # other buffer. A slow frame is not padded. An early frame waits out the
    # rest of 1/fps.
    interval = 1.0 / fps
    stop = threading.Event()

    def handle(signum, frame):
        stop.set()

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)
    token = screen_acquire()
    if not token:
        return
    try:
        threading.Thread(target=watch_touch, args=(stop,), daemon=True).start()
        if stop.is_set():
            return
        advance()
        buffers = (bytearray(FB_BYTES), bytearray(FB_BYTES))
        jobs = queue.Queue(maxsize=1)
        fd = os.open(FB_DEV, os.O_RDWR)

        def writer():
            while True:
                item = jobs.get()
                try:
                    if item is None:
                        return
                    _present(fd, item)
                except OSError as exc:
                    sys.stderr.write("demo write failed: %s\n" % exc)
                    stop.set()
                finally:
                    jobs.task_done()

        threading.Thread(target=writer, daemon=True).start()
        draw_i = 0
        frames = 0
        stamp = time.monotonic()
        next_step = stamp + step
        debug = "--debug" in sys.argv
        name = os.path.splitext(os.path.basename(sys.argv[0]))[0] or "demo"
        rate_path = "/tmp/%s.fps" % name
        try:
            while not stop.is_set():
                start = time.monotonic()
                if start >= next_step:
                    advance()
                    next_step += step
                    if next_step < start:
                        next_step = start + step
                buf = buffers[draw_i]
                draw(buf)
                jobs.join()
                if stop.is_set():
                    break
                jobs.put(buf)
                draw_i ^= 1
                frames += 1
                now = time.monotonic()
                if debug and now - stamp >= 2.0:
                    rate = "%.1f\n" % (frames / (now - stamp))
                    sys.stderr.write("%s %s fps\n" % (name, rate.strip()))
                    sys.stderr.flush()
                    try:
                        with open(rate_path, "w") as handle:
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
        screen_release(token)
