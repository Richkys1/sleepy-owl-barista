#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sleepy Owl Barista - deterministic stdlib-only illustration.

Draws at 2x supersampling with scanline fills, box-downsamples to
1024x1024, and writes a PNG to /output/entry.png (or argv[1]).
No randomness, no third-party code, no network.
"""
import math
import os
import struct
import sys
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
OUT = 1024
buf = bytearray(W * H * 3)


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def blend(old, new, a):
    return tuple(int(o + (n - o) * a) for o, n in zip(old, new))


def span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


_tables = {}


def span_a(y, x0, x1, col, a):
    if y < 0 or y >= H or a <= 0:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    n = x1 - x0 + 1
    i = (y * W + x0) * 3
    seg = bytes(buf[i:i + n * 3])
    for ch in range(3):
        key = (col[ch], round(a, 3))
        tbl = _tables.get(key)
        if tbl is None:
            tbl = bytes(int(v + (col[ch] - v) * a) for v in range(256))
            _tables[key] = tbl
        buf[i + ch:i + n * 3:3] = seg[ch::3].translate(tbl)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        span(y, x0 * S, x1 * S, col)


def rect_a(x0, y0, x1, y1, col, a):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        span_a(y, x0 * S, x1 * S, col, a)


def ellipse(cx, cy, rx, ry, col, a=1.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        if a >= 1:
            span(y, cx - dx, cx + dx, col)
        else:
            span_a(y, cx - dx, cx + dx, col, a)


def circle(cx, cy, r, col, a=1.0):
    ellipse(cx, cy, r, r, col, a)


def poly(pts, col, a=1.0):
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(p)):
            x1, y1 = p[i]; x2, y2 = p[(i + 1) % len(p)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            if a >= 1:
                span(y, nodes[i], nodes[i+1], col)
            else:
                span_a(y, nodes[i], nodes[i+1], col, a)


def disk_stamp(cx, cy, r, col, a=1.0):
    ellipse(cx, cy, r, r, col, a)


def line(p1, p2, width, col, a=1.0):
    x1, y1 = p1; x2, y2 = p2
    d = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(d * S / max(1.0, width * S * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        disk_stamp(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, col, a)


def polyline(pts, width, col, a=1.0, closed=False):
    seq = list(pts) + ([pts[0]] if closed else [])
    for i in range(len(seq) - 1):
        line(seq[i], seq[i+1], width, col, a)


def bez(p0, p1, p2, p3, n=60):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                    u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return out


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
    pts = []
    n = max(8, int(abs(a1 - a0) * 40))
    for i in range(n + 1):
        t = a0 + (a1 - a0) * i / n
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    polyline(pts, width, col, alpha)


def rrect(x0, y0, x1, y1, r, col, a=1.0):
    rect(x0 + r, y0, x1 - r, y1, col) if a >= 1 else rect_a(x0 + r, y0, x1 - r, y1, col, a)
    rect(x0, y0 + r, x1, y1 - r, col) if a >= 1 else rect_a(x0, y0 + r, x1, y1 - r, col, a)
    for cx, cy in ((x0+r, y0+r), (x1-r, y0+r), (x0+r, y1-r), (x1-r, y1-r)):
        circle(cx, cy, r, col, a)


def heart_pts(cx, cy, scale, tilt=0.0, squash=1.0, wobble=0.0):
    """Parametric heart, deliberately lopsided via wobble on one lobe."""
    pts = []
    for i in range(121):
        t = 2 * math.pi * i / 120
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2*t) - 2 * math.cos(3*t) - math.cos(4*t)
        # inflate the left lobe, shrink the right: the joke
        if x < 0:
            x *= 1.0 + wobble
            y = y * (1.0 + wobble * 0.55) if y > 0 else y
        else:
            x *= 1.0 - wobble * 0.75
        x *= scale; y *= -scale * squash
        ct, st = math.cos(tilt), math.sin(tilt)
        pts.append((cx + x * ct - y * st, cy + x * st + y * ct))
    return pts


# palette
INK    = C('#3a2417')
CREAM  = C('#f7e8cf')
WALL   = C('#f3d9ae')
WALL_D = C('#e8c48d')
WOOD   = C('#9a5b33')
WOOD_D = C('#74401f')
WOOD_L = C('#b97c47')
TEAL   = C('#1f7a72')
TEAL_D = C('#14554f')
TEAL_L = C('#3aa79b')
OWL    = C('#a9713f')
OWL_D  = C('#7d4f27')
OWL_L  = C('#c98f55')
BELLY  = C('#f6e3c2')
FACE   = C('#f9ecd4')
APRON  = C('#5d8a5a')
APRON_D= C('#41663f')
COFFEE = C('#5a3317')
COFFEE_L = C('#7d4a22')
MILK   = C('#fff6e6')
STEEL  = C('#c9d2d6')
STEEL_D= C('#8fa0a8')
PINK   = C('#f2a18e')
SUN    = C('#ffb84d')


def background():
    # wall with soft vertical gradient
    for y in range(0, 1024, 4):
        t = y / 1024
        rect(0, y, 1024, y + 4, blend(WALL, C('#eecfa0'), t))
    # wainscot line + floor hint behind counter
    rect(0, 700, 1024, 716, WALL_D)
    # arched sunrise window, upper left
    wx, wy, wr = 168, 210, 118
    rrect(wx - wr - 14, wy - 40, wx + wr + 14, wy + 268, 26, WOOD_D)
    circle(wx, wy - 40, wr, C('#ffe3ae'))
    rect(wx - wr, wy - 40, wx + wr, wy + 254, C('#ffe9bd'))
    circle(wx - 34, wy + 58, 52, SUN)                 # low sun
    circle(wx - 34, wy + 58, 74, SUN, 0.25)
    ellipse(wx + 52, wy - 6, 62, 20, C('#fff3d6'), 0.9)   # clouds
    ellipse(wx - 66, wy + 118, 72, 18, C('#ffd9a0'), 0.85)
    poly([(wx - wr, wy + 254), (wx - 30, wy + 168), (wx + 44, wy + 214),
          (wx + wr, wy + 160), (wx + wr, wy + 254)], C('#d99a5b'))  # rooftops
    line((wx, wy - 158), (wx, wy + 254), 12, WOOD_D)  # mullions
    line((wx - wr, wy + 92), (wx + wr, wy + 92), 12, WOOD_D)
    arc(wx, wy - 40, wr, wr, math.pi, 2 * math.pi, 14, WOOD_D)
    # shelf with cups & jars, upper right
    rect(648, 196, 984, 214, WOOD)
    rect(648, 214, 984, 224, WOOD_D)
    for i, (cx, col) in enumerate([(700, TEAL), (770, C('#c65b3f')),
                                   (840, C('#e0a83c')), (912, APRON)]):
        rrect(cx - 26, 146, cx + 26, 196, 8, col)
        arc(cx + 34, 171, 14, 16, -1.2, 1.2, 8, col)
        rect(cx - 26, 146, cx + 26, 158, blend(col, C('#ffffff'), 0.35))
    rect(676, 330, 984, 348, WOOD)
    rect(676, 348, 984, 358, WOOD_D)
    for cx, col in [(726, C('#8a4b2a')), (806, C('#5d8a5a')), (886, C('#b03a3a'))]:
        rrect(cx - 30, 258, cx + 30, 330, 10, C('#e9dcc3'))
        rrect(cx - 30, 258, cx + 30, 282, 10, col)      # lid band
        ellipse(cx, 306, 17, 12, col)                   # bean label
    # hanging lamps
    for lx in (430, 610, 880):
        line((lx, 0), (lx, 74), 6, INK)
        poly([(lx - 46, 128), (lx + 46, 128), (lx + 20, 72), (lx - 20, 72)], TEAL_D)
        circle(lx, 140, 17, C('#ffd98a'))
        circle(lx, 140, 44, C('#ffd98a'), 0.16)
    # chalk menu board
    rrect(392, 196, 560, 330, 12, WOOD_D)
    rrect(404, 208, 548, 318, 8, C('#33473c'))
    for i, wlen in enumerate((104, 78, 92)):
        rrect(424, 232 + i * 30, 424 + wlen, 240 + i * 30, 4, C('#e8e2cc'), 0.85)
    heart = heart_pts(520, 296, 1.15, tilt=0.35, wobble=0.45)
    poly(heart, C('#e8e2cc'), 0.9)
    # counter
    rect(0, 756, 1024, 1024, WOOD)
    for y in range(756, 1024, 8):
        t = (y - 756) / 268
        rect(0, y, 1024, y + 8, blend(WOOD_L, WOOD_D, t * 0.85))
    rect(0, 742, 1024, 762, WOOD_D)
    rect(0, 742, 1024, 750, WOOD_L)
    for x in range(60, 1024, 150):                      # plank seams
        line((x, 766), (x - 26, 1024), 5, WOOD_D, 0.45)
    ellipse(512, 776, 470, 26, C('#000000'), 0.10)      # soft top shade


def owl():
    # shadow on counter
    ellipse(360, 768, 190, 26, C('#000000'), 0.22)
    # tail feathers peeking left
    for dx, dy, ang in ((-150, 60, 0.5), (-162, 104, 0.85)):
        poly([(360 + dx, 560 + dy), (360 + dx - 66, 560 + dy + 42),
              (360 + dx + 26, 560 + dy + 58)], OWL_D)
    # body: big round, leaning slightly toward the mug (head tilt sells sleepy)
    ellipse(362, 540, 178, 218, OWL)
    ellipse(362, 540, 178, 218, OWL)  # base
    arc(362, 540, 178, 218, 0, 2 * math.pi, 9, INK)
    # ruffled feather tufts on top (little zigzag crest)
    for i, (tx, ty, tl) in enumerate([(272, 362, 30), (320, 340, 38),
                                      (374, 334, 34), (422, 346, 28)]):
        poly([(tx - 26, ty + 26), (tx + 2, ty - tl), (tx + 28, ty + 24)], OWL)
        polyline([(tx - 26, ty + 26), (tx + 2, ty - tl), (tx + 28, ty + 24)], 7, INK)
    # belly
    ellipse(366, 612, 118, 138, BELLY)
    for row in range(3):                                # belly scallops
        for colx in range(3):
            arc(312 + colx * 54, 556 + row * 52, 24, 18, 0.15, math.pi - 0.15,
                6, C('#dfc294'))
    # face disc (heart-shaped barn-owl-ish mask, tilted)
    ellipse(368, 448, 132, 116, FACE)
    arc(368, 448, 132, 116, 0, 2 * math.pi, 8, INK)
    # brow feathers: one raised, one drooping over the shut eye
    polyline(bez((272, 408), (306, 384), (336, 382), (356, 398)), 13, OWL_D)
    polyline(bez((392, 396), (428, 388), (458, 400), (472, 424)), 13, OWL_D)
    # LEFT eye: wide-ish but droopy, looking down at the mug
    circle(316, 452, 34, C('#ffffff'))
    arc(316, 452, 34, 34, 0, 2 * math.pi, 7, INK)
    circle(328, 464, 17, INK)                           # pupil down-right
    circle(334, 457, 6, C('#ffffff'))
    poly([(280, 438), (352, 430), (352, 404), (280, 410)], FACE)  # heavy lid
    polyline(bez((282, 440), (316, 428), (340, 428), (352, 436)), 8, INK)
    # RIGHT eye: half-shut crescent with lashes -- the sleepy tell
    polyline(bez((404, 452), (430, 472), (458, 472), (480, 450)), 11, INK)
    for lx, ly, ex, ey in [(414, 464, 404, 482), (442, 470, 440, 490),
                           (468, 462, 478, 478)]:
        line((lx, ly), (ex, ey), 7, INK)
    # beak: small open yawn
    ellipse(382, 512, 26, 20, C('#e08a2e'))
    ellipse(382, 518, 17, 12, C('#8a4b16'))
    ellipse(382, 524, 11, 6, PINK)
    arc(382, 512, 26, 20, 0, 2 * math.pi, 6, INK)
    # blush
    ellipse(282, 512, 26, 15, PINK, 0.65)
    ellipse(466, 506, 24, 14, PINK, 0.65)
    # apron over belly: bib + skirt + straps + pocket with spoon
    poly([(300, 560), (436, 560), (462, 742), (274, 742)], APRON)
    polyline([(300, 560), (436, 560), (462, 742), (274, 742)], 8, INK, closed=True)
    line((306, 560), (292, 516), 13, APRON_D)           # straps
    line((430, 560), (446, 516), 13, APRON_D)
    rect(296, 556, 440, 574, APRON_D)                   # waistband
    rrect(330, 648, 414, 722, 12, APRON_D)              # pocket
    polyline([(330, 660), (414, 660), (414, 710), (402, 722), (342, 722),
              (330, 710)], 6, INK, closed=True)
    line((386, 650), (398, 606), 9, STEEL_D)            # spoon handle
    ellipse(400, 598, 12, 16, STEEL)
    arc(400, 598, 12, 16, 0, 2 * math.pi, 5, STEEL_D)
    heart = heart_pts(362, 612, 1.5, tilt=-0.18, wobble=0.4)  # apron emblem
    poly(heart, MILK, 0.92)
    # feet on counter edge
    for fx in (300, 428):
        for toe in (-20, 0, 20):
            line((fx, 750), (fx + toe, 772), 11, C('#e08a2e'))
    # left wing resting, drooping with tiredness
    poly(bez((216, 520), (168, 600), (176, 690), (232, 724), 30) +
         bez((232, 724), (268, 660), (262, 570), (252, 516), 30), OWL_D)
    polyline(bez((216, 520), (168, 600), (176, 690), (232, 724), 30), 8, INK)
    for i in range(3):
        polyline(bez((206, 580 + i * 44), (196, 624 + i * 44),
                     (206, 660 + i * 40), (228, 682 + i * 34), 20),
                 6, C('#5f3a1a'), 0.7)


def mug_and_pour():
    # saucer + shadow
    ellipse(712, 918, 248, 40, C('#000000'), 0.25)
    ellipse(712, 906, 238, 42, C('#e9dcc3'))
    arc(712, 906, 238, 42, 0, 2 * math.pi, 7, INK)
    ellipse(712, 902, 168, 28, C('#d8c6a4'))
    # mug body (tapered) + handle behind
    arc(912, 742, 74, 96, -1.35, 1.35, 34, TEAL)
    arc(912, 742, 74, 96, -1.35, 1.35, 38, INK, 0.0)
    polyline(bez((884, 656), (968, 668), (986, 742), (962, 824), 30), 10, INK)
    polyline(bez((884, 656), (968, 668), (986, 742), (962, 824), 30), 26, TEAL)
    polyline(bez((962, 824), (940, 856), (906, 862), (884, 848), 20), 26, TEAL)
    body = bez((522, 646), (530, 790), (566, 884), (640, 900), 30) + \
           bez((640, 900), (760, 912), (846, 884), (880, 812), 24) + \
           bez((880, 812), (900, 742), (902, 690), (900, 646), 24)
    poly(body + [(522, 646)], TEAL)
    polyline(body, 9, INK)
    # glossy highlight + stripe
    polyline(bez((566, 690), (574, 780), (596, 848), (630, 876), 30),
             26, TEAL_L, 0.75)
    poly([(548, 806), (882, 806), (870, 852), (566, 852)], C('#f2c14e'), 0.92)
    polyline([(548, 806), (882, 806)], 6, INK, 0.55)
    # tiny owl face printed on mug (echo gag)
    circle(688, 742, 13, MILK); circle(736, 742, 13, MILK)
    circle(690, 746, 6, INK); circle(738, 746, 6, INK)
    poly([(704, 756), (720, 756), (712, 770)], C('#e08a2e'))
    # coffee surface
    ellipse(711, 646, 189, 57, COFFEE)
    ellipse(711, 642, 172, 48, COFFEE_L)
    arc(711, 646, 189, 57, 0, 2 * math.pi, 10, INK)
    arc(711, 646, 189, 57, math.pi * 0.08, math.pi * 0.92, 12, TEAL_L)
    # THE crooked heart: one fat lobe, one shrivelled, tilted hard
    heart = heart_pts(710, 638, 4.5, tilt=0.28, squash=0.66, wobble=0.55)
    poly(heart, MILK)
    polyline(heart, 5, C('#e5cf9f'), closed=True)
    # a sad little milk blob that missed, sliding off the heart
    ellipse(796, 668, 20, 9, MILK, 0.95)
    ellipse(828, 678, 10, 5, MILK, 0.9)
    ellipse(612, 622, 13, 6, MILK, 0.85)
    # milk stream: tapered wobbly arc from pitcher spout into the heart
    stream = bez((652, 542), (668, 580), (676, 604), (686, 630), 40)
    for i in range(len(stream) - 1):
        wdt = 15 - 8 * i / len(stream)
        line(stream[i], stream[i+1], wdt, MILK)
    for i in range(0, len(stream) - 1, 3):              # wobble highlight
        line(stream[i], stream[i+1], 4, C('#ffffff'), 0.8)
    for dx, dy, r in [(634, 570, 6), (646, 600, 5), (712, 606, 5), (664, 620, 4)]:
        circle(dx, dy, r, MILK)                          # stray droplets
    ellipse(682, 632, 22, 8, MILK)                       # splash crown base
    for dx, dy in [(664, 618), (682, 610), (700, 618)]:
        circle(dx, dy, 6, MILK)


def pitcher_and_wing():
    # right wing reaching out to the handle (drawn first, pitcher over)
    wing = bez((486, 560), (520, 540), (540, 532), (552, 544), 24) + \
           bez((552, 544), (534, 584), (506, 604), (490, 600), 24)
    poly(wing, OWL_D)
    polyline(bez((486, 560), (520, 540), (540, 532), (552, 544), 24), 8, INK)
    # steel milk pitcher tilted toward the mug, clear of the owl's face
    body = [(548, 408), (642, 448), (668, 536), (640, 558),
            (556, 522), (528, 442)]
    poly(body, STEEL)
    polyline(body, 8, INK, closed=True)
    poly([(548, 408), (642, 448), (630, 474), (542, 436)], STEEL_D)  # rim band
    ellipse(594, 430, 54, 20, MILK)                      # milk surface in jug
    arc(594, 430, 54, 20, 0, 2 * math.pi, 6, STEEL_D)
    polyline(bez((560, 470), (588, 492), (616, 516), (638, 544), 16),
             14, C('#eef3f5'), 0.85)                     # steel highlight
    # spout lip pointing down at the mug; the stream starts here
    poly([(642, 448), (676, 502), (668, 544), (642, 526), (630, 474)], STEEL)
    polyline([(642, 448), (676, 502), (668, 544)], 8, INK)
    circle(656, 540, 9, MILK)
    # handle loop on the left of the jug
    arc(528, 476, 30, 44, math.pi * 0.55, math.pi * 1.75, 14, STEEL_D)
    # two small feather tips gripping the handle, beside (not on) the face
    for fx, fy in [(508, 452), (502, 488)]:
        ellipse(fx, fy, 19, 12, OWL)
        arc(fx, fy, 19, 12, 0, 2 * math.pi, 5, INK, 0.65)
    polyline(bez((556, 522), (592, 538), (620, 550), (640, 558), 16),
             12, STEEL_D, 0.8)                           # base shading


def steam_and_zzz():
    # steam curls rising from the mug, one curls into a heart-ish loop
    for x0, hgt, ph in [(812, 176, 1.4), (872, 128, 0.2)]:
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((x0 + 26 * math.sin(t * 5.2 + ph) * (0.4 + t),
                        596 - hgt * t))
        polyline(pts, 13, C('#ffffff'), 0.55)
        polyline(pts, 6, C('#ffffff'), 0.75)
    # Zzz drifting from the owl's shut eye, growing as they float away
    def zed(cx, cy, s, col, a):
        polyline([(cx - s, cy - s), (cx + s, cy - s), (cx - s, cy + s),
                  (cx + s, cy + s)], max(6, s * 0.42), col, a)
    zed(512, 378, 16, C('#4a5a8a'), 0.95)
    zed(560, 322, 23, C('#4a5a8a'), 0.85)
    zed(622, 254, 32, C('#4a5a8a'), 0.72)


def foreground():
    # croissant on a plate, lower left
    ellipse(150, 928, 128, 30, C('#000000'), 0.22)
    ellipse(150, 916, 124, 32, C('#e9dcc3'))
    arc(150, 916, 124, 32, 0, 2 * math.pi, 6, INK)
    for i, (cx, cy, rx, ry) in enumerate([(84, 896, 34, 24), (128, 880, 42, 30),
                                          (176, 880, 42, 30), (216, 898, 32, 22)]):
        ellipse(cx, cy, rx, ry, C('#d98e3b') if i % 2 else C('#c47a2a'))
        arc(cx, cy, rx, ry, math.pi * 1.05, math.pi * 1.95, 6, C('#9a5b1e'))
    # scattered coffee beans
    for bx, by, ang in [(330, 936, 0.4), (392, 956, -0.6), (452, 930, 1.1),
                        (918, 952, 0.2), (862, 972, -0.9)]:
        ellipse(bx, by, 17, 12, C('#5a3317'))
        line((bx - 12 * math.cos(ang), by - 12 * math.sin(ang)),
             (bx + 12 * math.cos(ang), by + 12 * math.sin(ang)), 4, C('#3a2010'))
    # sugar cubes near mug
    for sx, sy in [(452, 884), (492, 902)]:
        rrect(sx, sy, sx + 40, sy + 36, 7, C('#fffaf0'))
        polyline([(sx, sy + 8), (sx + 40, sy + 8)], 4, C('#d8c6a4'))
    # vignette corners for warmth
    for cx, cy in [(0, 0), (1024, 0), (0, 1024), (1024, 1024)]:
        for r, a in [(420, 0.05), (300, 0.06), (190, 0.07)]:
            circle(cx, cy, r, C('#5a3317'), a)


def write_png(path):
    raw = bytearray()
    for y in range(OUT):
        raw.append(0)
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        for x in range(OUT):
            i = r0 + 6 * x; j = r1 + 6 * x
            raw.append((buf[i] + buf[i+3] + buf[j] + buf[j+3]) >> 2)
            raw.append((buf[i+1] + buf[i+4] + buf[j+1] + buf[j+4]) >> 2)
            raw.append((buf[i+2] + buf[i+5] + buf[j+2] + buf[j+5]) >> 2)

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', OUT, OUT, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(bytes(raw), 9))
    png += chunk(b'IEND', b'')
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    background()
    owl()
    mug_and_pour()
    pitcher_and_wing()
    steam_and_zzz()
    foreground()
    out = sys.argv[1] if len(sys.argv) > 1 else '/output/entry.png'
    n = write_png(out)
    print(f'wrote {out} {OUT}x{OUT} {n} bytes')


if __name__ == '__main__':
    main()
