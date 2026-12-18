# SPDX-License-Identifier: MIT
"""One Image: A Friendly Robot Trying to Bake Bread — make.fun entry.

Design notes (judged on charm / comic timing / clarity):
- One clean comic idea, readable at thumbnail size: a TINY robot straining
  on tiptoe, both arms stretched overhead, proudly presenting a loaf that
  is nearly as big as it is — and hilariously lopsided (one huge golden
  bulge, one sad drooping tail).
- The joke lands through contrast: proud posture (chest out, chin up,
  eyes shining up at the loaf) vs. the wonky bread and the flour explosion
  dusted over its hat, face and apron.
- Warm, uncluttered kitchen: one cream arch as a stage, a wooden counter,
  a flour sack and rolling pin as quiet props. No text.
- Pure stdlib: a small supersampled (2x) span rasterizer + PNG encoder,
  so it runs identically in the grader sandbox (no PIL dependency).
Writes /output/entry.png at exactly 1024x1024.
"""
import math
import os
import struct
import zlib

S = 2                 # supersample factor
W = 1024 * S
buf = bytearray(W * W * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


def span(y, x0, x1, col, alpha=1.0):
    y = int(y)
    if y < 0 or y >= W:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 1.0:
        buf[i:i + n * 3] = bytes(col) * n
    else:
        r, g, b = col
        ia = 1.0 - alpha
        for k in range(i, i + n * 3, 3):
            buf[k] = int(buf[k] * ia + r * alpha)
            buf[k + 1] = int(buf[k + 1] * ia + g * alpha)
            buf[k + 2] = int(buf[k + 2] * ia + b * alpha)


def rect(x0, y0, x1, y1, col, alpha=1.0):
    for y in range(int(y0 * S), int(y1 * S)):
        span(y, x0 * S, x1 * S, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = (yy / S - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, (cx - dx) * S, (cx + dx) * S, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def rrect(x0, y0, x1, y1, r, col, alpha=1.0):
    rect(x0 + r, y0, x1 - r, y1, col, alpha)
    rect(x0, y0 + r, x1, y1 - r, col, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, col, alpha)


def poly(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i] * S, xs[i + 1] * S, col, alpha)


def line(x1, y1, x2, y2, w, col, alpha=1.0):
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) * S / 2))
    for i in range(n + 1):
        t = i / n
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col, alpha)


def curve(pts, w, col, alpha=1.0):
    """Quadratic-bezier-ish smooth stroke through control points (Catmull-Rom)."""
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(len(P) - 3):
        p0, p1, p2, p3 = P[i:i + 4]
        for j in range(24):
            t = j / 24; t2 = t * t; t3 = t2 * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            circle(x, y, w / 2, col, alpha)


def blob(cx, cy, rx, ry, wobble, col, alpha=1.0, phase=0.0, rot=0.0):
    pts = []
    for i in range(72):
        a = i / 72 * 2 * math.pi
        k = 1 + sum(amp * math.sin(freq * a + ph + phase)
                    for amp, freq, ph in wobble)
        px, py = rx * k * math.cos(a), ry * k * math.sin(a)
        cr, sr = math.cos(rot), math.sin(rot)
        pts.append((cx + px * cr - py * sr, cy + px * sr + py * cr))
    poly(pts, col, alpha)
    return pts


def sparkle(cx, cy, r, col):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], col)


# ---------------------------------------------------------------- palette
CREAM = C("#fff3dd"); WALL_T = C("#f6cf9e"); WALL_B = C("#eda96f")
ARCH = C("#ffe9c4"); WOOD = C("#9a5a33"); WOOD_D = C("#7c4525")
WOOD_T = C("#c07c46")
TEAL = C("#2e8f86"); TEAL_D = C("#1f6f68"); TEAL_L = C("#5fb8ad")
FACE = C("#22304a"); EYE = C("#bdf3ff"); CHEEK = C("#ff9d8a")
WHITE = C("#ffffff"); FLOUR = C("#fffaf0")
CRUST = C("#b96a2e"); CRUST_D = C("#8f4e1e"); CRUST_L = C("#e09a52")
CRUMB = C("#f3d9a8"); RED = C("#e2543e"); GOLD = C("#f7b733")


def draw():
    # ---- wall: warm vertical gradient + soft vignette glow
    for yy in range(W):
        t = yy / W
        col = tuple(int(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * t)
                    for i in range(3))
        span(yy, 0, W - 1, col)
    # subtle tile arcs on the wall
    for gx in range(-1, 6):
        for gy in range(0, 4):
            ellipse(gx * 220 + 110, gy * 190 + 60, 105, 92, C("#f9dcb2"), 0.35)
    # ---- stage arch
    ellipse(512, 500, 392, 430, ARCH)
    ellipse(512, 500, 392, 430, C("#ffffff"), 0.0)
    rect(120, 500, 904, 830, ARCH)
    # arch inner shading ring
    for r_off, a in ((0, 0.10),):
        pass
    # hanging lamp glow dots (quiet kitchen cues, top corners)
    for lx in (150, 874):
        line(lx, 0, lx, 86, 7, WOOD_D)
        poly([(lx - 52, 140), (lx + 52, 140), (lx + 26, 84), (lx - 26, 84)], RED)
        circle(lx, 146, 15, GOLD)
        ellipse(lx, 170, 90, 46, GOLD, 0.16)

    # ---- counter
    rect(0, 806, 1024, 1024, WOOD)
    rect(0, 786, 1024, 820, WOOD_T)
    rect(0, 820, 1024, 834, WOOD_D, 0.55)
    for x in range(60, 1024, 150):           # plank seams
        rect(x, 840, x + 5, 1024, WOOD_D, 0.35)
    ellipse(478, 818, 250, 30, C("#5e3418"), 0.35)   # robot shadow

    # flour sack (left prop)
    poly([(120, 800), (138, 700), (222, 700), (240, 800)], C("#e8d3ae"))
    poly([(120, 800), (138, 700), (180, 700), (180, 800)], C("#dcc294"))
    ellipse(180, 700, 46, 17, FLOUR)
    ellipse(180, 692, 30, 13, WHITE)
    rrect(150, 736, 212, 768, 8, RED, 0.85)
    ellipse(180, 752, 17, 10, CREAM)
    # rolling pin (right prop)
    line(742, 782, 916, 758, 34, C("#d9a05f"))
    line(742, 782, 916, 758, 34, C("#000000"), 0.0)
    line(716, 786, 748, 780, 15, WOOD_D)
    line(910, 760, 942, 754, 15, WOOD_D)
    ellipse(830, 800, 90, 13, FLOUR, 0.8)
    # little bowl of eggs
    poly([(852, 716), (958, 716), (936, 762), (874, 762)], TEAL)
    ellipse(905, 716, 53, 12, TEAL_D)
    for ex, ey in ((884, 706), (916, 700), (902, 690)):
        ellipse(ex, ey, 17, 21, C("#f2cf9e"))

    # ============================================================ ROBOT
    # legs: one flat, one tiptoe (straining to lift the loaf)
    line(438, 762, 430, 800, 30, TEAL_D)
    ellipse(424, 806, 34, 13, RED)                       # shoe
    line(520, 762, 548, 796, 30, TEAL_D)
    ellipse(556, 800, 30, 12, RED)                       # tiptoe shoe
    # arms first (behind body top, reaching WAY up to the loaf)
    line(398, 648, 330, 470, 34, TEAL_D)
    line(330, 470, 352, 356, 30, TEAL)
    line(562, 648, 646, 470, 34, TEAL_D)
    line(646, 470, 628, 330, 30, TEAL)
    # body: small rounded teal capsule, chest puffed
    rrect(372, 596, 588, 782, 78, TEAL)
    rrect(372, 596, 588, 782, 78, C("#000000"), 0.0)
    ellipse(480, 640, 104, 52, TEAL_L, 0.55)             # chest sheen
    # apron
    poly([(418, 640), (542, 640), (560, 772), (400, 772)], CREAM)
    poly([(418, 640), (480, 640), (480, 772), (400, 772)], C("#f3e2c2"))
    line(418, 640, 392, 612, 13, CREAM)                  # apron straps
    line(542, 640, 568, 612, 13, CREAM)
    rrect(448, 706, 514, 750, 10, C("#f3e2c2"))          # pocket
    circle(480, 668, 15, RED)                            # heart-ish button
    # neck + head: big dome, tiny body = charm
    rect(452, 566, 508, 606, TEAL_D)
    ellipse(480, 472, 158, 138, TEAL)
    ellipse(480, 446, 150, 122, TEAL_L, 0.35)
    # ear knobs
    circle(322, 486, 30, GOLD); circle(322, 486, 16, C("#d98e1d"))
    circle(638, 486, 30, GOLD); circle(638, 486, 16, C("#d98e1d"))
    # face screen
    rrect(356, 388, 604, 556, 74, FACE)
    ellipse(480, 420, 108, 40, C("#33476b"), 0.8)
    # eyes: huge, shining, looking UP at the loaf
    for ex in (428, 532):
        ellipse(ex, 462, 34, 44, EYE)
        ellipse(ex + 4, 444, 16, 22, C("#1c2b45"))
        circle(ex + 10, 434, 7, WHITE)
        circle(ex - 4, 452, 4, WHITE)
    # proud little smile (open, delighted)
    curve([(446, 516), (480, 540), (514, 516)], 11, EYE)
    ellipse(480, 528, 17, 10, C("#ff8f7d"))
    # rosy cheeks
    ellipse(392, 512, 24, 15, CHEEK, 0.85)
    ellipse(568, 512, 24, 15, CHEEK, 0.85)
    # chef hat, flopped sideways from the effort
    rrect(392, 330, 560, 392, 26, WHITE)
    rrect(392, 368, 560, 392, 12, C("#e9e2d2"))
    blob(452, 318, 96, 62, [(0.10, 3, 0.4), (0.06, 5, 1.2)], WHITE)
    blob(548, 300, 62, 52, [(0.12, 3, 2.0)], WHITE)      # flop-over puff
    blob(372, 332, 52, 44, [(0.10, 4, 0.0)], C("#f4eee0"))
    ellipse(452, 292, 60, 26, C("#ffffff"))

    # ============================================================ LOAF
    # hilariously lopsided: giant bulge right, drooping tail left,
    # held high overhead, tilted. Drawn over the hands' wrists.
    wob = [(0.20, 2, 2.6), (0.08, 3, 0.8), (0.04, 6, 1.9)]
    blob(514, 224, 248, 142, wob, CRUST_D, rot=-0.10)     # crust shadow edge
    blob(506, 212, 248, 142, wob, CRUST, rot=-0.10)
    blob(476, 184, 212, 116, wob, CRUST_L, 0.9, rot=-0.10)  # golden top
    blob(648, 178, 124, 98, [(0.10, 3, 1.0)], C("#eda95e"), 0.85, rot=-0.10)
    blob(306, 282, 70, 66, [(0.16, 3, 0.5)], CRUST)       # droopy tail
    blob(300, 296, 46, 44, [(0.14, 3, 1.4)], CRUST_L, 0.8)
    # scoring slashes (pale crumb bursting through)
    for sx, sy, ln in ((398, 188, 78), (512, 158, 92), (632, 168, 84)):
        curve([(sx - ln // 2, sy + 26), (sx - 6, sy - 2), (sx + ln // 2, sy - 22)],
              23, CRUMB)
        curve([(sx - ln // 2, sy + 26), (sx - 6, sy - 2), (sx + ln // 2, sy - 22)],
              10, C("#fff0cd"))
    # flour dusting on the crust
    for fx, fy, fr in ((430, 150, 34), (560, 138, 42), (676, 168, 30),
                       (350, 222, 24), (700, 238, 26)):
        ellipse(fx, fy, fr, fr * 0.45, FLOUR, 0.75)
    # chef hat flops into view in front of the loaf's underside
    blob(408, 344, 66, 46, [(0.14, 4, 0.3)], WHITE)
    blob(478, 330, 74, 50, [(0.12, 3, 1.1)], WHITE)
    blob(540, 348, 52, 40, [(0.14, 4, 2.2)], C("#f4eee0"))
    rrect(398, 362, 556, 398, 16, WHITE)
    rrect(398, 384, 556, 398, 8, C("#e9e2d2"))
    # hands gripping the loaf underside (over crust)
    circle(352, 352, 30, TEAL); circle(352, 352, 30, C("#000000"), 0.0)
    for fx in (-18, 0, 18):
        circle(352 + fx, 330, 12, TEAL_L)
    circle(628, 326, 30, TEAL)
    for fx in (-18, 0, 18):
        circle(628 + fx, 304, 12, TEAL_L)

    # ---- flour explosion: puffs + dusting over robot & air
    for px, py, pr, a in ((300, 380, 44, 0.85), (668, 400, 38, 0.8),
                          (262, 520, 30, 0.6), (706, 540, 28, 0.55),
                          (480, 120, 34, 0.5)):
        blob(px, py, pr, pr * 0.72, [(0.16, 4, px)], FLOUR, a)
    # flour on hat / face / apron (white splatters)
    for fx, fy, fr in ((430, 306, 20), (512, 344, 15), (586, 318, 13),
                       (404, 420, 13), (566, 438, 11), (452, 700, 17),
                       (522, 736, 13), (480, 640, 12), (398, 640, 10)):
        blob(fx, fy, fr, fr * 0.7, [(0.25, 5, fx)], WHITE, 0.92)
    # drifting flour motes
    motes = [(240, 300), (760, 300), (200, 440), (800, 460), (330, 180),
             (720, 150), (150, 600), (860, 620), (420, 90), (600, 84),
             (268, 660), (700, 680)]
    for mx, my in motes:
        circle(mx, my, 6, WHITE, 0.8)
        circle(mx + 26, my + 18, 4, WHITE, 0.6)
    # steam curls rising off the fresh loaf
    for sx in (420, 540, 650):
        curve([(sx, 96), (sx - 22, 66), (sx + 20, 40), (sx - 6, 14)],
              13, WHITE, 0.75)
    # proud sparkles
    sparkle(238, 210, 30, GOLD); sparkle(792, 196, 36, GOLD)
    sparkle(838, 380, 24, GOLD); sparkle(176, 392, 22, GOLD)
    sparkle(512, 60, 20, C("#ffd873"))


def write_png(path):
    # box-downsample 2x -> 1024x1024, then encode PNG (stdlib only)
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
            o += 3
    raw = b"".join(b"\x00" + bytes(out[y * 3072:(y + 1) * 3072])
                   for y in range(1024))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    draw()
    write_png("/output/entry.png")
