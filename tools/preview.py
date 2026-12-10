#!/usr/bin/env python3
# Desktop preview of lcd/ui.py. Draws the real screens in a window and
# treats mouse clicks as touches. Router-only commands are logged, not run.
#   python tools/preview.py
#   python tools/preview.py --page debug --scale 4
#   python tools/preview.py --wallpaper some.png --buttons my-buttons.conf
#   python tools/preview.py --saver fish
#   python tools/preview.py --saver marquee --marquee my-text.txt
# Screen saver buttons play the demo in the window. Click to stop it.
# Keys: S saves a PNG to tools/screenshots, H goes home, Esc quits.

import argparse
import array
import glob
import math
import os
import runpy
import struct
import subprocess
import sys
import threading
import time
import traceback
import types
import zlib

try:
    import fcntl  # noqa: F401
except ImportError:
    sys.modules["fcntl"] = types.ModuleType("fcntl")

import tkinter as tk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lcd"))
sys.path.insert(0, os.path.join(ROOT, "lcd", "demos"))

import fbutil  # noqa: E402
import text_marquee  # noqa: E402
import ui  # noqa: E402

W = ui.W
H = ui.H
SHOTS = os.path.join(ROOT, "tools", "screenshots")
DEMOS = os.path.join(ROOT, "lcd", "demos")
LAUNCHERS = ("marquee", "matrix", "starfield", "plasma", "mystify", "party", "comet", "life", "fish", "castaway")
SAVERS = ("marquee",) + tuple(sorted(
    os.path.splitext(os.path.basename(path))[0]
    for path in glob.glob(os.path.join(DEMOS, "*.py"))
    if not os.path.basename(path).startswith(("_", "fbutil"))
))
MARQUEE_SAMPLE = [
    "aqua:DAGGANET MARQUEE PREVIEW \u266b",
    "yellow!:BLINKING \u25b2\u25bc",
    "lime:\u263a \u263b \u2666 \u25cf \u2591\u2592\u2593 \u266a",
]
PAGES = ("home", "fan", "bright", "savers", "savers2", "clients", "debug", "confirm")
FAKE_CLIENTS = [
    ("rich-desktop", "192.168.8.101"),
    ("pixel-8", "192.168.8.115"),
    ("living-room-tv", "192.168.8.120"),
    ("", "192.168.8.143"),
    ("raspberrypi", "192.168.8.150"),
    ("work-laptop", "192.168.8.162"),
]
# Extra clients for the preview only, so the client list has pages to flip
# through. The README screenshots stay with FAKE_CLIENTS.
TEST_CLIENTS = [
    ("ipad-pro", "192.168.8.171"),
    ("galaxy-s24", "192.168.8.174"),
    ("echo-dot", "192.168.8.180"),
    ("nintendo-switch", "192.168.8.183"),
    ("macbook-air", "192.168.8.190"),
    ("", "192.168.8.197"),
    ("printer-hp-officejet-pro", "192.168.8.201"),
    ("chromecast", "192.168.8.205"),
    ("steam-deck", "192.168.8.212"),
    ("thermostat", "192.168.8.230"),
    ("guest-phone", "192.168.8.244"),
]

_log_sink = []


def log(message):
    print("[preview] " + message)
    for sink in _log_sink:
        sink(message)


class SubprocessShim(object):
    # Stands in for the subprocess module inside ui.py only.

    def __getattr__(self, name):
        return getattr(subprocess, name)

    def call(self, cmd, *args, **kwargs):
        log("would run: " + " ".join(str(part) for part in cmd))
        return 0

    def Popen(self, cmd, *args, **kwargs):
        if os.name == "nt" and cmd and cmd[0] == "ping":
            cmd = _windows_ping(cmd)
        return subprocess.Popen(cmd, *args, **kwargs)


def _windows_ping(cmd):
    count = "4"
    if "-c" in cmd:
        count = cmd[cmd.index("-c") + 1]
    return ["ping", "-n", count, "-w", "2000", cmd[-1]]


def install_fakes(screen_state, fake_stats):
    ui.subprocess = SubprocessShim()
    ui.idle_running = lambda: screen_state["idle"]

    def toggle_idle(screen):
        screen_state["idle"] = not screen_state["idle"]
        screen.idle_on = screen_state["idle"]
        log("screen saver " + ("on" if screen.idle_on else "off"))

    ui.toggle_idle = toggle_idle

    def write_idle_minutes(minutes):
        screen_state["minutes"] = minutes
        log("screen saver timeout %d min" % minutes)

    screen_state.setdefault("minutes", 5)
    ui.read_idle_minutes = lambda: screen_state["minutes"]
    ui.write_idle_minutes = write_idle_minutes

    ui.read_rpm = lambda: None if screen_state["stock"] else 600 + screen_state["duty"] * 12
    ui.fan_override_on = lambda: not screen_state["stock"]
    ui.read_fan_duty = lambda: screen_state["duty"]

    def set_fan_speed(screen, speed):
        screen_state["stock"] = False
        screen_state["duty"] = speed
        log("fan override pwm %d" % speed)
        ui.refresh_fan(screen)

    def toggle_stock_fan(screen):
        if screen.fan_stock:
            set_fan_speed(screen, screen_state["duty"] or 255)
            return
        screen_state["stock"] = True
        log("fan back to stock")
        ui.refresh_fan(screen)

    ui.set_fan_speed = set_fan_speed
    ui.toggle_stock_fan = toggle_stock_fan

    def save_brightness(level):
        screen_state["bright"] = level
        log("brightness saved as %d" % level)

    ui.read_brightness = lambda: screen_state["bright"]
    ui.apply_brightness = lambda level: None
    ui.save_brightness = save_brightness

    if not fake_stats:
        return
    ui.load_clients = lambda: list(FAKE_CLIENTS) + list(TEST_CLIENTS)
    ui.read_cpu_c = lambda: 48 + int(4 * math.sin(time.time() / 7.0))
    ui.read_mem_pct = lambda: 37 + int(3 * math.sin(time.time() / 11.0))

    def read_cpu_pct(prev):
        return 12 + int(10 * abs(math.sin(time.time() / 3.0))), prev

    def read_wan_rates(prev, up, down):
        t = time.time()
        return (
            ui._rate_text(40000 + 30000 * abs(math.sin(t / 2.0))),
            ui._rate_text(900000 + 700000 * abs(math.sin(t / 3.0))),
            prev,
        )

    ui.read_cpu_pct = read_cpu_pct
    ui.read_wan_rates = read_wan_rates


class _Captured(Exception):
    pass


class PlayPlayer(object):
    # Same timing as fbutil.play: advance() on a fixed step, draw() every frame.

    def __init__(self, draw, advance, step, fps=60):
        self.draw = draw
        self.advance = advance
        self.step = step
        self.interval = 1.0 / fps
        self.next_step = None

    def frame(self, buf):
        now = time.monotonic()
        if self.next_step is None:
            self.advance()
            self.next_step = now + self.step
        elif now >= self.next_step:
            self.advance()
            self.next_step += self.step
            if self.next_step < now:
                self.next_step = now + self.step
        self.draw(buf)


class RunPlayer(object):
    # Same as fbutil.run: draw(buf, tick) at a fixed rate.

    def __init__(self, draw, fps=30):
        self.draw = draw
        self.interval = 1.0 / fps
        self.tick = 0

    def frame(self, buf):
        self.draw(buf, self.tick)
        self.tick += 1
        if len(buf) > fbutil.FB_BYTES:
            del buf[fbutil.FB_BYTES:]
        elif len(buf) < fbutil.FB_BYTES:
            buf.extend(fbutil.BLANK[len(buf):])


class MarqueePlayer(object):
    # Same scroll and blink as text_marquee._play.

    def __init__(self, lines):
        compiled = text_marquee.compile_text(lines)
        if not compiled:
            raise ValueError("nothing to draw in the marquee text")
        self.on, self.off, self.total, self.blink = compiled
        self.show = self.on
        self.offset = self.total
        self.phase = 0
        self.interval = text_marquee.SPEED_S

    def frame(self, buf):
        buf[:] = text_marquee.frame_at(self.show, self.offset)
        self.offset -= 2
        if self.offset <= 0:
            self.offset = self.total
        if self.blink:
            self.phase += 1
            if self.phase >= 12:
                self.phase = 0
                self.show = self.off if self.show is self.on else self.on


def load_demo(name):
    # Run the demo as __main__ and catch its fbutil.play/run call, so each
    # launch starts from fresh module state with the demo's own timing.
    caught = {}

    def fake_play(draw, advance, step, fps=60):
        caught["player"] = PlayPlayer(draw, advance, step, fps)
        raise _Captured()

    def fake_run(draw, fps=30):
        caught["player"] = RunPlayer(draw, fps)
        raise _Captured()

    real = fbutil.play, fbutil.run
    fbutil.play, fbutil.run = fake_play, fake_run
    try:
        runpy.run_path(os.path.join(DEMOS, name + ".py"), run_name="__main__")
    except _Captured:
        pass
    finally:
        fbutil.play, fbutil.run = real
    if "player" not in caught:
        raise RuntimeError(name + " never called fbutil.play or fbutil.run")
    return caught["player"]


def load_marquee_lines(path):
    if path:
        return text_marquee.load_lines(path)
    return list(MARQUEE_SAMPLE)


def _lut():
    table = []
    for value in range(65536):
        table.append(bytes((
            ((value >> 11) & 31) * 255 // 31,
            ((value >> 5) & 63) * 255 // 63,
            (value & 31) * 255 // 31,
        )))
    return table


LUT = _lut()


def to_rgb(buf):
    cols = []
    for x in range(W):
        offset = fbutil.COL_OFF[x]
        col = array.array("H")
        col.frombytes(bytes(buf[offset:offset + H * 2]))
        if sys.byteorder == "big":
            col.byteswap()
        cols.append(col)
    return b"".join(
        b"".join(LUT[cols[x][y]] for x in range(W))
        for y in range(H)
    )


def write_png(path, rgb):
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    stride = W * 3
    raw = b"".join(b"\x00" + rgb[y * stride:(y + 1) * stride] for y in range(H))
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as handle:
        handle.write(png)


class Preview(object):
    def __init__(self, args):
        self.scale = args.scale
        self.screen = ui.Screen()
        self.buf = bytearray(fbutil.FB_BYTES)
        self.rgb = b""
        self.held = None
        self.shown = None
        self.fan_at = 0.0
        self.marquee = args.marquee
        self.saver = None
        self.saver_name = ""
        self.saver_buf = bytearray(fbutil.FB_BYTES)
        self.saver_frames = 0
        self.saver_stamp = 0.0
        self.saver_job = None
        self.swallow = False

        self.root = tk.Tk()
        self.root.title("glinet-lcd preview")
        self.root.configure(bg="#111")
        self.view = tk.Label(self.root, bd=0, bg="#111", cursor="hand2")
        self.view.pack(padx=8, pady=8)
        self.status = tk.Label(
            self.root, anchor="w", bg="#111", fg="#9ab", font=("Consolas", 9),
            text="Click to touch.  S = screenshot   H = home   Esc = quit",
        )
        self.status.pack(fill="x", padx=8, pady=(0, 6))
        _log_sink.append(lambda message: self.root.after(0, self.status.configure, {"text": message}))

        self.view.bind("<ButtonPress-1>", self.on_press)
        self.view.bind("<B1-Motion>", self.on_drag)
        self.view.bind("<ButtonRelease-1>", self.on_release)
        self.root.bind("<KeyPress-s>", self.save_shot)
        self.root.bind("<KeyPress-h>", self.go_home)
        self.root.bind("<Escape>", lambda _event: self.root.destroy())

        self.open_page(args.page)
        self.screen.sample_meters()
        threading.Thread(target=ui._live_loop, args=(self.screen,), daemon=True).start()
        self.redraw()
        self.root.after(100, self.tick)
        if args.saver:
            self.start_saver(args.saver)

    def open_page(self, page):
        if page == "confirm":
            self.screen.confirm_title = "SHUT DOWN?"
            self.screen.confirm_action = ""
        self.screen.page = page
        if page == "debug":
            ui.start_ping(self.screen)
        elif page == "fan":
            ui.refresh_fan(self.screen)
        elif page == "bright":
            ui.open_brightness(self.screen)

    def state_tag(self):
        s = self.screen
        return (
            s.page, s.pressed, s.client_page, s.idle_on, s.idle_minutes, s.fan_stock, s.fan_duty, s.bright, s.rpm, s.cpu_c,
            ui.clock_text(), s.meter_tag(), tuple(s.clients), s.ping_rev,
            tuple(sorted(s.custom_note.items())), s.confirm_title,
        )

    def redraw(self):
        if self.saver is not None:
            return
        self.shown = self.state_tag()
        self.screen.paint(self.buf)
        self.show(self.buf)

    def show(self, buf):
        self.rgb = to_rgb(buf)
        header = ("P6\n%d %d\n255\n" % (W, H)).encode("ascii")
        image = tk.PhotoImage(data=header + self.rgb, format="PPM")
        if self.scale > 1:
            image = image.zoom(self.scale)
        self.view.configure(image=image)
        self.view.image = image

    def tick(self):
        now = time.monotonic()
        if self.screen.page == "fan" and now - self.fan_at >= 1.0:
            self.fan_at = now
            ui.refresh_fan(self.screen)
        ui.save_idle_minutes(self.screen, now)
        if self.state_tag() != self.shown:
            self.redraw()
        self.root.after(100, self.tick)

    def point(self, event):
        x = min(W - 1, max(0, event.x // self.scale))
        y = min(H - 1, max(0, event.y // self.scale))
        return x, y

    def on_press(self, event):
        if self.saver is not None:
            # A touch ends a saver on the panel too. The release that
            # follows must not press whatever is under the pointer.
            self.stop_saver()
            self.swallow = True
            return
        x, y = self.point(event)
        self.held = self.screen.hit(x, y)
        self.screen.pressed = self.held
        if self.held == "bslider":
            ui.slide_brightness(self.screen, x)
        self.redraw()

    def on_drag(self, event):
        if self.swallow:
            return
        if self.held == "bslider":
            if ui.slide_brightness(self.screen, self.point(event)[0]):
                self.redraw()
            return
        name = self.screen.hit(*self.point(event))
        if name != self.held:
            self.held = name
            self.screen.pressed = name
            self.redraw()

    def on_release(self, event):
        if self.swallow:
            self.swallow = False
            return
        x, y = self.point(event)
        chosen = self.held
        self.held = None
        self.screen.pressed = None
        if chosen == "bslider":
            ui.finish_brightness(self.screen)
        elif chosen and chosen == self.screen.hit(x, y):
            self.act(chosen, x, y)
        self.redraw()

    def act(self, name, x, y):
        if name in LAUNCHERS:
            self.start_saver(name)
            return
        ui.act(name, self.screen, None, self.buf, x, y, x, y)

    def start_saver(self, name):
        try:
            if name == "marquee":
                player = MarqueePlayer(load_marquee_lines(self.marquee))
            else:
                player = load_demo(name)
        except Exception as exc:
            traceback.print_exc()
            log("%s failed to start: %s" % (name, exc))
            return
        self.cancel_frame()
        self.saver = player
        self.saver_name = name
        self.saver_buf = bytearray(fbutil.FB_BYTES)
        self.saver_frames = 0
        self.saver_stamp = time.monotonic()
        log("playing %s at %d fps target. Click to stop." % (name, round(1.0 / player.interval)))
        self.saver_frame()

    def cancel_frame(self):
        if self.saver_job is not None:
            self.root.after_cancel(self.saver_job)
            self.saver_job = None

    def stop_saver(self):
        if self.saver is None:
            return
        self.cancel_frame()
        log("stopped " + self.saver_name)
        self.saver = None
        self.saver_name = ""
        self.redraw()

    def saver_frame(self):
        self.saver_job = None
        player = self.saver
        if player is None:
            return
        start = time.monotonic()
        try:
            player.frame(self.saver_buf)
        except Exception as exc:
            traceback.print_exc()
            name = self.saver_name
            self.stop_saver()
            log("%s crashed: %s" % (name, exc))
            return
        self.show(self.saver_buf)
        self.saver_frames += 1
        now = time.monotonic()
        if now - self.saver_stamp >= 2.0:
            rate = self.saver_frames / (now - self.saver_stamp)
            self.status.configure(text="%s  %.1f fps (target %d). Click to stop." % (
                self.saver_name, rate, round(1.0 / player.interval)))
            self.saver_frames = 0
            self.saver_stamp = now
        wait = player.interval - (now - start)
        self.saver_job = self.root.after(max(1, int(wait * 1000)), self.saver_frame)

    def go_home(self, _event=None):
        self.stop_saver()
        self.screen.page = "home"
        self.redraw()

    def save_shot(self, _event=None):
        if not os.path.isdir(SHOTS):
            os.makedirs(SHOTS)
        label = self.saver_name or self.screen.page
        path = os.path.join(SHOTS, "%s-%s.png" % (label, time.strftime("%Y%m%d-%H%M%S")))
        write_png(path, self.rgb)
        log("saved " + os.path.relpath(path, ROOT))


def main():
    parser = argparse.ArgumentParser(description="Preview the LCD UI on a desktop.")
    parser.add_argument("--scale", type=int, default=3, help="window zoom (default 3)")
    parser.add_argument("--page", choices=PAGES, default="home", help="page to open first")
    parser.add_argument("--wallpaper", help="image to use as the backdrop")
    parser.add_argument("--buttons", help="custom buttons conf, same format as /etc/dagganet-buttons.conf")
    parser.add_argument("--real-stats", action="store_true", help="read real stats instead of fake ones")
    parser.add_argument("--saver", choices=SAVERS, help="start straight into a screen saver")
    parser.add_argument("--marquee", help="marquee text file, same format as /etc/dagganet-marquee.txt")
    args = parser.parse_args()

    if args.wallpaper:
        path = os.path.abspath(args.wallpaper)
        ui._wallpaper_candidates = lambda: [path]
    else:
        ui._wallpaper_candidates = lambda: []
    if args.buttons:
        ui.BUTTONS_CONF = os.path.abspath(args.buttons)
    ui.BUTTONS_STATE = os.path.join(ROOT, "tools", ".preview-button-state")

    install_fakes({"idle": False, "stock": True, "duty": 0, "bright": 7}, not args.real_stats)
    Preview(args).root.mainloop()


if __name__ == "__main__":
    main()
