#!/usr/bin/env python3
# Renders every page and screen saver to docs/screenshots for the README.
# Needs Pillow for the wallpaper crop and the upscale:
#   python tools/readme_shots.py
#   python tools/readme_shots.py --wallpaper tools/wallpaper.jpg --zoom 3
# Stats, clock, clients, fan and ping are fixed values so reruns match.

import argparse
import os
import random
import shutil
import sys
import tempfile

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import preview  # noqa: E402

ui = preview.ui
W = preview.W
H = preview.H
ROOT = preview.ROOT
OUT = os.path.join(ROOT, "docs", "screenshots")

# Fraction of the source kept on each side, chosen so both suns and the
# rocks stay in the strip. The strip is then fitted to 283x76.
CROP = (0.03, 0.24, 0.97, 0.69)

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview-buttons.conf"), "r") as _handle:
    FAKE_BUTTONS = _handle.read()

MARQUEE = ["aqua:SCROLLING MARQUEE"]

PING = {
    "phase": "done",
    "times": [14.2, 13.6, 15.1, 14.4],
    "sent": 4,
    "last": "SEQ 4  TTL 117  TIME 14.4 MS",
    "error": "",
}

# Frames to run before the capture, so each saver is well under way.
SAVER_FRAMES = {
    "matrix": 160,
    "starfield": 90,
    "plasma": 60,
    "mystify": 200,
    "party": 80,
    "comet": 16,
    "life": 2,
    "fish": 240,
    # Fishing while a ship passes, just before a bite and a catch.
    "castaway": 3440,
}

# GIFs are smaller than the stills so the README stays light.
GIF_ZOOM = 2
GIF_MS = 50
GIF_SECONDS = {
    "life": 6,
    "fish": 6,
    "castaway": 7,
}


def crop_wallpaper(src, dest):
    image = Image.open(src).convert("RGB")
    width, height = image.size
    left, top, right, bottom = CROP
    box = [int(left * width), int(top * height), int(right * width), int(bottom * height)]
    # Trim to the panel's shape so the UI's own fill crop has nothing to cut.
    want = (box[2] - box[0]) * H / float(W)
    middle = (box[1] + box[3]) / 2.0
    box[1] = int(round(middle - want / 2.0))
    box[3] = int(round(middle + want / 2.0))
    image.crop(box).resize((W, H), Image.LANCZOS).save(dest)


def picture(buf, zoom):
    image = Image.frombytes("RGB", (W, H), preview.to_rgb(buf))
    if zoom > 1:
        image = image.resize((W * zoom, H * zoom), Image.NEAREST)
    return image


def save(name, buf, zoom):
    path = os.path.join(OUT, name + ".png")
    picture(buf, zoom).save(path, optimize=True)
    print("wrote " + os.path.relpath(path, ROOT))


def save_gif(name, frames, ms):
    # Per-frame palettes without dithering keep the pixel art flat.
    frames = [frame.quantize(colors=255, dither=Image.Dither.NONE) for frame in frames]
    path = os.path.join(OUT, name + ".gif")
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0, optimize=True)
    print("wrote %s (%d frames, %d KB)" % (os.path.relpath(path, ROOT), len(frames), os.path.getsize(path) // 1024))


def shoot_marquee(lines, zoom, step=4):
    player = preview.MarqueePlayer(lines)
    # The strip scrolls by counting down, so this lands on the first word.
    save("saver-marquee", preview.text_marquee.frame_at(player.on, player.total - 274), zoom)
    # One full loop, moving step columns per frame at the panel's scroll speed.
    frames = [
        picture(preview.text_marquee.frame_at(player.on, offset), GIF_ZOOM)
        for offset in range(player.total, 0, -step)
    ]
    save_gif("saver-marquee", frames, int(round(preview.text_marquee.SPEED_S * 1000 * step / 2.0)))


def record(player, buf, seconds):
    # Plays the saver on a simulated clock, keeping one frame per GIF tick.
    tick = GIF_MS / 1000.0
    rate = player.step if isinstance(player, preview.PlayPlayer) else player.interval
    owed = 0.0
    frames = []
    for _ in range(int(seconds / tick)):
        owed += tick
        while owed >= rate:
            owed -= rate
            if isinstance(player, preview.PlayPlayer):
                player.advance()
            else:
                player.frame(buf)
        if isinstance(player, preview.PlayPlayer):
            player.draw(buf)
        frames.append(picture(buf, GIF_ZOOM))
    return frames


def pin_stats():
    ui.clock_text = lambda: "4:20 PM"
    ui.read_cpu_c = lambda: 51
    ui.read_mem_pct = lambda: 38
    ui.read_cpu_pct = lambda prev: (17, prev)
    ui.read_wan_rates = lambda prev, up, down: ("48K", "1.4M", prev)
    ui.load_clients = lambda: list(preview.FAKE_CLIENTS) + list(preview.TEST_CLIENTS)


def shoot_pages(zoom):
    screen = ui.Screen()
    screen.sample_meters()
    screen.clients = list(preview.FAKE_CLIENTS) + list(preview.TEST_CLIENTS)
    buf = bytearray(preview.fbutil.FB_BYTES)

    def page(name, file_name=None):
        screen.page = name
        screen.pressed = None
        screen.paint(buf)
        save(file_name or name, buf, zoom)

    page("home")
    ui.refresh_fan(screen)
    page("fan")
    ui.open_brightness(screen)
    page("bright", "brightness")
    page("savers")
    page("savers2")
    page("clients")
    screen.ping = dict(PING)
    page("debug")
    ui.act("c0", screen, None, buf, 0, 0, 0, 0)
    page("confirm")


def shoot_savers(zoom):
    shoot_marquee(list(MARQUEE), zoom)

    for name in preview.LAUNCHERS:
        if name == "marquee":
            continue
        random.seed(7)
        player = preview.load_demo(name)
        buf = bytearray(preview.fbutil.FB_BYTES)
        frames = SAVER_FRAMES.get(name, 120)
        if isinstance(player, preview.PlayPlayer):
            # Life holds each fresh board for a second and a half of wall time.
            player.advance.__globals__["PAUSE"] = 0
            for _ in range(frames):
                player.advance()
            player.draw(buf)
        else:
            for _ in range(frames):
                player.frame(buf)
        save("saver-" + name, buf, zoom)
        # The animation carries on from the still.
        save_gif("saver-" + name, record(player, buf, GIF_SECONDS.get(name, 4)), GIF_MS)


def main():
    parser = argparse.ArgumentParser(description="Render README screenshots.")
    parser.add_argument("--wallpaper", default=os.path.join(ROOT, "tools", "wallpaper.jpg"))
    parser.add_argument("--zoom", type=int, default=3, help="pixel zoom for the PNGs (default 3)")
    args = parser.parse_args()

    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    work = tempfile.mkdtemp(prefix="dagganet-shots-")
    try:
        wall = os.path.join(work, "wallpaper.png")
        crop_wallpaper(args.wallpaper, wall)
        ui._wallpaper_candidates = lambda: [wall]

        ui.BUTTONS_CONF = os.path.join(work, "buttons.conf")
        ui.BUTTONS_STATE = os.path.join(work, "button-state")
        with open(ui.BUTTONS_CONF, "w") as handle:
            handle.write(FAKE_BUTTONS)

        preview.install_fakes({"idle": True, "stock": False, "duty": ui.fan_pwm(60), "bright": 7, "minutes": 5}, True)
        pin_stats()
        shoot_pages(args.zoom)
        shoot_savers(args.zoom)
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
