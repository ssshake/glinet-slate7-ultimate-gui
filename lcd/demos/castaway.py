#!/usr/bin/env python3
# A castaway on a tiny island, after the classic Johnny Castaway saver.
# He wanders, fishes, naps under the palm, waves at ships and sleeps at night.
# Touch the screen or Ctrl+C to stop.
#   python3 /root/dagganet/lcd/demos/castaway.py

import math
import random

import fbutil

W = fbutil.W
H = fbutil.H
HZ = 15
HORIZON = 24

ISLAND_X = 150
ISLAND_Y = 64
ISLAND_RX = 46
ISLAND_RY = 7
# Bottom row of Johnny's feet, and where he can stand.
FEET = 62
WALK_LO = 108
WALK_HI = 180
FISH_X = 107
SIT_X = 160
# Facing away from the palm with his back against the trunk.
SLEEP_X = 166
TREE_BASE = (178, 63)
TREE_BEND = (186, 38)
CROWN = (166, 19)

# One day is about four minutes. Starts mid-morning.
CYCLE = HZ * 240
LEVELS = 120
DAY = {
    "top": (24, 150, 228), "low": (140, 226, 255),
    "sea": ((150, 214, 252), (72, 140, 238), (46, 84, 222), (42, 50, 196), (34, 24, 150)),
    "tint": (1.0, 1.0, 1.0),
}
DUSK = {
    "top": (64, 44, 132), "low": (255, 146, 78),
    "sea": ((255, 168, 118), (156, 92, 178), (86, 60, 170), (54, 40, 140), (30, 20, 100)),
    "tint": (1.0, 0.74, 0.64),
}
NIGHT = {
    "top": (4, 6, 26), "low": (22, 32, 74),
    "sea": ((42, 62, 112), (22, 36, 82), (14, 24, 64), (10, 16, 48), (6, 10, 34)),
    "tint": (0.34, 0.38, 0.58),
}
DAWN = {
    "top": (84, 104, 186), "low": (255, 188, 168),
    "sea": ((246, 190, 186), (124, 120, 200), (66, 76, 190), (46, 46, 160), (30, 24, 120)),
    "tint": (0.96, 0.82, 0.82),
}
KEYS = ((0.0, DAY), (0.48, DAY), (0.56, DUSK), (0.64, NIGHT), (0.88, NIGHT), (0.95, DAWN), (1.0, DAY))
DARK = ((0.0, 0.0), (0.54, 0.0), (0.64, 1.0), (0.88, 1.0), (0.95, 0.0), (1.0, 0.0))
# Rows below the horizon where each sea band starts.
BANDS = (0, 2, 8, 18, 32)
OUTLINE = (30, 22, 26)


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def _along(keys, p):
    for i in range(len(keys) - 1):
        p0, a = keys[i]
        p1, b = keys[i + 1]
        if p0 <= p <= p1:
            return a, b, 0.0 if p1 == p0 else (p - p0) / (p1 - p0)
    return keys[-1][1], keys[-1][1], 0.0


def _palette(level):
    p = level / float(LEVELS)
    a, b, t = _along(KEYS, p)
    lo, hi, u = _along(DARK, p)
    return {
        "top": _mix(a["top"], b["top"], t),
        "low": _mix(a["low"], b["low"], t),
        "sea": tuple(_mix(a["sea"][i], b["sea"][i], t) for i in range(5)),
        "tint": tuple(a["tint"][i] + (b["tint"][i] - a["tint"][i]) * t for i in range(3)),
        "dark": lo + (hi - lo) * u,
    }


PALETTES = [_palette(level) for level in range(LEVELS)]


def _tint(color, tint):
    return tuple(min(255, int(color[i] * tint[i])) for i in range(3))


def _put(buf, x, y, pair):
    if 0 <= x < W and 0 <= y < H:
        start = fbutil.COL_OFF[x] + (y << 1)
        buf[start] = pair[0]
        buf[start + 1] = pair[1]


# Sprites are text grids. Each letter is a color. A dark outline is added
# around the outside so the small figures read against sand and sky.
JOHNNY_INK = {
    "w": (250, 250, 250),
    "v": (196, 206, 222),
    "s": (238, 170, 118),
    "d": (196, 120, 80),
    "b": (120, 66, 34),
    "e": (24, 18, 18),
    "k": (250, 250, 250),
    "g": (190, 198, 212),
}
HEAD = (
    "...www....",
    "..wwwww...",
    ".vwwwwwv..",
    "..sssss...",
    "..sssse...",
    "..bsssss..",
    "..bbbbb...",
    "...bbb....",
)
ARMS = (
    ".sssssss..",
    ".s.sss.s..",
    ".s.sss.s..",
    ".d.sss.d..",
)
ARMS_UP = (
    ".sssssss..",
    ".s.sss....",
    ".s.sss....",
    ".d.sss....",
)
ARMS_ROD = (
    ".sssssss..",
    ".s.sssssd.",
    ".s.sss....",
    ".d.sss....",
)
STAND = (
    "..kkkkk...",
    "..kk.kk...",
    "...s.s....",
    "...ss.ss..",
)
STRIDE = (
    "..kkkkk...",
    "..kk.kk...",
    "..s...s...",
    ".ss...ss..",
)
PASS = (
    "..kkkkk...",
    "...kkk....",
    "....s.....",
    "....ss....",
)
SEATED = (
    "..kkkksss.",
    "..kkk...ss",
)


def _rows(*parts):
    rows = []
    for part in parts:
        rows.extend(part)
    return rows


def _with(rows, extra):
    width = max(len(row) for row in rows) + 2
    rows = [list(row.ljust(width, ".")) for row in rows]
    for x, y, ch in extra:
        rows[y][x] = ch
    return ["".join(row) for row in rows]


SLEEPY = _with(HEAD, ((6, 4, "d"),))
JOHNNY = {
    "stand": _rows(HEAD, ARMS, STAND),
    "walk1": _rows(HEAD, ARMS, STRIDE),
    "walk2": _rows(HEAD, ARMS, PASS),
    "wave1": _with(_rows(HEAD, ARMS_UP, STAND), ((8, 7, "s"), (8, 6, "s"), (9, 5, "s"), (9, 4, "s"), (9, 3, "s"), (9, 2, "d"))),
    "wave2": _with(_rows(HEAD, ARMS_UP, STAND), ((8, 7, "s"), (9, 6, "s"), (10, 5, "s"), (11, 4, "s"), (11, 3, "d"))),
    "rod": _rows(HEAD, ARMS_ROD, STAND),
    "sit": _rows(HEAD, ARMS, SEATED),
    "sleep": _rows(SLEEPY, ARMS, SEATED),
}
SHIP = (
    ".....m.....",
    "....wm.....",
    "...wwmw....",
    "..wwwmww...",
    ".wwwwmwww..",
    "wwwwwmwwww.",
    ".....m.....",
    "rhhhhhhhhhr",
    ".hhhhhhhhh.",
)
SHIP_INK = {"w": (244, 244, 240), "m": (96, 64, 40), "h": (150, 74, 44), "r": (200, 44, 40)}
GULL = (("g...g", ".g.g.", "..g.."), ("..g..", "gg.gg", "....."))
GULL_INK = {"g": (64, 64, 76)}
CATCH = (".oo.", "oooo", "eoo.", ".oo.", "..o.")
CATCH_INK = {"o": (255, 140, 40), "e": (20, 20, 20)}


def _grid(rows, ink, outline):
    width = max(len(row) for row in rows)
    rows = [row.ljust(width, ".") for row in rows]
    pad = 1 if outline else 0
    gw = width + pad * 2
    gh = len(rows) + pad * 2
    grid = [[None] * gh for _ in range(gw)]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                grid[x + pad][y + pad] = ink[ch]
    if outline:
        edge = []
        for x in range(gw):
            for y in range(gh):
                if grid[x][y] is not None:
                    continue
                for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + ox, y + oy
                    if 0 <= nx < gw and 0 <= ny < gh and grid[nx][ny] is not None:
                        edge.append((x, y))
                        break
        for x, y in edge:
            grid[x][y] = OUTLINE
    return grid


def _shape(pixels):
    # (x, y) -> color into a grid, plus where its top-left corner sits.
    xs = [x for x, _y in pixels]
    ys = [y for _x, y in pixels]
    ox, oy = min(xs), min(ys)
    grid = [[None] * (max(ys) - oy + 1) for _ in range(max(xs) - ox + 1)]
    for (x, y), color in pixels.items():
        grid[x - ox][y - oy] = color
    return ox, oy, grid


def _runs(grid, tint, flip):
    cols = []
    width = len(grid)
    for i in range(width):
        col = grid[width - 1 - i] if flip else grid[i]
        runs = []
        y = 0
        height = len(col)
        while y < height:
            if col[y] is None:
                y += 1
                continue
            y0 = y
            blob = bytearray()
            while y < height and col[y] is not None:
                lo, hi = fbutil.pack(*_tint(col[y], tint))
                blob.append(lo)
                blob.append(hi)
                y += 1
            runs.append((y0, bytes(blob)))
        cols.append(runs)
    return cols


def _stamp(buf, sprite, ox, oy, top=0, bottom=H):
    offs = fbutil.COL_OFF
    for dx, runs in enumerate(sprite):
        x = ox + dx
        if x < 0 or x >= W:
            continue
        base = offs[x]
        for y0, blob in runs:
            y = oy + y0
            data = blob
            if y < top:
                skip = top - y
                if skip >= (len(data) >> 1):
                    continue
                data = data[skip << 1:]
                y = top
            room = bottom - y
            if room <= 0:
                continue
            if len(data) > room << 1:
                data = data[:room << 1]
            start = base + (y << 1)
            buf[start:start + len(data)] = data


_CACHE = {}


def _cached(key, build):
    item = _CACHE.get(key)
    if item is None:
        item = build()
        _CACHE[key] = item
    return item


GRIDS = {name: _grid(rows, JOHNNY_INK, True) for name, rows in JOHNNY.items()}
GRIDS["ship"] = _grid(SHIP, SHIP_INK, False)
GRIDS["gull1"] = _grid(GULL[0], GULL_INK, False)
GRIDS["gull2"] = _grid(GULL[1], GULL_INK, False)
GRIDS["catch"] = _grid(CATCH, CATCH_INK, True)
JOHNNY_W = len(GRIDS["stand"])


def sprite(name, level, flip=False):
    return _cached((name, level, flip), lambda: _runs(GRIDS[name], PALETTES[level]["tint"], flip))


def _island():
    pixels = {}
    cx, cy, rx, ry = ISLAND_X, ISLAND_Y, ISLAND_RX, ISLAND_RY
    for y in range(cy - ry, cy + ry + 1):
        dy = (y - cy) / float(ry)
        span = int(rx * math.sqrt(max(0.0, 1.0 - dy * dy)))
        for x in range(cx - span, cx + span + 1):
            if dy < -0.45:
                color = (252, 234, 164)
            elif dy < 0.35:
                color = (240, 212, 130)
            else:
                color = (206, 172, 100)
            if (x * 7 + y * 13 + (x * y) % 5) % 11 == 0:
                color = (218, 186, 108)
            pixels[(x, y)] = color
    # The palm's shadow falls to the right of the trunk.
    for x in range(TREE_BASE[0] + 2, TREE_BASE[0] + 16):
        for y in range(cy - 2, cy + 2):
            if (x, y) in pixels and abs((x - TREE_BASE[0] - 9) / 8.0) + abs((y - cy) / 2.5) < 1.0:
                pixels[(x, y)] = _mix(pixels[(x, y)], (150, 120, 70), 0.45)
    return _shape(pixels)


def _trunk():
    pixels = {}
    (x0, y0), (x1, y1), (x2, y2) = TREE_BASE, TREE_BEND, CROWN
    length = 0.0
    last = None
    steps = 160
    for i in range(steps + 1):
        t = i / float(steps)
        u = 1.0 - t
        px = u * u * x0 + 2 * u * t * x1 + t * t * x2
        py = u * u * y0 + 2 * u * t * y1 + t * t * y2
        if last:
            length += math.hypot(px - last[0], py - last[1])
        last = (px, py)
        ring = int(length / 3.0) % 2
        width = 4 if t < 0.35 else 3 if t < 0.75 else 2
        x = int(round(px)) - width // 2
        y = int(round(py))
        for dx in range(width):
            if dx == 0:
                color = (92, 38, 30)
            elif dx == width - 1:
                color = (214, 118, 80)
            else:
                color = (186, 88, 60) if ring else (138, 58, 42)
            pixels[(x + dx, y)] = color
    return _shape(pixels)


# Direction, length and droop of each frond, left to right.
FRONDS = (
    (-2.75, 22, 0.55), (-2.35, 18, 0.45), (-1.85, 13, 0.3),
    (-1.15, 13, 0.3), (-0.6, 18, 0.45), (-0.15, 22, 0.55), (0.45, 15, 0.5),
)


def _fronds(sway):
    pixels = {}
    cx, cy = CROWN
    for angle, length, droop in FRONDS:
        angle += sway * (0.6 if abs(angle) > 1.0 else 1.0)
        dx, dy = math.cos(angle), math.sin(angle)
        for i in range(length * 2 + 1):
            t = i / float(length * 2)
            px = cx + dx * length * t
            py = cy + dy * length * t + droop * length * t * t
            x, y = int(round(px)), int(round(py))
            pixels[(x, y)] = (46, 128, 44)
            # Leaflets hang off the rib, longest in the middle of the frond.
            reach = int(1 + 3 * math.sin(math.pi * min(1.0, t * 1.1)))
            for k in range(1, reach + 1):
                pixels.setdefault((x, y + k), (64, 168, 52) if k < reach else (40, 116, 40))
            if t > 0.15:
                pixels.setdefault((x, y - 1), (126, 214, 74))
    for ox, oy in ((-2, 1), (0, 2), (2, 1)):
        for px, py in ((0, 0), (1, 0), (0, 1), (1, 1)):
            pixels[(cx + ox + px, cy + oy + py)] = (112, 66, 34) if px + py < 2 else (78, 44, 24)
    return _shape(pixels)


ISLAND = _island()
TRUNK = _trunk()
FROND_FRAMES = [_fronds(0.05 * math.sin(k * math.pi / 4.0)) for k in range(8)]


def shape_runs(name, shape, level):
    return _cached((name, level), lambda: (shape[0], shape[1], _runs(shape[2], PALETTES[level]["tint"], False)))


def _ring(grow_x=0.0, grow_y=0.0, near_only=False):
    points = []
    for i in range(140):
        a = i * 2 * math.pi / 140
        if near_only and math.sin(a) < -0.3:
            continue
        x = int(round(ISLAND_X + (ISLAND_RX + 2 + grow_x) * math.cos(a)))
        y = int(round(ISLAND_Y + (ISLAND_RY + 1.4 + grow_y) * math.sin(a)))
        if not points or points[-1] != (x, y):
            points.append((x, y))
    return points


FOAM = _ring(near_only=True)
# A faint swell creeps in a few pixels, then the shore foam thickens a little.
# Rings grow less vertically because the sea is seen at a low angle, and the
# far side is left out because the island would hide it.
# Out in the water it is a few faint flecks. It reaches the sand, washes up
# over the edge of the beach, then pulls back.
SWELL_TICKS = 5
# Each swell waits a random while after the last, so they don't keep time.
SWELL_GAP = (HZ * 5, HZ * 12)
_SHORE = [(x, y) for x, y in _ring(-1.0, -0.8, near_only=True)
          if ((x - ISLAND_X) / float(ISLAND_RX)) ** 2 + ((y - ISLAND_Y) / float(ISLAND_RY)) ** 2 >= 1.0]
_WASH = (_ring(-3.0, -2.0, near_only=True), _ring(-5.0, -3.0, near_only=True))
SWELL_PATH = (
    [(_ring(1.5 * d, 0.4 * d, near_only=True), "fleck") for d in (3, 2, 1)]
    + [(_SHORE, "line"), (_WASH[0], "wash"), (_WASH[1], "wash"), (_WASH[0], "wash")]
)
SWELL_LANDS = 3
# Shore foam per step from the moment the swell lands, in sevenths.
SHORE_FOAM = (5, 5, 5, 5, 4, 3, 3)
# Between swells: sevenths lit, and ticks between pattern changes.
SHORE_REST = 2
SHORE_SHIMMER = 10


def _wobble(x):
    return int(round(math.sin(x * 0.09) * 1.2 + math.sin(x * 0.23 + 1.0) * 0.6))


WOBBLE = [_wobble(x) for x in range(W)]


def _column(pal, shift, parity):
    col = bytearray(H * 2)
    top, low = pal["top"], pal["low"]
    for y in range(HORIZON):
        t = y / float(HORIZON - 1)
        lo, hi = fbutil.pack(*_mix(top, low, t * t))
        col[y * 2] = lo
        col[y * 2 + 1] = hi
    sea = pal["sea"]
    for y in range(HORIZON, H):
        depth = y - HORIZON
        band = 0
        for i, start in enumerate(BANDS):
            if depth >= start + (shift if i else 0):
                band = i
        color = sea[band]
        # Checkerboard the row above each band edge, like the old saver.
        if band + 1 < len(BANDS) and depth == BANDS[band + 1] + shift - 1 and (y + parity) & 1:
            color = sea[band + 1]
        lo, hi = fbutil.pack(*color)
        col[y * 2] = lo
        col[y * 2 + 1] = hi
    return bytes(col)


def _base(level):
    pal = PALETTES[level]
    cols = {}
    buf = bytearray(fbutil.FB_BYTES)
    offs = fbutil.COL_OFF
    span = H * 2
    for x in range(W):
        key = (WOBBLE[x], x & 1)
        col = cols.get(key)
        if col is None:
            col = _column(pal, key[0], key[1])
            cols[key] = col
        buf[offs[x]:offs[x] + span] = col
    ox, oy, runs = shape_runs("island", ISLAND, level)
    _stamp(buf, runs, ox, oy)
    return bytes(buf)


def base(level):
    return _cached(("base", level), lambda: _base(level))


def inks(level):
    def build():
        pal = PALETTES[level]
        tint = pal["tint"]
        dark = pal["dark"]
        glint = _mix(pal["sea"][0], (255, 255, 255), 0.55)
        star = int(90 + 160 * dark)
        return {
            "glint": fbutil.pack(*glint),
            "foam": fbutil.pack(*_tint((226, 242, 255), tint)),
            "rod": fbutil.pack(*_tint((150, 98, 52), tint)),
            "line": fbutil.pack(*_tint((222, 226, 232), tint)),
            "bob": fbutil.pack(*_tint((230, 40, 40), tint)),
            "bob2": fbutil.pack(*_tint((250, 250, 250), tint)),
            "zzz": fbutil.pack(220, 226, 255),
            "star": fbutil.pack(star, star, min(255, star + 20)),
            "moon": fbutil.pack(236, 234, 214),
            "cloud": fbutil.pack(*_mix(_tint((252, 252, 255), tint), pal["low"], 0.18)),
            "cloud2": fbutil.pack(*_mix(_tint((206, 214, 234), tint), pal["top"], 0.2)),
            "reflect": fbutil.pack(255, 190, 110),
        }
    return _cached(("inks", level), build)


def _disc(radius):
    return tuple(
        (dx, dy)
        for dx in range(-radius, radius + 1)
        for dy in range(-radius, radius + 1)
        if dx * dx + dy * dy <= radius * radius + radius
    )


SUN = _disc(5)
MOON = tuple(p for p in _disc(4) if (p[0] - 2) ** 2 + (p[1] + 1) ** 2 > 14)
STARS = [(random.randrange(W), random.randrange(HORIZON - 3), random.randrange(60)) for _ in range(46)]


def _cloud(parts):
    light = set()
    shade = set()
    for cx, cy, r in parts:
        for dx in range(-r * 2, r * 2 + 1):
            for dy in range(-r, r + 1):
                if (dx / 2.0) ** 2 + dy * dy <= r * r:
                    point = (cx + dx, cy + dy)
                    if dy > r // 3:
                        shade.add(point)
                    else:
                        light.add(point)
    shade -= light
    cols = {}
    for (x, y) in light:
        cols.setdefault(x, []).append((y, "cloud"))
    for (x, y) in shade:
        cols.setdefault(x, []).append((y, "cloud2"))
    return [(x, sorted(cols[x])) for x in sorted(cols)]


CLOUDS = [
    {"x": 30.0, "y": 4, "v": 0.05, "shape": _cloud(((0, 3, 2), (6, 1, 3), (13, 3, 2)))},
    {"x": 120.0, "y": 9, "v": 0.035, "shape": _cloud(((0, 2, 2), (5, 1, 2), (10, 2, 2)))},
    {"x": 220.0, "y": 2, "v": 0.06, "shape": _cloud(((0, 3, 2), (7, 2, 3), (14, 1, 2), (20, 3, 2)))},
]

GLINTS = [
    {"x": random.uniform(0, W), "y": random.randrange(HORIZON + 2, H), "n": random.randint(2, 5), "life": random.randrange(80)}
    for _ in range(34)
]

STATE = {"clock": int(CYCLE * 0.12), "tick": 0}
SWELL = {"start": -HZ * 60, "next": HZ * 2}
JOHN = {"x": 128.0, "face": 1, "mode": "idle", "timer": 30, "tx": 128.0, "then": "idle", "step": 0, "rod": "", "zz": 0}
SHIPS = {"on": False, "x": 0.0, "dir": 1, "cool": HZ * 25, "waved": False}
GULLS = {"on": False, "x": 0.0, "y": 8.0, "dir": 1, "cool": HZ * 12}


def phase():
    return (STATE["clock"] % CYCLE) / float(CYCLE)


def level_now():
    return min(LEVELS - 1, int(phase() * LEVELS))


def is_night():
    return PALETTES[level_now()]["dark"] > 0.5


def _walk_to(x, then):
    JOHN["mode"] = "walk"
    JOHN["tx"] = float(x)
    JOHN["then"] = then
    JOHN["face"] = 1 if x > JOHN["x"] else -1


def _arrive():
    then = JOHN["then"]
    JOHN["mode"] = then
    if then == "fish":
        JOHN["face"] = -1
        JOHN["rod"] = "wait"
        JOHN["timer"] = random.randint(HZ * 4, HZ * 12)
    elif then == "sit":
        JOHN["face"] = -1
        JOHN["timer"] = random.randint(HZ * 10, HZ * 20)
    elif then == "sleep":
        JOHN["face"] = -1
    else:
        JOHN["timer"] = random.randint(HZ * 2, HZ * 6)


def _choose():
    roll = random.random()
    if roll < 0.4:
        _walk_to(random.uniform(WALK_LO, WALK_HI), "idle")
    elif roll < 0.68:
        _walk_to(FISH_X, "fish")
    elif roll < 0.88:
        _walk_to(SIT_X, "sit")
    else:
        JOHN["timer"] = random.randint(HZ * 2, HZ * 4)
        JOHN["face"] = -JOHN["face"]


def _ship_in_view():
    return SHIPS["on"] and 12 < SHIPS["x"] < W - 24


def _johnny():
    mode = JOHN["mode"]
    night = is_night()
    if night and mode != "sleep" and not (mode == "walk" and JOHN["then"] == "sleep"):
        _walk_to(SLEEP_X, "sleep")
        return
    if mode == "sleep":
        JOHN["zz"] += 1
        if not night:
            JOHN["mode"] = "idle"
            JOHN["timer"] = HZ * 2
        return
    if _ship_in_view() and not SHIPS["waved"] and mode in ("idle", "walk", "sit"):
        SHIPS["waved"] = True
        JOHN["mode"] = "wave"
        JOHN["timer"] = HZ * 6
        JOHN["face"] = 1 if SHIPS["x"] > JOHN["x"] else -1
        return
    JOHN["step"] += 1
    if mode == "walk":
        gap = JOHN["tx"] - JOHN["x"]
        if abs(gap) <= 0.45:
            JOHN["x"] = JOHN["tx"]
            _arrive()
        else:
            JOHN["x"] += 0.45 if gap > 0 else -0.45
        return
    JOHN["timer"] -= 1
    if mode == "fish":
        if JOHN["timer"] > 0:
            return
        rod = JOHN["rod"]
        if rod == "wait":
            JOHN["rod"] = "bite"
            JOHN["timer"] = HZ
        elif rod == "bite":
            JOHN["rod"] = "reel"
            JOHN["timer"] = HZ // 2
        elif rod == "reel":
            if random.random() < 0.5:
                JOHN["rod"] = "catch"
                JOHN["timer"] = HZ * 3
            else:
                JOHN["rod"] = "wait"
                JOHN["timer"] = random.randint(HZ * 3, HZ * 8)
        else:
            JOHN["mode"] = "idle"
            JOHN["timer"] = HZ * 2
        return
    if JOHN["timer"] <= 0:
        if mode in ("sit", "wave"):
            JOHN["mode"] = "idle"
            JOHN["timer"] = HZ
        else:
            _choose()


def _sky_traffic():
    day = PALETTES[level_now()]["dark"] < 0.3
    if SHIPS["on"]:
        SHIPS["x"] += 0.3 * SHIPS["dir"]
        if SHIPS["x"] < -16 or SHIPS["x"] > W + 4:
            SHIPS["on"] = False
            SHIPS["cool"] = random.randint(HZ * 60, HZ * 120)
    else:
        SHIPS["cool"] -= 1
        if SHIPS["cool"] <= 0 and day:
            SHIPS["on"] = True
            SHIPS["waved"] = False
            SHIPS["dir"] = random.choice((-1, 1))
            SHIPS["x"] = -14.0 if SHIPS["dir"] > 0 else float(W + 2)
    if GULLS["on"]:
        GULLS["x"] += 0.9 * GULLS["dir"]
        GULLS["y"] += math.sin(GULLS["x"] * 0.06) * 0.15
        if GULLS["x"] < -8 or GULLS["x"] > W + 8:
            GULLS["on"] = False
            GULLS["cool"] = random.randint(HZ * 15, HZ * 45)
    else:
        GULLS["cool"] -= 1
        if GULLS["cool"] <= 0 and day:
            GULLS["on"] = True
            GULLS["dir"] = random.choice((-1, 1))
            GULLS["x"] = -6.0 if GULLS["dir"] > 0 else float(W + 6)
            GULLS["y"] = random.uniform(5, 14)


def advance():
    STATE["clock"] += 1
    STATE["tick"] += 1
    for cloud in CLOUDS:
        cloud["x"] += cloud["v"]
        if cloud["x"] > W + 4:
            cloud["x"] = -50.0
    for glint in GLINTS:
        glint["life"] -= 1
        glint["x"] += 0.08
        if glint["life"] <= 0:
            glint["x"] = random.uniform(0, W)
            glint["y"] = random.randrange(HORIZON + 2, H)
            glint["n"] = random.randint(2, 5)
            glint["life"] = random.randint(30, 90)
    if STATE["tick"] >= SWELL["next"]:
        SWELL["start"] = STATE["tick"]
        SWELL["next"] = STATE["tick"] + random.randint(*SWELL_GAP)
    _sky_traffic()
    _johnny()


def _sun_and_moon(buf, ink, p):
    if p < 0.58:
        u = (p + 0.04) / 0.62
        sx = int(14 + u * 250)
        sy = int(HORIZON + 5 - math.sin(math.pi * u) * 22)
        low = max(0.0, min(1.0, (sy - 6) / 18.0))
        pair = fbutil.pack(*_mix((255, 252, 226), (255, 110, 40), low))
        for dx, dy in SUN:
            if sy + dy < HORIZON:
                _put(buf, sx + dx, sy + dy, pair)
        if low > 0.55:
            reflect = ink["reflect"]
            for i in range(10):
                y = HORIZON + 1 + i * 2
                half = max(1, 6 - i // 2)
                jitter = (STATE["tick"] // 3 + i * 5) % 3 - 1
                for x in range(sx - half + jitter, sx + half + jitter):
                    if (x + i + STATE["tick"] // 4) % 4:
                        _put(buf, x, y, reflect)
    elif 0.6 < p < 0.94:
        v = (p - 0.6) / 0.34
        mx = int(262 - v * 236)
        my = int(HORIZON + 3 - math.sin(math.pi * v) * 19)
        for dx, dy in MOON:
            if my + dy < HORIZON:
                _put(buf, mx + dx, my + dy, ink["moon"])


def _stars(buf, ink, dark):
    if dark < 0.3:
        return
    tick = STATE["tick"]
    pair = ink["star"]
    for x, y, twinkle in STARS:
        if (tick + twinkle * 7) % 90 < 4:
            continue
        _put(buf, x, y, pair)


def _clouds(buf, ink):
    offs = fbutil.COL_OFF
    for cloud in CLOUDS:
        ox = int(cloud["x"])
        oy = cloud["y"]
        for x, cells in cloud["shape"]:
            sx = ox + x
            if sx < 0 or sx >= W:
                continue
            base = offs[sx]
            for y, tone in cells:
                sy = oy + y
                if 0 <= sy < HORIZON:
                    pair = ink[tone]
                    buf[base + (sy << 1)] = pair[0]
                    buf[base + (sy << 1) + 1] = pair[1]


def _in_island(x, y):
    dx = (x - ISLAND_X) / float(ISLAND_RX + 3)
    dy = (y - ISLAND_Y) / float(ISLAND_RY + 2)
    return dx * dx + dy * dy < 1.0


def _sea(buf, ink):
    pair = ink["glint"]
    for glint in GLINTS:
        if glint["life"] < 8:
            continue
        x0 = int(glint["x"])
        y = glint["y"]
        if _in_island(x0, y):
            continue
        for x in range(x0, x0 + glint["n"]):
            _put(buf, x, y, pair)
    foam = ink["foam"]
    tick = STATE["tick"]
    step = (tick - SWELL["start"]) // SWELL_TICKS
    if 0 <= step < len(SWELL_PATH):
        points, style = SWELL_PATH[step]
        if style == "fleck":
            swell = ink["glint"]
            for i, (x, y) in enumerate(points):
                if i % 9 < 2:
                    _put(buf, x, y, swell)
        else:
            gap = 9 if style == "line" else 5
            for i, (x, y) in enumerate(points):
                if i % gap < 3:
                    _put(buf, x, y, foam)
    # A thin line of shore foam is always there, slowly shimmering. A swell
    # thickens it, then it settles back. The pattern keeps changing so no
    # pixel sits still.
    since = step - SWELL_LANDS
    if 0 <= since < len(SHORE_FOAM):
        amount = SHORE_FOAM[since]
        pattern = step
    else:
        amount = SHORE_REST
        pattern = tick // SHORE_SHIMMER
    for i, (x, y) in enumerate(FOAM):
        if (i * 3 + pattern * 5) % 7 < amount:
            _put(buf, x, y, foam)


def _line(buf, x0, y0, x1, y1, pair):
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        t = i / float(steps)
        _put(buf, int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t)), pair)


def _johnny_frame():
    mode = JOHN["mode"]
    step = JOHN["step"]
    if mode == "walk":
        return ("walk1", "stand", "walk2", "stand")[(step // 4) % 4]
    if mode == "wave":
        return "wave1" if (step // 5) & 1 else "wave2"
    if mode == "fish":
        return "rod"
    if mode in ("sit", "sleep"):
        return mode
    return "stand"


def _draw_johnny(buf, level, ink):
    name = _johnny_frame()
    flip = JOHN["face"] < 0
    runs = sprite(name, level, flip)
    width = len(runs)
    height = len(GRIDS[name][0])
    x = int(JOHN["x"])
    if flip:
        # Wider poses grow away from the body, so keep it in place.
        x -= width - JOHNNY_W
    y = FEET + 1 - height
    _stamp(buf, runs, x, y)
    if name == "rod":
        _draw_rod(buf, x, y, width, level, ink)
    elif name == "sleep":
        _draw_snore(buf, x, y, width, ink)


def _draw_rod(buf, x, y, width, level, ink):
    hand = (x + width - 10, y + 10) if JOHN["face"] < 0 else (x + 9, y + 10)
    way = JOHN["face"]
    rod = JOHN["rod"]
    tip = (hand[0] + way * 4, hand[1] - 10) if rod in ("reel", "catch") else (hand[0] + way * 7, hand[1] - 6)
    _line(buf, hand[0], hand[1], tip[0], tip[1], ink["rod"])
    if rod == "catch":
        _line(buf, tip[0], tip[1], tip[0], tip[1] + 6, ink["line"])
        swing = 1 if (STATE["tick"] // 6) & 1 else 0
        _stamp(buf, sprite("catch", level, way > 0), tip[0] - 3 + swing, tip[1] + 6)
        return
    bob_x = tip[0] + way * 11
    bob_y = ISLAND_Y + 3
    if rod == "wait":
        bob_y += 1 if (STATE["tick"] // 8) & 1 else 0
    elif rod == "bite":
        bob_y += 3 if (STATE["tick"] // 3) & 1 else 1
    elif rod == "reel":
        bob_y = tip[1] + 8
        bob_x = tip[0] + way * 5
    _line(buf, tip[0], tip[1], bob_x, bob_y - 1, ink["line"])
    _put(buf, bob_x, bob_y - 1, ink["bob2"])
    _put(buf, bob_x, bob_y, ink["bob"])


ZED = ("1111", "..1.", ".1..", "1111")


def _draw_snore(buf, x, y, width, ink):
    pair = ink["zzz"]
    for k in range(2):
        age = (JOHN["zz"] + k * 30) % 60
        drift = 8 + age // 8 + k * 2
        # Rise from the front of his face, away from the palm when he leans on it.
        zx = x + drift if JOHN["face"] > 0 else x + width - drift - len(ZED[0])
        zy = y - 2 - age // 5
        for row, bits in enumerate(ZED):
            for col, bit in enumerate(bits):
                if bit == "1":
                    _put(buf, zx + col, zy + row, pair)


def draw(buf):
    p = phase()
    level = level_now()
    pal = PALETTES[level]
    ink = inks(level)
    buf[:] = base(level)
    _stars(buf, ink, pal["dark"])
    _sun_and_moon(buf, ink, p)
    _clouds(buf, ink)
    if SHIPS["on"]:
        _stamp(buf, sprite("ship", level, SHIPS["dir"] < 0), int(SHIPS["x"]), HORIZON - 8)
    _sea(buf, ink)
    ox, oy, runs = shape_runs("trunk", TRUNK, level)
    _stamp(buf, runs, ox, oy)
    _draw_johnny(buf, level, ink)
    frame = (STATE["tick"] // 6) % len(FROND_FRAMES)
    ox, oy, runs = shape_runs(("fronds", frame), FROND_FRAMES[frame], level)
    _stamp(buf, runs, ox, oy)
    if GULLS["on"]:
        name = "gull1" if (STATE["tick"] // 4) & 1 else "gull2"
        _stamp(buf, sprite(name, level), int(GULLS["x"]), int(GULLS["y"]))


if __name__ == "__main__":
    fbutil.play(draw, advance, step=1.0 / HZ, fps=HZ)
