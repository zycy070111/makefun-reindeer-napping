#!/usr/bin/env python3
"""One wordless image: Santa's reindeer caught napping on the job.

Pure Python 3.13 standard library.  Every shape is hand-coded vector
geometry rasterised onto a supersampled canvas and written out as a
1200x900 PNG (output.png).  No external assets, no text, deterministic.
"""

import math
import os
import random
import struct
import zlib

W, H = 1200, 900          # final image size
SS = 2                    # supersampling factor for smooth edges
CW, CH = W * SS, H * SS   # canvas size


def C(hexstr, a=255):
    """'#rrggbb' -> (r, g, b, a)."""
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


# ---------------------------------------------------------------- palette
SKY_TOP   = C('#0d1b3e')
SKY_BOT   = C('#2b4a7a')
MOON      = C('#f7ead0')
STAR      = C('#fff6d8')
PINE_FAR  = C('#173a4d')
PINE_NEAR = C('#0f2c3a')
SNOW      = C('#eef4fb')
SNOW_SH   = C('#c9d9ee')
SNOW_DEEP = C('#a9c2e2')
BROWN     = C('#a9744f')
BROWN_DK  = C('#7d4f30')
BROWN_LT  = C('#c98f5f')
CREAM     = C('#f3e2c7')
ANTLER    = C('#d9b98a')
NOSE      = C('#e8323f')
RED       = C('#c1272d')
RED_DK    = C('#8f1d24')
RED_LT    = C('#e05252')
GOLD      = C('#f2b544')
GOLD_DK   = C('#c9822e')
GREEN     = C('#2e7d5b')
GREEN_DK  = C('#1f5c40')
SKIN      = C('#f6c39a')
WHITE     = C('#ffffff')
INK       = C('#26303e')
PILLOW    = C('#5b7fc4')
PILLOW_DK = C('#43639f')
BLANKET   = C('#b8323c')
BLANKET_2 = C('#f0dfc2')
BUBBLE    = C('#cfe4ff', 150)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    # -- low level ------------------------------------------------------
    def span(self, y, x0, x1, col):
        """Fill horizontal span [x0, x1] on canvas row y (canvas coords)."""
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        r, g, b, a = col
        base = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if a >= 255:
            self.px[base:base + n * 3] = bytes((r, g, b)) * n
        else:
            ia = 255 - a
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i]     = (r * a + px[i] * ia) // 255
                px[i + 1] = (g * a + px[i + 1] * ia) // 255
                px[i + 2] = (b * a + px[i + 2] * ia) // 255

    def polygon(self, pts, col):
        """Scanline polygon fill.  pts are in image (unscaled) coords."""
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = max(0, int(min(ys))), min(CH - 1, int(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    nodes.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(math.ceil(nodes[i] - 0.5)),
                          int(math.floor(nodes[i + 1] - 0.5)), col)

    # -- shapes (image coords) ------------------------------------------
    def ellipse(self, cx, cy, rx, ry, col, rot=0.0, seg=56):
        cr, sr = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(seg):
            t = 2 * math.pi * i / seg
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.polygon(pts, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def rect(self, x, y, w, h, col, rot=0.0):
        cx, cy = x + w / 2, y + h / 2
        cr, sr = math.cos(rot), math.sin(rot)
        pts = []
        for dx, dy in ((-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)):
            pts.append((cx + dx * cr - dy * sr, cy + dx * sr + dy * cr))
        self.polygon(pts, col)

    def rrect(self, x, y, w, h, rad, col, rot=0.0):
        cx, cy = x + w / 2, y + h / 2
        cr, sr = math.cos(rot), math.sin(rot)
        pts = []
        for ccx, ccy, a0 in ((x + w - rad, y + rad, -90), (x + w - rad, y + h - rad, 0),
                             (x + rad, y + h - rad, 90), (x + rad, y + rad, 180)):
            for k in range(7):
                t = math.radians(a0 + 90 * k / 6)
                px_, py_ = ccx + rad * math.cos(t), ccy + rad * math.sin(t)
                dx, dy = px_ - cx, py_ - cy
                pts.append((cx + dx * cr - dy * sr, cy + dx * sr + dy * cr))
        self.polygon(pts, col)

    def line(self, p1, p2, width, col):
        """Thick line segment with round caps."""
        (x1, y1), (x2, y2) = p1, p2
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * width / 2, dx / ln * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
        self.circle(x1, y1, width / 2, col)
        self.circle(x2, y2, width / 2, col)

    def polyline(self, pts, width, col):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, col)

    def bezier(self, p0, p1, p2, p3, width, col, steps=36):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            u = 1 - t
            x = u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0]
            y = u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]
            pts.append((x, y))
        self.polyline(pts, width, col)
        return pts

    def arc(self, cx, cy, r, a0, a1, width, col, ry=None):
        ry = r if ry is None else ry
        steps = max(8, int(abs(a1 - a0) / 6))
        pts = []
        for i in range(steps + 1):
            t = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + r * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, width, col)

    def ring(self, cx, cy, r, width, col):
        self.arc(cx, cy, r, 0, 360, width, col)


# ------------------------------------------------------------------- scene
def pine(cv, x, base, h, col):
    w = h * 0.42
    cv.rect(x - h * 0.035, base - h * 0.12, h * 0.07, h * 0.14, C('#4a3220'))
    for i, frac in enumerate((1.0, 0.78, 0.55)):
        ty = base - h * (0.10 + 0.30 * i)
        by = ty - h * 0.42
        cv.polygon([(x - w * frac / 2, ty), (x + w * frac / 2, ty), (x, by)], col)
        # snow dusting on each tier: a thin cap near the tip only
        cv.polygon([(x - w * frac * 0.16, ty - h * 0.24),
                    (x + w * frac * 0.16, ty - h * 0.24),
                    (x, by + h * 0.03)], C('#dfeaf6', 150))


def gift(cv, x, y, w, h, body, ribbon, rot=0.0):
    cv.rrect(x, y, w, h, 6, body, rot)
    cv.rect(x + w / 2 - 6, y, 12, h, ribbon, rot)
    cv.rect(x, y + h / 2 - 6, w, 12, ribbon, rot)
    # bow
    cv.ellipse(x + w / 2 - 13, y - 7, 14, 8, ribbon, rot - 0.5)
    cv.ellipse(x + w / 2 + 13, y - 7, 14, 8, ribbon, rot + 0.5)


def bell(cv, x, y, r=11):
    cv.circle(x, y, r, GOLD)
    cv.circle(x - r * 0.35, y - r * 0.35, r * 0.32, C('#ffe3a1'))
    cv.line((x - r * 0.7, y + r * 0.45), (x + r * 0.7, y + r * 0.45), 3, GOLD_DK)
    cv.circle(x, y + r * 0.72, r * 0.22, GOLD_DK)


def draw(cv):
    rng = random.Random(20261220)

    # ---- sky gradient
    for y in range(CH):
        t = min(1.0, y / (CH * 0.78))
        col = tuple(int(SKY_TOP[i] + (SKY_BOT[i] - SKY_TOP[i]) * t)
                    for i in range(3)) + (255,)
        cv.span(y, 0, CW - 1, col)

    # ---- stars
    for _ in range(170):
        x, y = rng.uniform(0, W), rng.uniform(0, 560)
        r = rng.uniform(1.2, 3.2)
        cv.circle(x, y, r, C('#fff6d8', rng.randint(120, 255)))
    for x, y, r in ((330, 90, 11), (620, 60, 9), (900, 120, 12), (1080, 70, 9), (520, 170, 8)):
        cv.polygon([(x, y - r), (x + r * 0.22, y - r * 0.22), (x + r, y),
                    (x + r * 0.22, y + r * 0.22), (x, y + r),
                    (x - r * 0.22, y + r * 0.22), (x - r, y),
                    (x - r * 0.22, y - r * 0.22)], STAR)

    # ---- crescent moon: outer arc one way, inner arc back (true crescent,
    #      so the stars show through the bite instead of a painted disc)
    moon_pts = []
    for i in range(49):                                  # outer edge, long way round
        a = math.radians(-88 - 242 * i / 48)
        moon_pts.append((150 + 62 * math.cos(a), 138 + 62 * math.sin(a)))
    for i in range(1, 41):                               # inner edge, bulging left
        a = math.radians(70.8 + 160.2 * i / 40)
        moon_pts.append((186 + 54 * math.cos(a), 118 + 54 * math.sin(a)))
    cv.polygon(moon_pts, MOON)
    cv.circle(106, 116, 6, C('#e6d3ac'))                 # crater shading
    cv.circle(114, 166, 5, C('#e6d3ac'))
    cv.circle(238, 92, 7, STAR)

    # ---- distant pines + far hill
    cv.ellipse(180, 700, 560, 150, C('#b9cfe8'))
    cv.ellipse(1020, 715, 560, 160, C('#b9cfe8'))
    for x, h in ((40, 250), (120, 190), (700, 210), (790, 160), (1140, 240), (1050, 175)):
        pine(cv, x, 648, h, PINE_FAR)

    # ---- snow ground
    cv.ellipse(600, 1010, 900, 390, SNOW)
    cv.ellipse(140, 830, 340, 90, C('#e2edf9'))
    cv.ellipse(1060, 850, 360, 100, C('#e2edf9'))
    # sparkle + drift shading
    for _ in range(90):
        x, y = rng.uniform(0, W), rng.uniform(660, 895)
        cv.circle(x, y, rng.uniform(1.5, 3), C('#ffffff', 200))
    cv.arc(300, 812, 190, 15, 150, 5, SNOW_SH, ry=34)
    cv.arc(950, 828, 230, 20, 160, 5, SNOW_SH, ry=38)

    # near pines framing the corners, with string lights on the left one
    pine(cv, 46, 760, 430, PINE_NEAR)
    pine(cv, 1168, 770, 400, PINE_NEAR)
    light_cols = [RED_LT, GOLD, C('#57c98a'), C('#5aa7e8'), C('#e87fc0')]
    for row, (y, half) in enumerate(((470, 58), (548, 84), (632, 108))):
        pts = []
        for i in range(21):
            t = i / 20
            pts.append((46 - half + 2 * half * t, y + 26 * math.sin(math.pi * t)))
        cv.polyline(pts, 3, C('#0a1e28'))
        for i in range(1, 10):
            t = i / 10
            x = 46 - half + 2 * half * t
            yy = y + 26 * math.sin(math.pi * t)
            cv.circle(x, yy + 8, 7, light_cols[(i + row) % len(light_cols)])
            cv.circle(x, yy + 8, 13, C('#ffe9a8', 60))

    # ============================================================ sleigh
    # ground shadow, firm enough to ground the runners
    cv.ellipse(955, 692, 215, 30, SNOW_DEEP)
    cv.ellipse(958, 684, 185, 19, C('#8fb0d8', 170))
    # gifts piled in the back
    gift(cv, 1010, 372, 104, 92, GREEN, GOLD, rot=0.06)
    gift(cv, 920, 398, 92, 84, C('#5b7fc4'), C('#f3e2c7'), rot=-0.08)
    gift(cv, 1046, 452, 84, 74, C('#e87fc0'), WHITE, rot=0.12)
    gift(cv, 962, 452, 76, 68, GOLD, RED, rot=-0.05)
    # sack
    cv.ellipse(1088, 470, 52, 62, RED_DK, rot=0.25)
    cv.ellipse(1064, 416, 22, 16, RED_DK, rot=-0.5)
    # sleigh body: curved hull
    hull = [(792, 492), (850, 540), (930, 566), (1040, 566), (1128, 532),
            (1152, 470), (1130, 452), (1040, 500), (920, 506), (828, 486),
            (796, 452)]
    cv.polygon(hull, RED)
    cv.polygon([(796, 452), (828, 486), (920, 506), (1040, 500), (1130, 452),
                (1144, 478), (1044, 528), (918, 532), (818, 508), (786, 470)], RED_LT)
    # gold trim + side swirl + bells along the rim
    cv.bezier((800, 466), (900, 522), (1050, 522), (1136, 466), 7, GOLD)
    cv.arc(965, 540, 26, 0, 300, 6, GOLD)
    cv.arc(965, 540, 13, 60, 360, 5, GOLD)
    for x, y in ((852, 500), (930, 518), (1012, 516), (1086, 492)):
        bell(cv, x, y, 10)
    # runners + struts
    cv.bezier((770, 640), (880, 676), (1060, 676), (1150, 628), 11, GOLD_DK)
    cv.bezier((1150, 628), (1180, 606), (1186, 572), (1158, 552), 11, GOLD_DK)
    cv.bezier((770, 640), (742, 626), (738, 596), (762, 580), 11, GOLD_DK)
    for x in (850, 960, 1070):
        cv.line((x, 566), (x - 8, 652), 10, GOLD_DK)
    # front lantern, lit and waiting, hanging off the sleigh's nose
    cv.line((812, 476), (806, 512), 6, INK)
    cv.circle(806, 538, 30, C('#ffd873', 70))
    cv.rrect(786, 510, 40, 54, 8, INK)
    cv.rrect(794, 518, 24, 38, 6, C('#ffd873'))
    cv.arc(806, 510, 14, 180, 360, 5, INK)

    # ============================================================ Santa
    # standing between reindeer and sleigh, arms crossed, foot tapping
    sx = 712
    cv.ellipse(sx, 694, 86, 18, SNOW_DEEP)
    # legs + boots (one boot lifted mid-tap)
    cv.rect(sx - 42, 596, 34, 66, RED_DK)
    cv.rect(sx + 10, 596, 34, 52, RED_DK)
    cv.rrect(sx - 54, 654, 58, 26, 10, INK)                    # planted boot
    cv.rrect(sx + 6, 640, 58, 26, 10, INK, rot=-0.28)          # tapping boot
    for r in (26, 42):                                          # tap motion arcs
        cv.arc(sx + 78, 652, r, -50, 55, 5, C('#7d97bd'))
    # coat
    cv.polygon([(sx - 62, 470), (sx + 62, 470), (sx + 76, 620), (sx - 76, 620)], RED)
    cv.ellipse(sx, 545, 76, 82, RED)
    cv.rect(sx - 76, 596, 152, 26, WHITE)                       # fur hem
    cv.rect(sx - 70, 540, 140, 30, INK)                         # belt
    cv.rrect(sx - 20, 544, 40, 24, 4, GOLD)
    cv.rrect(sx - 11, 550, 22, 13, 3, INK)
    cv.rect(sx - 9, 470, 18, 72, WHITE)                         # fur placket
    # beard + face
    cv.ellipse(sx, 448, 58, 66, WHITE)
    cv.ellipse(sx, 492, 40, 44, WHITE)
    cv.ellipse(sx, 404, 46, 42, SKIN)
    cv.ellipse(sx - 44, 410, 15, 26, WHITE)                     # side hair
    cv.ellipse(sx + 44, 410, 15, 26, WHITE)
    cv.ellipse(sx, 438, 34, 20, WHITE)                          # moustache
    cv.circle(sx, 424, 11, C('#ef9a7d'))                        # nose
    cv.circle(sx - 26, 430, 10, C('#f2a18c', 170))              # cheeks
    cv.circle(sx + 26, 430, 10, C('#f2a18c', 170))
    # eyes glancing sideways at the reindeer, one brow raised
    cv.ellipse(sx - 17, 404, 10, 8, WHITE)
    cv.ellipse(sx + 16, 404, 10, 8, WHITE)
    cv.circle(sx - 21, 405, 5, INK)
    cv.circle(sx + 12, 405, 5, INK)
    cv.arc(sx - 17, 394, 13, 200, 335, 6, C('#8a7a68'))
    cv.arc(sx + 16, 387, 13, 205, 340, 6, C('#8a7a68'))
    # hat, slightly askew
    cv.polygon([(sx - 50, 382), (sx + 50, 382), (sx + 26, 312), (sx - 6, 300)], RED)
    cv.bezier((sx + 26, 312), (sx + 66, 300), (sx + 84, 330), (sx + 74, 362), 26, RED)
    cv.rrect(sx - 54, 368, 108, 26, 12, WHITE)
    cv.circle(sx + 74, 368, 17, WHITE)
    # arms folded tight across the beard tip: he has been waiting a while
    cv.line((sx - 62, 492), (sx + 46, 538), 36, RED_DK)
    cv.line((sx + 62, 492), (sx - 46, 538), 36, RED)
    cv.circle(sx + 54, 540, 16, WHITE)                          # cuffs
    cv.circle(sx - 54, 540, 16, WHITE)
    cv.circle(sx + 63, 546, 12, SKIN)                           # hands tucked in
    cv.circle(sx - 63, 546, 12, SKIN)
    # pocket watch dangling from his belt, checked once too often
    cv.bezier((sx - 56, 562), (sx - 94, 590), (sx - 98, 620), (sx - 88, 642), 4, GOLD_DK)
    cv.circle(sx - 88, 658, 21, GOLD)
    cv.circle(sx - 88, 658, 16, C('#fff8e6'))
    cv.line((sx - 88, 658), (sx - 88, 646), 4, INK)
    cv.line((sx - 88, 658), (sx - 78, 662), 4, INK)

    # ============================================================ reindeer
    # sprawled on its side in the snow, fast asleep
    cv.ellipse(392, 726, 300, 42, SNOW_DEEP)                    # shadow
    # pillow under the head
    cv.rrect(96, 612, 230, 84, 38, PILLOW, rot=0.05)
    cv.rrect(96, 612, 230, 30, 15, PILLOW_DK, rot=0.05)
    for i in range(4):
        cv.line((140 + i * 52, 622), (134 + i * 52, 688), 5, C('#87a6dc'))

    # far legs sticking up in the air, splayed in a lazy V, hooves flopped
    cv.line((452, 580), (438, 452), 42, BROWN)
    cv.line((438, 452), (384, 432), 36, BROWN)
    cv.rrect(338, 412, 48, 32, 13, INK, rot=-0.3)               # hoof
    cv.line((512, 574), (556, 456), 42, BROWN)
    cv.line((556, 456), (624, 480), 36, BROWN)
    cv.rrect(612, 460, 48, 32, 13, INK, rot=0.4)

    # tail
    cv.ellipse(648, 618, 34, 24, CREAM, rot=-0.6)

    # body
    cv.ellipse(420, 632, 238, 112, BROWN, rot=-0.06)
    cv.ellipse(430, 668, 190, 74, CREAM, rot=-0.05)             # belly
    cv.ellipse(300, 586, 90, 46, BROWN_LT, rot=-0.25)           # shoulder light
    # spots on the rump
    for x, y, r in ((560, 586, 13), (606, 620, 10), (528, 630, 9), (592, 566, 8)):
        cv.ellipse(x, y, r, r * 0.7, C('#e8cba6'))

    # near legs sprawled on the snow
    cv.line((300, 690), (206, 726), 42, BROWN)
    cv.rrect(158, 710, 52, 32, 13, INK, rot=0.12)
    cv.line((540, 692), (648, 724), 42, BROWN)                  # reaching to the clock
    cv.rrect(636, 706, 54, 32, 13, INK, rot=0.1)

    # blanket half kicked off, draped over the belly: deep teal, cream dots
    blanket = [(330, 640), (470, 612), (580, 656), (556, 736), (420, 756), (336, 722)]
    cv.polygon(blanket, C('#1f6f6b'))
    cv.polygon([(330, 640), (470, 612), (580, 656), (572, 684), (466, 644),
                (338, 668)], C('#2a8a84'))                      # folded-over top
    for x, y in ((382, 694), (438, 678), (496, 694), (410, 728), (472, 724),
                 (528, 722), (364, 724)):
        cv.circle(x, y, 9, BLANKET_2)
        cv.circle(x, y, 4, GOLD)
    cv.bezier((330, 640), (420, 606), (520, 620), (580, 656), 10, BLANKET_2)
    for i in range(7):                                          # fringe
        x = 366 + i * 30
        cv.line((x, 748), (x - 4, 772), 5, GOLD)

    # ---- half-on harness: strap round the middle, bells, loose end
    cv.line((392, 540), (452, 736), 30, RED)
    cv.line((392, 540), (452, 736), 10, RED_LT)
    for t in (0.16, 0.38, 0.60, 0.82):
        bell(cv, 392 + 60 * t, 540 + 196 * t, 13)
    # loose strap end curling in the snow, buckle undone and clearly visible
    cv.bezier((452, 730), (500, 786), (566, 792), (606, 766), 20, RED)
    cv.rrect(596, 744, 48, 38, 7, GOLD, rot=0.3)
    cv.rrect(607, 754, 27, 19, 4, SNOW, rot=0.3)
    # one rein unhitched: it sags from the harness and ends loose in the snow
    cv.bezier((424, 556), (544, 608), (622, 668), (650, 706), 9, RED_DK)
    cv.ring(654, 714, 12, 6, GOLD_DK)

    # ---- head resting on the pillow
    # antlers first (behind the head)
    for base, sgn in (((238, 528), 1), ((196, 540), -1)):
        bx, by = base
        cv.polyline([(bx, by), (bx + 26 * sgn, by - 74), (bx + 62 * sgn, by - 128)],
                    15, ANTLER)
        cv.line((bx + 14 * sgn, by - 44), (bx - 22 * sgn, by - 84), 11, ANTLER)
        cv.line((bx + 34 * sgn, by - 92), (bx + 6 * sgn, by - 140), 11, ANTLER)
        cv.line((bx + 52 * sgn, by - 116), (bx + 92 * sgn, by - 150), 10, ANTLER)
    # ear flopped over
    cv.ellipse(268, 566, 44, 20, BROWN_DK, rot=0.7)
    cv.ellipse(268, 566, 28, 11, C('#e8b7a0'), rot=0.7)
    # skull + muzzle
    cv.ellipse(232, 596, 96, 76, BROWN, rot=0.18)
    cv.ellipse(160, 632, 66, 46, CREAM, rot=0.25)
    cv.ellipse(206, 560, 52, 34, BROWN_LT, rot=0.2)
    # glowing red nose, with halo
    cv.circle(104, 618, 46, C('#ff5a5a', 70))
    cv.circle(104, 618, 30, C('#ff5a5a', 90))
    cv.circle(104, 618, 24, NOSE)
    cv.circle(95, 609, 8, C('#ffb3b3'))
    # closed eye: a contented downward curve, lashes
    cv.arc(222, 588, 26, 25, 160, 7, INK, ry=18)
    for dx in (-18, 0, 18):
        cv.line((222 + dx, 602), (222 + dx - 3, 614), 5, INK)
    # rosy cheek + sleepy open smile, tongue peeking out
    cv.circle(196, 636, 17, C('#f2a18c', 160))
    cv.arc(150, 648, 30, 15, 130, 6, BROWN_DK, ry=20)
    cv.ellipse(140, 672, 17, 11, C('#ef8fa8'), rot=0.35)
    cv.line((132, 666), (148, 676), 3, C('#d96b8c'))
    # Santa hat slipped down over one side of the head
    cv.polygon([(196, 540), (292, 520), (322, 452), (268, 436)], RED)
    cv.bezier((322, 452), (356, 470), (360, 512), (338, 540), 30, RED)
    cv.rrect(188, 524, 116, 30, 14, WHITE, rot=-0.16)
    cv.circle(340, 548, 19, WHITE)

    # ---- sleep bubbles drifting up from the nose (wordless: no letters)
    for x, y, r in ((150, 540, 17), (196, 478, 24), (258, 402, 33), (338, 312, 44)):
        cv.circle(x, y, r, BUBBLE)
        cv.arc(x, y, r, 0, 360, 3, C('#eaf3ff', 190))
        cv.arc(x, y, r * 0.72, 150, 245, 4, C('#ffffff', 200))   # glossy highlight
        # a tiny four-point star glinting inside each bubble
        sr = r * 0.34
        cv.polygon([(x, y - sr), (x + sr * 0.24, y - sr * 0.24), (x + sr, y),
                    (x + sr * 0.24, y + sr * 0.24), (x, y + sr),
                    (x - sr * 0.24, y + sr * 0.24), (x - sr, y),
                    (x - sr * 0.24, y - sr * 0.24)], C('#fff6d8', 230))

    # ---- alarm clock in the snow, ringing away, completely ignored
    cx, cy = 728, 786
    cv.ellipse(cx, cy + 62, 74, 16, SNOW_DEEP)
    for r in (78, 98):                                          # ringing arcs
        cv.arc(cx, cy, r, -140, -55, 6, C('#e8a13c'))
        cv.arc(cx, cy, r, -125, -40, 6, C('#e8a13c'))
    cv.line((cx - 34, cy + 44), (cx - 48, cy + 68), 9, INK)     # feet
    cv.line((cx + 34, cy + 44), (cx + 48, cy + 68), 9, INK)
    cv.ellipse(cx - 46, cy - 52, 24, 15, GOLD, rot=-0.6)        # bells
    cv.ellipse(cx + 46, cy - 52, 24, 15, GOLD, rot=0.6)
    cv.line((cx - 30, cy - 38), (cx - 44, cy - 52), 7, GOLD_DK)
    cv.line((cx + 30, cy - 38), (cx + 44, cy - 52), 7, GOLD_DK)
    cv.circle(cx, cy, 58, RED)
    cv.circle(cx, cy, 48, C('#fff8e6'))
    for a in range(0, 360, 30):                                 # hour dots
        t = math.radians(a)
        cv.circle(cx + 39 * math.cos(t), cy + 39 * math.sin(t), 3.5, INK)
    cv.line((cx, cy), (cx + 4, cy - 34), 7, INK)                # nearly midnight
    cv.line((cx, cy), (cx + 26, cy - 12), 6, INK)
    cv.circle(cx, cy, 6, RED)
    cv.rrect(cx - 13, cy - 76, 26, 14, 6, GOLD_DK)              # snooze button

    # ---- falling snow, soft foreground flakes
    for _ in range(130):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        cv.circle(x, y, rng.uniform(2, 5), C('#ffffff', rng.randint(90, 210)))


# ------------------------------------------------------------------- output
def downsample(cv):
    """Box-downsample the supersampled canvas to W x H RGB bytes."""
    out = bytearray(W * H * 3)
    px = cv.px
    for y in range(H):
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        orow = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = orow + 3 * x
            out[o]     = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) // 4
            out[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) // 4
            out[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) // 4
    return bytes(out)


OUT = 1024  # gate size: exactly 1024x1024, at most 1 MiB


def letterbox(rgb):
    """Scale the 1200x900 scene to 1024x768 and centre it on a 1024x1024
    canvas (sky above, snow below) so the gate size is met exactly."""
    sw, sh = OUT, OUT * H // W          # 1024 x 768
    oy = (OUT - sh) // 2                # 128
    out = bytearray(OUT * OUT * 3)
    sky = bytes(SKY_TOP[:3])
    snow = bytes(SNOW[:3])
    for y in range(OUT):
        row = sky if y < oy else snow
        out[y * OUT * 3:(y + 1) * OUT * 3] = row * OUT
    for y in range(sh):
        sy = y * H // sh
        orow = (oy + y) * OUT * 3
        srow = sy * W * 3
        for x in range(sw):
            sx = x * W // sw
            i = srow + sx * 3
            o = orow + x * 3
            out[o:o + 3] = rgb[i:i + 3]
    return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    raw = bytearray()
    stride = OUT * 3
    for y in range(OUT):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
           + chunk(b'IEND', b''))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


def main():
    cv = Canvas()
    draw(cv)
    rgb = letterbox(downsample(cv))
    here = os.path.dirname(os.path.abspath(__file__))
    targets = []
    env_dir = os.environ.get('MAKEFUN_OUTPUT_DIR')
    if env_dir:
        targets.append(os.path.join(env_dir, 'entry.png'))
    targets += ['/output/entry.png',
                os.path.join(os.getcwd(), 'entry.png'),
                os.path.join(here, 'entry.png')]
    written = []
    size = 0
    for path in targets:
        if path in written:
            continue
        try:
            size = write_png(path, rgb)
            written.append(path)
        except OSError:
            pass
    print(f'entry.png {OUT}x{OUT} {size} bytes -> {written[0]}')


if __name__ == '__main__':
    main()
