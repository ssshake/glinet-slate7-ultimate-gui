#!/usr/bin/env python3
# A small aquarium. Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/fish.py

import math
import random

import fbutil

W = fbutil.W
H = fbutil.H

# Body, belly, stripe, fin, tail, highlight, eye, pupil.
CLOWN = {
    "o": (255, 122, 28),
    "b": (255, 176, 92),
    "s": (255, 255, 255),
    "f": (240, 78, 18),
    "t": (214, 62, 16),
    "h": (255, 214, 150),
    "e": (248, 250, 252),
    "p": (18, 16, 20),
}
BLUE = {
    "o": (28, 118, 226),
    "b": (92, 186, 246),
    "s": (16, 64, 150),
    "f": (16, 78, 176),
    "t": (255, 214, 48),
    "h": (170, 220, 255),
    "e": (248, 250, 252),
    "p": (18, 16, 20),
}
YELLOW = {
    "o": (255, 206, 36),
    "b": (255, 232, 140),
    "s": (214, 150, 16),
    "f": (232, 150, 18),
    "t": (255, 236, 90),
    "h": (255, 248, 200),
    "e": (248, 250, 252),
    "p": (18, 16, 20),
}
PINK = {
    "o": (255, 86, 146),
    "b": (255, 170, 198),
    "s": (186, 36, 96),
    "f": (214, 48, 110),
    "t": (255, 120, 170),
    "h": (255, 210, 226),
    "e": (248, 250, 252),
    "p": (18, 16, 20),
}
ANGEL = {
    "o": (214, 222, 230),
    "b": (238, 240, 236),
    "s": (34, 34, 42),
    "f": (188, 198, 212),
    "t": (200, 208, 220),
    "h": (255, 255, 255),
    "e": (226, 64, 48),
    "p": (18, 16, 20),
}
MINNOW = {
    "o": (186, 206, 214),
    "b": (220, 230, 234),
    "s": (120, 150, 164),
    "f": (140, 170, 184),
    "t": (150, 176, 188),
    "h": (236, 244, 246),
    "e": (248, 250, 252),
    "p": (18, 16, 20),
}

# Head is on the right. Only the tail columns wag, so keep "t" in the
# left columns: forked tail, then a narrow stalk into the body.
BIG = (
    "...............ff.........",
    "tt...........ffff.........",
    "ttt.........fffff.........",
    "tttt.....ossoooooss.......",
    ".tttt..ooosshhhhhssooo....",
    "..ttttoooossooooosshhoo...",
    "...tttoooossooooossooeeo..",
    "...tttoooossooooossooepoo.",
    "..ttttbbbbssbbbbbssbbbbbbb",
    ".tttt.bbbbssbbffbssbbbbbb.",
    "tttt...bbbssbbbfbssbbbbb..",
    "ttt......bssbbbbbssbb.....",
    "tt.........fff..ff........",
    "..........ff..............",
)
SMALL = (
    "t.......ff......",
    "tt....oooooo....",
    "ttt.oooohhhooo..",
    ".ttoooooooooepo.",
    ".ttbbbbbbbbbbbbo",
    "ttt.bbbbbbbbbb..",
    "tt....bbbbbb....",
    "t........f......",
)
# Tall disc body. The long top and bottom fins sweep back past the tail.
ANGELFISH = (
    "....................",
    ".ff.................",
    "..ff................",
    "..fff...............",
    "...fff..............",
    "...ffff.............",
    "....fffss...........",
    "....fffsso..........",
    ".....fossoo.........",
    "tt....ossoooss......",
    "ttt..oosshhossoo....",
    ".ttt.oossohhssooo...",
    "..tttoossooossoees..",
    "..tttoossooossoepso.",
    "..tttbbssbbbssbbbsbb",
    ".ttt.bbssbbbssbbbsb.",
    "ttt..bbssbbbssbbbs..",
    "tt....bssbbbssbbb...",
    ".....fbssbbbss......",
    "....fffssbbb........",
    "....fffssb..........",
    "...ffff.............",
    "...fff..............",
    "..fff...............",
    "..ff................",
    ".ff.................",
    "....................",
)


def _tail_columns(rows):
    found = set()
    for row in rows:
        for x, ch in enumerate(row):
            if ch == "t":
                found.add(x)
    return found


def _bitmap(rows, colors, wag, flip):
    height = len(rows)
    width = len(rows[0])
    tails = _tail_columns(rows)
    if flip:
        rows = tuple(row[::-1] for row in rows)
        tails = set(width - 1 - x for x in tails)
    grid = [[None] * height for _ in range(width)]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            sy = y + wag if wag and x in tails else y
            if sy < 0 or sy >= height:
                continue
            grid[x][sy] = colors.get(ch, colors["o"])
    eye = (colors["e"], colors["p"])
    out = [col[:] for col in grid]
    for x in range(width):
        for y in range(height):
            color = grid[x][y]
            if color is None or color in eye:
                continue
            edge = (
                x == 0 or y == 0 or x == width - 1 or y == height - 1
                or grid[x - 1][y] is None or grid[x + 1][y] is None
                or grid[x][y - 1] is None or grid[x][y + 1] is None
            )
            if edge:
                red, green, blue = color
                out[x][y] = (red // 5, green // 5, blue // 5)
    return out


def _runs(grid):
    height = len(grid[0])
    cols = []
    for col in grid:
        runs = []
        y = 0
        while y < height:
            if col[y] is None:
                y += 1
                continue
            y0 = y
            blob = bytearray()
            while y < height and col[y] is not None:
                lo, hi = fbutil.pack(*col[y])
                blob.append(lo)
                blob.append(hi)
                y += 1
            runs.append((y0, bytes(blob)))
        cols.append(runs)
    return cols


def _faces(rows, colors):
    right = []
    left = []
    for wag in (-1, 1):
        right.append(_runs(_bitmap(rows, colors, wag, False)))
        left.append(_runs(_bitmap(rows, colors, wag, True)))
    return tuple(right), tuple(left)


CLOWNS = _faces(BIG, CLOWN)
BLUES = _faces(BIG, BLUE)
YELLOWS = _faces(BIG, YELLOW)
PINKS = _faces(BIG, PINK)
ANGELS = _faces(ANGELFISH, ANGEL)
MINNOWS = _faces(SMALL, MINNOW)


def _water():
    buf = bytearray(fbutil.FB_BYTES)
    offs = fbutil.COL_OFF
    for x in range(W):
        start = offs[x]
        for y in range(H):
            if y >= H - 7:
                grain = (x * 19 + y * 7) % 17
                if grain < 2:
                    color = (150, 124, 70)
                elif grain > 14:
                    color = (214, 190, 120)
                else:
                    color = (186, 162, 92)
            else:
                t = y / float(H - 8)
                color = (
                    int(10 + (1.0 - t) * 16),
                    int(48 + (1.0 - t) * 78),
                    int(86 + (1.0 - t) * 96),
                )
            lo, hi = fbutil.pack(*color)
            buf[start + (y << 1)] = lo
            buf[start + (y << 1) + 1] = hi
    _oyster(buf, 58, H - 12)
    _rock(buf, 168, H - 8, 22, 6, (78, 84, 90), (120, 128, 134))
    _rock(buf, 236, H - 10, 12, 5, (96, 78, 64), (146, 118, 96))
    return buf


def _rock(buf, cx, cy, rx, ry, shade, light):
    offs = fbutil.COL_OFF
    for y in range(cy - ry, cy + ry + 1):
        if y < 0 or y >= H:
            continue
        dy = (y - cy) / float(ry)
        span = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
        for x in range(cx - span, cx + span + 1):
            if x < 0 or x >= W:
                continue
            color = light if y < cy else shade
            lo, hi = fbutil.pack(*color)
            start = offs[x] + (y << 1)
            buf[start] = lo
            buf[start + 1] = hi


OYSTER_SHELL = ((112, 102, 92), (134, 122, 108), (156, 144, 126))
OYSTER_RIDGE = (92, 84, 76)
OYSTER_EDGE = (50, 44, 40)
NACRE_MID = (238, 230, 240)
NACRE_RIM = (190, 178, 204)
PEARL = (250, 250, 246)
PEARL_SHADE = (198, 200, 214)
PEARL_SHINE = (255, 255, 255)


def _shell(fx, fy, x, y):
    # Rough outer shell: three noisy tones with growth ridges every few pixels.
    r = math.sqrt(fx * fx + fy * fy)
    if int(r * 4.0) != int((r - 0.1) * 4.0):
        return OYSTER_RIDGE
    return OYSTER_SHELL[(x * 7 + y * 13 + (x * y) % 5) % 3]


def _nacre(r):
    t = min(1.0, r)
    return tuple(int(NACRE_MID[i] + (NACRE_RIM[i] - NACRE_MID[i]) * t) for i in range(3))


def _ruffle(fx, fy):
    # Oyster edges are wavy, not a clean ellipse.
    angle = math.atan2(fy, fx)
    return 1.0 + 0.09 * math.sin(angle * 9.0) + 0.05 * math.sin(angle * 4.0 + 1.3)


def _oyster(buf, cx, cy):
    # Side view, hinge on the left. The bottom shell is a bowl whose pearly
    # inside shows; the lid is tipped up around the hinge.
    rx, ry = 15.0, 7.0
    lid_ry = 7.5
    hx, hy = cx - rx + 1.5, float(cy)
    ca = math.cos(math.radians(40))
    sa = math.sin(math.radians(40))
    grid = {}
    for y in range(cy - 28, cy + 9):
        for x in range(cx - 19, cx + 20):
            px = x + 0.5
            py = y + 0.5
            fx = (px - cx) / rx
            fy = (py - cy) / ry
            r = fx * fx + fy * fy
            if py >= cy and r <= _ruffle(fx, fy):
                if r < 0.45 and fy < 0.55:
                    grid[(x, y)] = _nacre(r / 0.45)
                else:
                    grid[(x, y)] = _shell(fx, fy, x, y)
            lx = px - hx
            ly = py - hy
            qx = lx * ca - ly * sa
            qy = lx * sa + ly * ca
            gx = (qx - rx) / rx
            gy = qy / lid_ry
            if qy <= 0 and gx * gx + gy * gy <= _ruffle(gx, gy):
                if qy > -2.2:
                    grid[(x, y)] = _nacre(0.5 + 0.5 * abs(gx))
                else:
                    grid[(x, y)] = _shell(gx, gy, x, y)
    pearl_x, pearl_y, pearl_r = cx + 2.0, cy - 1.0, 2.9
    for y in range(int(pearl_y - 4), int(pearl_y + 5)):
        for x in range(int(pearl_x - 4), int(pearl_x + 5)):
            dx = x + 0.5 - pearl_x
            dy = y + 0.5 - pearl_y
            if dx * dx + dy * dy <= pearl_r * pearl_r:
                grid[(x, y)] = PEARL_SHADE if dx + dy > 1.2 else PEARL
    shine_x, shine_y = int(pearl_x - 1.2), int(pearl_y - 1.2)
    grid[(shine_x, shine_y)] = PEARL_SHINE
    pearl = (PEARL, PEARL_SHADE, PEARL_SHINE)
    offs = fbutil.COL_OFF
    for (x, y), color in grid.items():
        if not (0 <= x < W and 0 <= y < H):
            continue
        if color not in pearl and any(
            (x + ox, y + oy) not in grid for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
        ):
            color = OYSTER_EDGE
        lo, hi = fbutil.pack(*color)
        start = offs[x] + (y << 1)
        buf[start] = lo
        buf[start + 1] = hi


BASE = _water()

def _weed_ink(color):
    lo, hi = fbutil.pack(*color)
    tip = (
        min(255, color[0] + 40),
        min(255, color[1] + 50),
        min(255, color[2] + 20),
    )
    tip_lo, tip_hi = fbutil.pack(*tip)
    return (lo, hi, tip_lo, tip_hi)


WEED = tuple(
    (x0, height, phase, color) + _weed_ink(color)
    for x0, height, phase, color in (
        (24, 34, 0.4, (18, 130, 52)),
        (92, 26, 1.7, (28, 150, 64)),
        (118, 30, 2.4, (16, 118, 58)),
        (206, 36, 0.8, (22, 142, 48)),
        (252, 24, 2.0, (30, 160, 70)),
    )
)


TOP = 1.0

def _swimmer(sprites, speed, bob):
    fish = {
        "right": sprites[0],
        "left": sprites[1],
        "x": 0.0,
        "y": 0.0,
        "depth": 0.0,
        "target": 0.0,
        "climb": 0.0,
        "rest": 0,
        "speed": speed * random.choice((-1, 1)),
        "bob": bob,
        "phase": random.random() * 6.28,
        "width": len(sprites[0][0]),
    }
    bottom = 1
    for col in sprites[0][0]:
        for y0, blob in col:
            bottom = max(bottom, y0 + (len(blob) >> 1))
    fish["height"] = bottom
    return fish


def _floor(fish):
    return float(H - 8 - fish["height"])


def _crowded(a, ax, ay, b, bx, by, pad_x, pad_y):
    return (
        ax < bx + b["width"] + pad_x and bx < ax + a["width"] + pad_x
        and ay < by + b["height"] + pad_y and by < ay + a["height"] + pad_y
    )


def _pick_depth(fish):
    # A slow climb or dive to somewhere new, then a pause before the next.
    fish["target"] = random.uniform(TOP, _floor(fish))
    fish["climb"] = random.uniform(0.04, 0.1)
    fish["rest"] = random.randint(24, 120)


def _scatter(fishes):
    # Biggest first while there is still room. Spacing relaxes if the tank is tight.
    placed = []
    for fish in sorted(fishes, key=lambda f: -f["width"] * f["height"]):
        spot = None
        for pad in (6, 3, 0):
            for _ in range(300):
                x = random.uniform(2.0, W - fish["width"] - 2.0)
                y = random.uniform(TOP, _floor(fish))
                pad_y = pad + fish["bob"]
                if not any(_crowded(fish, x, y, o, o["x"], o["depth"], pad, pad_y + o["bob"]) for o in placed):
                    spot = (x, y)
                    break
            if spot:
                break
        if spot is None:
            spot = (random.uniform(2.0, W - fish["width"] - 2.0), random.uniform(TOP, _floor(fish)))
        fish["x"], fish["depth"] = spot
        fish["y"] = fish["depth"]
        _pick_depth(fish)
        placed.append(fish)


SWIMMERS = (
    _swimmer(MINNOWS, 1.4, 2.0),
    _swimmer(MINNOWS, 1.15, 1.8),
    _swimmer(MINNOWS, 1.2, 1.6),
    _swimmer(ANGELS, 0.55, 1.6),
    _swimmer(PINKS, 0.95, 2.4),
    _swimmer(CLOWNS, 0.8, 2.6),
    _swimmer(BLUES, 0.65, 2.2),
    _swimmer(YELLOWS, 0.5, 2.0),
)
_scatter(SWIMMERS)

BUBBLES = [
    {"x": random.randrange(8, W - 8), "y": random.randrange(0, H), "r": 1 + (i % 3), "v": 0.35 + (i % 4) * 0.12}
    for i in range(14)
]


def _stamp(buf, sprite, ox, oy):
    # One slice copy per solid run, same idea as the comet lamps.
    offs = fbutil.COL_OFF
    limit = H
    for dx, runs in enumerate(sprite):
        x = ox + dx
        if x < 0 or x >= W:
            continue
        base = offs[x]
        for y0, blob in runs:
            y = oy + y0
            data = blob
            if y < 0:
                skip = -y
                if skip >= (len(data) >> 1):
                    continue
                data = data[skip << 1:]
                y = 0
            room = limit - y
            if room <= 0:
                continue
            nbytes = room << 1
            if len(data) > nbytes:
                data = data[:nbytes]
            start = base + (y << 1)
            buf[start:start + len(data)] = data


def _weed(buf, tick):
    offs = fbutil.COL_OFF
    for x0, height, phase, color, lo, hi, tip_lo, tip_hi in WEED:
        for i in range(height):
            y = H - 8 - i
            if y < 0:
                break
            sway = int(math.sin(tick * 0.07 + phase + i * 0.22) * (1.2 + i * 0.06))
            x = x0 + sway
            if x < 0 or x >= W:
                continue
            start = offs[x] + (y << 1)
            if i > height - 5:
                buf[start] = tip_lo
                buf[start + 1] = tip_hi
            else:
                buf[start] = lo
                buf[start + 1] = hi
            if i < height // 2 and 0 <= x + 1 < W:
                nxt = offs[x + 1] + (y << 1)
                buf[nxt] = lo
                buf[nxt + 1] = hi


BUBBLE = fbutil.pack(210, 236, 246)
BUBBLE_RINGS = {}
for _radius in (2, 3):
    _pts = []
    for _deg in range(0, 360, 28):
        _rad = _deg * 0.0174533
        _pts.append((int(round(math.cos(_rad) * _radius)), int(round(math.sin(_rad) * _radius))))
    BUBBLE_RINGS[_radius] = tuple(_pts)


def _bubble(buf, x, y, radius):
    lo, hi = BUBBLE
    plot = fbutil.plot
    if radius <= 1:
        plot(buf, x, y, lo, hi)
        plot(buf, x - 1, y, lo, hi)
        plot(buf, x + 1, y, lo, hi)
        plot(buf, x, y - 1, lo, hi)
        plot(buf, x, y + 1, lo, hi)
        return
    for dx, dy in BUBBLE_RINGS[radius]:
        plot(buf, x + dx, y + dy, lo, hi)
    plot(buf, x - radius + 1, y - radius + 1, lo, hi)


def _pick_goal(fish):
    # Turn somewhere along the way, not only at the bezel.
    lo = 4.0
    hi = float(W - fish["width"] - 4)
    reach = random.uniform(55, 150)
    if fish["speed"] > 0:
        goal = min(hi, fish["x"] + reach)
        if goal - fish["x"] < 28:
            fish["speed"] = -abs(fish["speed"])
            goal = max(lo, fish["x"] - reach)
    else:
        goal = max(lo, fish["x"] - reach)
        if fish["x"] - goal < 28:
            fish["speed"] = abs(fish["speed"])
            goal = min(hi, fish["x"] + reach)
    fish["goal"] = goal


for _fish in SWIMMERS:
    _pick_goal(_fish)


def advance():
    for fish in SWIMMERS:
        fish["x"] += fish["speed"]
        fish["phase"] += 0.18
        width = fish["width"]
        lo = 2.0
        hi = float(W - width - 2)
        turn = False
        if fish["speed"] > 0 and fish["x"] >= fish["goal"]:
            turn = True
        elif fish["speed"] < 0 and fish["x"] <= fish["goal"]:
            turn = True
        if fish["x"] < lo:
            fish["x"] = lo
            turn = True
        elif fish["x"] > hi:
            fish["x"] = hi
            turn = True
        if turn:
            fish["speed"] = -fish["speed"]
            _pick_goal(fish)
        gap = fish["target"] - fish["depth"]
        if abs(gap) < 0.5:
            if fish["rest"] > 0:
                fish["rest"] -= 1
            else:
                _pick_depth(fish)
        else:
            # Ease into the new depth instead of stopping dead.
            move = gap * 0.04
            limit = fish["climb"]
            fish["depth"] += limit if move > limit else -limit if move < -limit else move
        bottom = _floor(fish)
        fish["y"] = fish["depth"] + math.sin(fish["phase"]) * fish["bob"]
        if fish["y"] < TOP:
            fish["y"] = TOP
        elif fish["y"] > bottom:
            fish["y"] = bottom
    for bubble in BUBBLES:
        bubble["y"] -= bubble["v"]
        bubble["x"] += math.sin(bubble["y"] * 0.15) * 0.15
        if bubble["y"] < -4:
            bubble["y"] = H - 8
            bubble["x"] = random.uniform(6, W - 6)


def draw(buf):
    tick = draw.tick
    draw.tick += 1
    buf[:] = BASE
    _weed(buf, tick)
    frame = (tick // 8) & 1
    for fish in SWIMMERS:
        sprites = fish["right"] if fish["speed"] > 0 else fish["left"]
        _stamp(buf, sprites[frame], int(fish["x"]), int(fish["y"]))
    for bubble in BUBBLES:
        _bubble(buf, int(bubble["x"]), int(bubble["y"]), bubble["r"])


draw.tick = 0

if __name__ == "__main__":
    # Same path as starfield and comet: one full-buffer write, no mmap.
    fbutil.play(draw, advance, step=1.0 / 24.0, fps=24)
