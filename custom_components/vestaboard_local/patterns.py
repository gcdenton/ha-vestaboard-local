"""Abstract color-tile patterns. Pure Python (no Home Assistant imports)."""
from __future__ import annotations

import math
import random

R, O, Y, G, B, V, W, K = 63, 64, 65, 66, 67, 68, 69, 70
RAINBOW = [R, O, Y, G, B, V]
PALETTES = [
    RAINBOW,
    [R, O, Y],            # warm
    [G, B, V],            # cool
    [B, W],               # nautical
    [V, R, O],            # dusk
    [G, Y, W],            # spring
    [R, W, B],            # flag-ish
    [Y, K],               # caution
    [O, B],               # complementary
    [V, B, G, Y],         # aurora
]


def _grid(rows, cols, fill=0):
    return [[fill] * cols for _ in range(rows)]


def _pal(rng, min_len=2):
    return rng.choice([p for p in PALETTES if len(p) >= min_len])


def rainbow_diagonal(rows, cols, rng):
    pal = _pal(rng, 3)
    w = rng.choice([1, 2, 3])
    d = rng.choice([1, -1])
    off = rng.randrange(len(pal))
    return [[pal[((x + d * y) // w + off) % len(pal)] for x in range(cols)] for y in range(rows)]


def stripes(rows, cols, rng):
    pal = _pal(rng)
    if rng.random() < 0.5:
        return [[pal[y % len(pal)]] * cols for y in range(rows)]
    w = rng.choice([1, 2, 3, 4])
    return [[pal[(x // w) % len(pal)] for x in range(cols)] for _ in range(rows)]


def checker(rows, cols, rng):
    a, b = rng.sample(RAINBOW + [W, K], 2)
    s = rng.choice([1, 1, 2, 3])
    return [[a if ((x // s) + (y // s)) % 2 == 0 else b for x in range(cols)] for y in range(rows)]


def confetti(rows, cols, rng):
    density = rng.uniform(0.15, 0.4)
    pal = _pal(rng, 3)
    return [[rng.choice(pal) if rng.random() < density else 0 for _ in range(cols)] for _ in range(rows)]


def sunset(rows, cols, rng):
    sky = [V, R, O, Y]
    g = _grid(rows, cols)
    horizon = rows // 2 + rng.choice([0, 1]) if rows > 3 else rows - 1
    for y in range(rows):
        for x in range(cols):
            if y < horizon:
                idx = min(len(sky) - 1, int(y * len(sky) / max(horizon, 1)))
                g[y][x] = sky[idx]
            else:
                g[y][x] = W if rng.random() < 0.12 else B
    sun_x = rng.randrange(3, cols - 3)
    if horizon - 1 >= 0:
        for dx in (-1, 0, 1):
            g[horizon - 1][sun_x + dx] = W
    return g


def waves(rows, cols, rng):
    g = _grid(rows, cols)
    freq = rng.uniform(0.25, 0.6)
    phase = rng.uniform(0, math.tau)
    amp = rows / 4
    for x in range(cols):
        h = rows / 2 + amp * math.sin(x * freq + phase)
        for y in range(rows):
            depth = y - (rows - h)
            if depth >= 1:
                g[y][x] = B
            elif depth >= 0:
                g[y][x] = W
    return g


def concentric(rows, cols, rng):
    pal = _pal(rng, 3)
    off = rng.randrange(len(pal))
    return [[pal[(min(x, y, cols - 1 - x, rows - 1 - y) + off) % len(pal)] for x in range(cols)]
            for y in range(rows)]


def mondrian(rows, cols, rng):
    g = _grid(rows, cols, W)
    vcuts = sorted(rng.sample(range(2, cols - 2), rng.randint(2, 4)))
    hcuts = sorted(rng.sample(range(1, rows - 1), rng.randint(1, 2))) if rows > 3 else []
    for x in vcuts:
        for y in range(rows):
            g[y][x] = K
    for y in hcuts:
        for x in range(cols):
            g[y][x] = K
    xs = [-1] + vcuts + [cols]
    ys = [-1] + hcuts + [rows]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if rng.random() < 0.35:
                col = rng.choice([R, Y, B])
                for x in range(xs[i] + 1, xs[i + 1]):
                    for y in range(ys[j] + 1, ys[j + 1]):
                        g[y][x] = col
    return g


def rain(rows, cols, rng):
    g = _grid(rows, cols)
    for x in range(cols):
        if rng.random() < 0.45:
            length = rng.randint(1, rows)
            start = rng.randint(0, rows - length)
            for y in range(start, start + length):
                g[y][x] = B
            g[start + length - 1][x] = W
    return g


def skyline(rows, cols, rng):
    night = rng.random() < 0.6
    g = _grid(rows, cols, 0 if night else B)
    body = rng.choice([V, K, B]) if night else rng.choice([K, V])
    x = 0
    while x < cols:
        w = rng.randint(2, 4)
        h = rng.randint(1, rows - 1)
        for xx in range(x, min(cols, x + w)):
            for y in range(rows - h, rows):
                g[y][xx] = Y if (night and rng.random() < 0.25) else body
        x += w + (1 if rng.random() < 0.3 else 0)
    if night:
        mx = rng.randrange(cols)
        if g[0][mx] == 0:
            g[0][mx] = W
    return g


def bricks(rows, cols, rng):
    a, b = rng.sample([R, O, W, K, Y], 2)
    g = _grid(rows, cols)
    for y in range(rows):
        shift = 2 if y % 2 else 0
        for x in range(cols):
            g[y][x] = b if (x + shift) % 4 == 3 else a
    return g


def ombre(rows, cols, rng):
    pal = _pal(rng, 3)
    seg = cols / len(pal)
    g = _grid(rows, cols)
    for y in range(rows):
        for x in range(cols):
            pos = x / seg
            i = int(pos)
            frac = pos - i
            j = min(i + (1 if rng.random() < frac else 0), len(pal) - 1)
            g[y][x] = pal[min(j, len(pal) - 1)]
    return g


STYLES = {
    "rainbow_diagonal": rainbow_diagonal,
    "stripes": stripes,
    "checker": checker,
    "confetti": confetti,
    "sunset": sunset,
    "waves": waves,
    "concentric": concentric,
    "mondrian": mondrian,
    "rain": rain,
    "skyline": skyline,
    "bricks": bricks,
    "ombre": ombre,
}


def make_pattern(rows: int, cols: int, style: str | None = None,
                 rng: random.Random | None = None) -> tuple[str, list[list[int]]]:
    rng = rng or random.Random()
    style = style if style in STYLES else rng.choice(list(STYLES))
    return style, STYLES[style](rows, cols, rng)
