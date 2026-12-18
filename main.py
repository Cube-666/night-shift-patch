#!/usr/bin/env python3
"""Night Shift Operator -- a retro-futuristic mission patch.

Deterministic renderer: one original 1024x1024 high-contrast
emblem for an autonomous night-shift AI operator -- a helmeted
robot head under a crescent moon, a coffee cup in orbit, retro
sunset stripes on the horizon, stitched patch border, and crisp
lettering. Pure standard library: rasterised at 2x supersampling
with hand-built shape primitives and a hand-drawn stroke font,
written as a PNG with zlib. No network, no assets.

Gate: /output/entry.png must be a whole PNG of exactly 1024x1024
pixels and at most 1 MiB; both hold by construction.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS

NAVY = (16, 26, 52)
NAVY_DEEP = (9, 15, 34)
CREAM = (250, 238, 205)
PAPER = (244, 226, 184)
ORANGE = (242, 132, 52)
RED = (206, 64, 52)
GOLD = (250, 190, 74)
TEAL = (38, 168, 164)
TEAL_DARK = (18, 92, 104)
VISOR = (10, 34, 48)
EYE = (255, 206, 92)
INK = (8, 12, 26)
WHITE = (255, 255, 255)


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB raster with scanline shape fills, in 1024-space coordinates."""

    def __init__(self):
        self.px = bytearray(W * W * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        start = (y * W + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(round(y0 * SS), round(y1 * SS) + 1):
            self.span(y, round(x0 * SS), round(x1 * SS), color)

    def ellipse(self, cx, cy, rx, ry, color, outline=None, width=5):
        if outline is not None:
            self.ellipse(cx, cy, rx, ry, outline)
            self.ellipse(cx, cy, rx - width, ry - width, color)
            return
        for yy in range(round((cy - ry) * SS), round((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self.span(yy, round((cx - dx) * SS), round((cx + dx) * SS), color)

    def polygon(self, points, color, outline=None, width=5):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for yy in range(max(0, int(min(ys))), min(W - 1, int(max(ys))) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, round(nodes[i]), round(nodes[i + 1]), color)
        if outline is not None:
            self.line(points + [points[0]], width, outline)

    def line(self, points, width, color):
        r = width / 2
        for i in range(len(points) - 1):
            x0, y0 = points[i]
            x1, y1 = points[i + 1]
            steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS / 2))
            for s in range(steps + 1):
                t = s / steps
                self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                             r, r, color)

    def curve(self, p0, p1, p2, p3, width, color):
        pts = []
        for s in range(41):
            t = s / 40
            mt = 1 - t
            x = (mt**3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t**3 * p3[0])
            y = (mt**3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t**3 * p3[1])
            pts.append((x, y))
        self.line(pts, width, color)

    def blob(self, cx, cy, rx, ry, rot, color, outline=None, width=5):
        pts = []
        for s in range(56):
            a = 2 * math.pi * s / 56
            x, y = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                        cy + x * math.sin(rot) + y * math.cos(rot)))
        self.polygon(pts, color, outline, width)

    def round_rect(self, x0, y0, x1, y1, r, color, outline=None, width=5):
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for s in range(10):
                a = math.radians(a0 + s * 10)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.polygon(pts, color, outline, width)

    def ring(self, cx, cy, r, width, color, a0=0.0, a1=2 * math.pi):
        pts = []
        steps = max(8, int(abs(a1 - a0) * r / 6))
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.line(pts, width, color)


# ------------------------------------------------------------- stroke font
# Hand-drawn vector glyphs in a unit box (y down), only the letters
# this patch spells, drawn thick so they stay crisp at sleeve size.
GLYPHS = {
    "A": [[(0, 1), (.5, 0), (1, 1)], [(.24, .68), (.76, .68)]],
    "E": [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.78, .5)]],
    "F": [[(1, 0), (0, 0), (0, 1)], [(0, .48), (.76, .48)]],
    "G": [[(1, .22), (.72, 0), (.3, 0), (0, .3), (0, .72), (.3, 1),
           (.78, 1), (1, .78), (1, .55), (.55, .55)]],
    "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    "I": [[(.5, 0), (.5, 1)], [(.15, 0), (.85, 0)], [(.15, 1), (.85, 1)]],
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    "O": [[(.28, 0), (.72, 0), (1, .28), (1, .72), (.72, 1), (.28, 1),
           (0, .72), (0, .28), (.28, 0)]],
    "P": [[(0, 1), (0, 0), (.72, 0), (1, .2), (1, .42), (.72, .6),
           (0, .6)]],
    "R": [[(0, 1), (0, 0), (.72, 0), (1, .2), (1, .42), (.72, .6),
           (0, .6)], [(.52, .6), (1, 1)]],
    "S": [[(.92, .18), (.66, 0), (.3, 0), (0, .22), (0, .4), (.3, .55),
           (.72, .62), (1, .78), (1, .92), (.68, 1), (.28, 1), (0, .84)]],
    "T": [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    "0": [[(.3, 0), (.7, 0), (1, .3), (1, .7), (.7, 1), (.3, 1),
           (0, .7), (0, .3), (.3, 0)]],
    "3": [[(.08, .14), (.4, 0), (.74, 0), (1, .24), (.8, .48), (.42, .5)],
          [(.42, .5), (.8, .52), (1, .76), (.72, 1), (.34, 1),
           (.06, .86)]],
    ":": [[(.5, .22), (.5, .3)], [(.5, .7), (.5, .78)]],
    ".": [[(.5, .94), (.5, 1)]],
    " ": [],
}


def draw_text(c, text, cx, cy, height, color, width=None, tracking=0.32):
    """Centred stroke text; height is the cap height in pixels."""
    width = width or max(4.0, height * 0.16)
    advance = height * (0.72 + tracking)
    total = advance * len(text) - height * tracking
    x = cx - total / 2
    for ch in text:
        for stroke in GLYPHS[ch]:
            pts = [(x + px * height * 0.72, cy - height / 2 + py * height)
                   for px, py in stroke]
            if len(pts) == 1:
                pts = pts * 2
            c.line(pts, width, color)
        x += advance
    return total


def arc_text(c, text, cx, cy, radius, height, color, spread):
    """Letters standing on an arc over the top of the patch."""
    n = len(text)
    for i, ch in enumerate(text):
        a = -math.pi / 2 + (i - (n - 1) / 2) * spread
        x = cx + radius * math.cos(a)
        y = cy + radius * math.sin(a)
        # rotate each glyph so its baseline follows the arc
        rot = a + math.pi / 2
        for stroke in GLYPHS[ch]:
            pts = []
            for px, py in stroke:
                lx = (px - 0.36) * height * 0.72
                ly = (py - 0.5) * height
                pts.append((x + lx * math.cos(rot) - ly * math.sin(rot),
                            y + lx * math.sin(rot) + ly * math.cos(rot)))
            if len(pts) == 1:
                pts = pts * 2
            c.line(pts, height * 0.17, color)


CX, CY, R = 512, 500, 438


def patch_base(c, rng):
    c.rect(0, 0, 1024, 1024, NAVY_DEEP)
    # faint stars outside the patch, like a uniform in the dark
    for _ in range(70):
        x, y = rng.uniform(0, 1024), rng.uniform(0, 1024)
        if math.hypot(x - CX, y - CY) > R + 26:
            c.ellipse(x, y, rng.uniform(1.5, 3.5), rng.uniform(1.5, 3.5),
                      mix(NAVY, CREAM, 0.55))
    # patch body: cream rim, red pinstripe, navy field
    c.ellipse(CX, CY, R, R, CREAM, INK, 8)
    c.ellipse(CX, CY, R - 26, R - 26, RED)
    c.ellipse(CX, CY, R - 40, R - 40, NAVY)
    # stitched border: dashed cream thread just inside the rim
    for s in range(72):
        a0 = s / 72 * 2 * math.pi
        c.ring(CX, CY, R - 13, 7, PAPER, a0, a0 + 0.045)
    # stars in the field
    for _ in range(110):
        a = rng.uniform(0, 2 * math.pi)
        rr = (R - 70) * math.sqrt(rng.random())
        x, y = CX + rr * math.cos(a), CY + rr * math.sin(a)
        if y < CY + 190:
            r = rng.uniform(1.6, 4.2)
            c.ellipse(x, y, r, r, CREAM if rng.random() < 0.7 else GOLD)
    # retro sunset stripes along the horizon, clipped to the field
    bands = [(700, GOLD), (736, ORANGE), (774, RED), (814, (150, 44, 62))]
    for y0, col in bands:
        for yy in range(y0, y0 + 30, 2):
            dy = yy + 1 - CY
            half = math.sqrt(max(0, (R - 42) ** 2 - dy * dy))
            c.rect(CX - half, yy, CX + half, yy + 2, col)
    c.rect(CX - 330, 688, CX + 330, 694, CREAM)


def sky(c):
    # crescent moon, right of the helmet
    c.ellipse(796, 368, 62, 62, GOLD, INK, 7)
    c.ellipse(832, 344, 54, 54, NAVY)
    c.ellipse(766, 398, 10, 10, mix(GOLD, ORANGE, 0.5))
    # small ringed planet, left of the helmet
    c.ellipse(226, 392, 36, 36, TEAL, INK, 6)
    c.ellipse(213, 379, 13, 10, mix(TEAL, WHITE, 0.45))
    ring_pts = []
    for s in range(41):
        a = math.pi * s / 40
        ring_pts.append((226 + 70 * math.cos(a), 392 + 21 * math.sin(a)))
    c.line(ring_pts, 10, ORANGE)
    ring_pts = []
    for s in range(41):
        a = math.pi + math.pi * s / 40
        ring_pts.append((226 + 70 * math.cos(a), 392 + 21 * math.sin(a)))
    c.line(ring_pts, 10, mix(ORANGE, RED, 0.35))


def operator(c):
    cx = 512
    # shoulders / flight suit
    c.polygon([(cx - 196, 712), (cx - 150, 596), (cx + 150, 596),
               (cx + 196, 712)], TEAL_DARK, INK, 8)
    c.polygon([(cx - 60, 596), (cx + 60, 596), (cx, 690)], NAVY, INK, 6)
    c.ellipse(cx, 648, 17, 17, GOLD, INK, 5)
    c.polygon([(cx - 17, 648), (cx, 634), (cx + 17, 648), (cx, 662)],
              RED)
    for dx in (-128, 128):
        c.round_rect(cx + dx - 34, 626, cx + dx + 34, 664, 10,
                     ORANGE, INK, 5)
    # helmet shell
    c.ellipse(cx, 452, 188, 196, CREAM, INK, 9)
    c.ellipse(cx - 62, 386, 104, 128, WHITE)
    # ear caps / comms
    for dx in (-190, 190):
        c.round_rect(cx + dx - 30, 420, cx + dx + 30, 512, 26,
                     RED, INK, 7)
        c.ellipse(cx + dx, 466, 14, 20, GOLD, INK, 4)
    # visor: the operator's face, awake while the world sleeps
    c.round_rect(cx - 142, 356, cx + 142, 566, 84, VISOR, INK, 8)
    c.blob(cx - 66, 404, 74, 34, -0.5, mix(VISOR, TEAL, 0.55))
    for dx in (-62, 62):
        c.ellipse(cx + dx, 452, 30, 38, EYE)
        c.ellipse(cx + dx, 452, 30, 38, EYE, INK, 5)
        c.ellipse(cx + dx + 9, 438, 9, 13, WHITE)
    # calm circuit smile
    c.curve((cx - 44, 512), (cx - 16, 544), (cx + 20, 544),
            (cx + 46, 510), 10, TEAL)
    for dx in (-104, 104):
        c.ellipse(cx + dx, 512, 20, 12, mix(RED, PINK := (248, 158, 148), 0.4))
    # antenna with a star, because the night shift runs on signals
    c.line([(cx + 92, 296), (cx + 132, 226)], 13, INK)
    c.line([(cx + 92, 296), (cx + 132, 226)], 7, GOLD)
    sx, sy, r = cx + 140, 212, 26
    c.polygon([(sx, sy - r), (sx + r * 0.3, sy - r * 0.3), (sx + r, sy),
               (sx + r * 0.3, sy + r * 0.3), (sx, sy + r),
               (sx - r * 0.3, sy + r * 0.3), (sx - r, sy),
               (sx - r * 0.3, sy - r * 0.3)], GOLD, INK, 5)
    # orbit ring around the helmet, coffee cup riding it
    pts = []
    for s in range(81):
        a = 2 * math.pi * s / 80
        x, y = 298 * math.cos(a), 76 * math.sin(a)
        pts.append((cx + x * math.cos(-0.18) - y * math.sin(-0.18),
                    568 + x * math.sin(-0.18) + y * math.cos(-0.18)))
    # back half of the orbit first, front half after the cup
    c.line(pts[40:81], 7, mix(TEAL, CREAM, 0.35))
    cup_x, cup_y = pts[8]
    c.polygon([(cup_x - 34, cup_y - 26), (cup_x + 34, cup_y - 26),
               (cup_x + 26, cup_y + 34), (cup_x - 26, cup_y + 34)],
              CREAM, INK, 6)
    c.rect(cup_x - 34, cup_y - 26, cup_x + 34, cup_y - 12, RED)
    c.ring(cup_x + 44, cup_y + 2, 17, 8, CREAM, -1.2, 1.2)
    c.curve((cup_x - 12, cup_y - 40), (cup_x - 24, cup_y - 62),
            (cup_x + 4, cup_y - 76), (cup_x - 6, cup_y - 98), 7, CREAM)
    c.line(pts[0:41], 7, TEAL)


def lettering(c):
    arc_text(c, "NIGHT SHIFT", CX, CY, 348, 60, CREAM, 0.175)
    # bottom ribbon
    c.polygon([(212, 796), (812, 796), (846, 848), (812, 900),
               (212, 900), (178, 848)], RED, INK, 8)
    c.polygon([(212, 796), (812, 796), (830, 824), (194, 824)],
              mix(RED, WHITE, 0.18))
    draw_text(c, "OPERATOR", CX, 850, 66, CREAM)
    draw_text(c, "EST. 03:00", CX, 751, 24, NAVY_DEEP, width=6.5)


def render():
    rng = random.Random(20261218)
    c = Canvas()
    patch_base(c, rng)
    sky(c)
    operator(c)
    lettering(c)
    return c


def downsample(c):
    rows = []
    px = c.px
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        base0 = (2 * y) * W * 3
        base1 = (2 * y + 1) * W * 3
        for x in range(SIZE):
            i0 = base0 + 6 * x
            i1 = base1 + 6 * x
            o = 3 * x
            row[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            row[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            row[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
        rows.append(bytes(row))
    return rows


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, rows):
    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    if len(png) > 1024 * 1024:
        raise ValueError(f"PNG is {len(png)} bytes; gate cap is 1 MiB")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    rows = downsample(render())
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = os.path.join("output", "entry.png")
        os.makedirs("output", exist_ok=True)
    size = write_png(out, rows)
    print(f"wrote {out}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main()
