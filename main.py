#!/usr/bin/env python3
"""Loaf Achieved - a flour-dusted kitchen robot hoists its first sourdough.

Pure-stdlib procedural rasterizer: every shape is drawn into an RGB buffer
with signed-distance anti-aliasing, layered soft shading and seeded speckle,
then written as one deterministic 1024x1024 PNG.
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def lerp(c1, c2, t):
    return (c1[0] + (c2[0] - c1[0]) * t,
            c1[1] + (c2[1] - c1[1]) * t,
            c1[2] + (c2[2] - c1[2]) * t)


def shade(base, t):
    """t in [-1,1]: darken toward a warm shadow or lift toward cream light."""
    if t >= 0:
        return lerp(base, (255, 244, 214), t * 0.55)
    return lerp(base, (74, 38, 30), -t * 0.5)


def blend(x, y, col, a):
    if a <= 0.003 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    buf[i] = int(buf[i] * ia + col[0] * a)
    buf[i + 1] = int(buf[i + 1] * ia + col[1] * a)
    buf[i + 2] = int(buf[i + 2] * ia + col[2] * a)


def bbox(cx, cy, r):
    return (max(0, int(cx - r - 2)), max(0, int(cy - r - 2)),
            min(W - 1, int(cx + r + 2)), min(H - 1, int(cy + r + 2)))


def ellipse(cx, cy, rx, ry, col, a=1.0, rot=0.0, lit=0.0, flat=False):
    """Filled ellipse; lit>0 adds soft 3D shading from the upper left."""
    ca, sa = math.cos(rot), math.sin(rot)
    x0, y0, x1, y1 = bbox(cx, cy, max(rx, ry))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = u * u + v * v
            if d > 1.15:
                continue
            cov = clamp((1.0 - math.sqrt(d)) * min(rx, ry) + 0.5)
            if cov <= 0:
                continue
            c = col
            if lit and not flat:
                t = clamp((-v * 0.85 - u * 0.35) * lit, -1, 1)
                # gentle rim darkening so round forms read as volumes
                t -= clamp((math.sqrt(d) - 0.72) * 1.6, 0, 0.45) * lit
                c = shade(col, t)
            aa = a * cov
            if aa >= 0.999:
                i = (y * W + x) * 3
                buf[i] = int(c[0]); buf[i + 1] = int(c[1]); buf[i + 2] = int(c[2])
            elif aa > 0.003:
                i = (y * W + x) * 3
                ia = 1.0 - aa
                buf[i] = int(buf[i] * ia + c[0] * aa)
                buf[i + 1] = int(buf[i + 1] * ia + c[1] * aa)
                buf[i + 2] = int(buf[i + 2] * ia + c[2] * aa)


def rrect(cx, cy, w, h, r, col, a=1.0, rot=0.0, lit=0.0):
    ca, sa = math.cos(rot), math.sin(rot)
    x0, y0, x1, y1 = bbox(cx, cy, math.hypot(w, h) / 2)
    hw, hh = w / 2 - r, h / 2 - r
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = dx * ca + dy * sa
            v = -dx * sa + dy * ca
            qx, qy = abs(u) - hw, abs(v) - hh
            d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
            cov = clamp(0.5 - d)
            if cov <= 0:
                continue
            c = col
            if lit:
                t = clamp((-v / (h / 2) * 0.8 - u / (w / 2) * 0.25) * lit, -1, 1)
                c = shade(col, t)
            blend(x, y, c, a * cov)


def capsule(xa, ya, xb, yb, r, col, a=1.0, lit=0.0):
    vx, vy = xb - xa, yb - ya
    ln2 = vx * vx + vy * vy or 1.0
    x0, y0, x1, y1 = bbox((xa + xb) / 2, (ya + yb) / 2,
                          math.hypot(vx, vy) / 2 + r)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            t = clamp(((x - xa) * vx + (y - ya) * vy) / ln2)
            px, py = xa + vx * t, ya + vy * t
            d = math.hypot(x - px, y - py)
            cov = clamp(r - d + 0.5)
            if cov <= 0:
                continue
            c = col
            if lit:  # light from upper-left across the limb
                side = ((x - px) * -0.6 + (y - py) * -0.8) / r
                c = shade(col, clamp(side * lit, -1, 1))
            blend(x, y, c, a * cov)


def poly(pts, col, a=1.0):
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(H - 1, int(max(ys)) + 1)):
        nodes = []
        n = len(pts)
        for i in range(n):
            xa, ya = pts[i]
            xb, yb = pts[(i + 1) % n]
            if (ya <= y < yb) or (yb <= y < ya):
                nodes.append(xa + (y - ya) / (yb - ya) * (xb - xa))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(max(0, int(nodes[i])), min(W - 1, int(nodes[i + 1]) + 1)):
                blend(x, y, col, a)


def arc(cx, cy, rx, ry, a0, a1, width, col, a=1.0):
    """Thick elliptical arc (smiles, squints, steam) from stamped discs."""
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        ellipse(cx + rx * math.cos(t), cy + ry * math.sin(t),
                width, width, col, a, flat=True)


def speckle(rng, cx, cy, rx, ry, n, col, a, rmax=5.0, rot=0.0):
    ca, sa = math.cos(rot), math.sin(rot)
    for _ in range(n):
        ang = rng.uniform(0, math.tau)
        rr = math.sqrt(rng.random())
        u, v = math.cos(ang) * rr * rx, math.sin(ang) * rr * ry
        r = rng.uniform(1.2, rmax)
        ellipse(cx + u * ca - v * sa, cy + u * sa + v * ca, r, r * 0.75,
                col, a * rng.uniform(0.4, 1.0), flat=True)


def sparkle(cx, cy, r, col, a=0.9):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4 - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.22
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    poly(pts, col, a)


# ---------------------------------------------------------------- palette
CREAM = (250, 231, 196)
WALL_T, WALL_B = (252, 226, 183), (238, 183, 128)
WOOD, WOOD_D = (168, 104, 62), (122, 70, 40)
TEAL, TEAL_D = (72, 168, 158), (38, 110, 108)
MINT = (168, 222, 200)
APRON, APRON_D = (214, 84, 66), (168, 54, 48)
CRUST, CRUST_D = (216, 142, 66), (158, 92, 40)
CRUMB = (252, 226, 168)
FLOUR = (255, 252, 244)
FACE = (38, 48, 74)
GLOW = (255, 196, 84)
ORANGE = (240, 128, 52)


def background(rng):
    for y in range(H):
        t = y / H
        c = lerp(WALL_T, WALL_B, t)
        # warm vignette glow behind the hero
        row = bytes((int(c[0]), int(c[1]), int(c[2]))) * W
        buf[y * W * 3:(y + 1) * W * 3] = row
    for gr, ga in ((520, 0.13), (430, 0.13), (340, 0.13)):
        ellipse(512, 470, gr, gr, (255, 242, 204), ga, flat=True)

    # arched window, upper left, morning light
    rrect(185, 265, 250, 370, 110, (146, 92, 58), lit=0.25)
    rrect(185, 265, 218, 338, 96, (255, 214, 140), lit=0.4)
    ellipse(140, 185, 62, 62, (255, 244, 196), 0.95, flat=True)
    ellipse(140, 185, 95, 95, (255, 236, 170), 0.35, flat=True)
    capsule(185, 105, 185, 425, 9, (146, 92, 58))
    capsule(82, 268, 288, 268, 9, (146, 92, 58))
    # light shaft slanting across the room
    poly([(300, 150), (330, 430), (760, 760), (620, 820)], (255, 238, 190), 0.16)
    poly([(120, 430), (300, 430), (700, 860), (430, 880)], (255, 238, 190), 0.10)

    # shelf with jars, upper right (kept quiet)
    rrect(838, 252, 270, 22, 10, WOOD, lit=0.4)
    for jx, jh, jc in ((760, 74, (196, 120, 80)), (838, 96, (120, 168, 150)),
                       (916, 66, (222, 170, 96))):
        rrect(jx, 241 - jh / 2, 56, jh, 16, jc, lit=0.55)
        rrect(jx, 241 - jh - 4, 40, 16, 7, WOOD_D, lit=0.4)
        ellipse(jx - 12, 241 - jh / 2 - 8, 8, jh * 0.3, (255, 246, 220), 0.35, flat=True)
    # hanging utensils under the shelf
    for ux in (775, 838, 900):
        capsule(ux, 266, ux, 300, 4, (150, 105, 70))
        ellipse(ux, 318, 17, 22, (196, 150, 104), lit=0.5)

    # little stove with a round fire window, right side
    rrect(880, 706, 216, 318, 46, (146, 92, 64), lit=0.35)
    rrect(880, 556, 238, 30, 14, (104, 62, 44), lit=0.4)           # hob top
    capsule(880, 542, 880, 470, 17, (120, 76, 54), lit=0.4)         # flue
    ellipse(880, 712, 82, 82, (70, 40, 36), lit=0.25)               # door
    ellipse(880, 712, 66, 66, (52, 30, 34), lit=0.2)
    ellipse(880, 748, 52, 30, (246, 128, 48), 0.95, flat=True)      # coal glow
    for fx, fh in ((848, 52), (880, 74), (912, 48)):                # flame tongues
        poly([(fx - 17, 756), (fx, 756 - fh), (fx + 17, 756)],
             (255, 176, 72), 0.95)
        poly([(fx - 8, 756), (fx, 756 - fh * 0.55), (fx + 8, 756)],
             (255, 230, 150), 0.95)
    arc(880, 712, 74, 74, 0, math.tau, 7, (196, 140, 92))           # door rim
    ellipse(880, 606, 13, 13, (196, 140, 92), lit=0.5)              # knob
    for lx in (812, 948):
        rrect(lx, 872, 26, 34, 9, (104, 62, 44), lit=0.3)

    # tabletop the tiny robot stands on
    for y in range(862, H):
        t = (y - 862) / 162
        c = lerp((196, 132, 80), (128, 76, 44), t)
        buf[y * W * 3:(y + 1) * W * 3] = bytes(
            (int(c[0]), int(c[1]), int(c[2]))) * W
    ellipse(512, 866, 560, 26, (255, 214, 150), 0.35, flat=True)
    for px in (90, 300, 512, 724, 934):  # plank seams
        capsule(px, 880, px - 46, 1024, 3, (110, 64, 38), 0.55)
    speckle(rng, 512, 950, 500, 66, 130, (255, 220, 170), 0.10, 7)


def flour_sack(rng):
    """Tipped sack at lower left: the fight the robot clearly lost."""
    ellipse(190, 884, 150, 26, (90, 50, 34), 0.35, flat=True)      # shadow
    ellipse(268, 876, 128, 30, FLOUR, 0.95, lit=0.35)              # spill pile
    ellipse(300, 862, 78, 24, FLOUR, 0.95, lit=0.4)
    rrect(152, 792, 196, 200, 62, (222, 196, 152), rot=0.38, lit=0.55)
    ellipse(120, 856, 92, 52, (222, 196, 152), rot=0.38, lit=0.45)  # slumped base
    rrect(222, 714, 128, 52, 24, (202, 170, 122), rot=0.38, lit=0.45)  # folded cuff
    for dx, dy, rr in ((-22, 2, 20), (2, -4, 24), (24, 4, 16)):    # flour inside
        ellipse(238 + dx, 726 + dy, rr, rr * 0.55, FLOUR, 0.95,
                rot=0.38, flat=True)
    arc(150, 800, 62, 62, 0.5, 2.4, 7, (186, 152, 104), 0.8)       # sack crease
    # stitched patch with a wheat stalk (no words, just the picture)
    rrect(138, 800, 84, 84, 16, (238, 216, 176), rot=0.38, lit=0.35)
    capsule(150, 838, 128, 772, 5, (176, 128, 66))
    for wy in (786, 804, 822):
        capsule(140 - (wy - 786) * 0.3, wy, 116 - (wy - 786) * 0.3, wy - 16,
                5, (196, 148, 76))
        capsule(140 - (wy - 786) * 0.3, wy, 162 - (wy - 786) * 0.3, wy - 16,
                5, (196, 148, 76))
    speckle(rng, 268, 868, 130, 30, 90, FLOUR, 0.8, 6)
    # floury footprints trailing toward the robot
    for fx, fy, fr in ((372, 906, 0.4), (420, 930, -0.3), (356, 942, 0.2)):
        ellipse(fx, fy, 20, 11, FLOUR, 0.55, rot=fr, flat=True)
        ellipse(fx + 16, fy - 8, 8, 6, FLOUR, 0.55, flat=True)


def robot(rng):
    # contact shadow + feet
    ellipse(512, 908, 238, 34, (84, 44, 30), 0.42, flat=True)
    ellipse(512, 902, 180, 26, (84, 44, 30), 0.35, flat=True)
    for fx in (438, 586):
        capsule(fx, 838, fx, 878, 25, TEAL_D, lit=0.5)
        rrect(fx + (14 if fx > 512 else -14), 892, 112, 44, 20, ORANGE, lit=0.6)
        ellipse(fx + (34 if fx > 512 else -34), 880, 26, 10,
                (255, 220, 170), 0.5, flat=True)
        speckle(rng, fx, 888, 44, 14, 14, FLOUR, 0.75, 4)

    # arms first (behind body at shoulder, reaching up to the board)
    # left arm fairly straight, right arm straining lower under the sag
    for (sx, sy, ex, ey, hx, hy) in ((376, 662, 258, 552, 252, 392),
                                      (648, 662, 772, 574, 782, 452)):
        capsule(sx, sy, ex, ey, 35, TEAL_D, lit=0.55)
        capsule(ex, ey, hx, hy, 30, TEAL, lit=0.6)
        ellipse(ex, ey, 30, 30, ORANGE, lit=0.6)                    # elbow joint
        ellipse(ex - 8, ey - 10, 10, 10, (255, 226, 180), 0.6, flat=True)
        ellipse(sx, sy, 44, 44, TEAL, lit=0.6)                      # shoulder
        speckle(rng, (ex + hx) / 2, (ey + hy) / 2, 24, 62, 18, FLOUR, 0.7, 4)

    # body: round teal barrel
    ellipse(512, 738, 168, 152, TEAL, lit=0.75)
    ellipse(512, 738, 168, 152, TEAL_D, 0.0)
    # apron: coral, so the white flour on it pops
    poly([(428, 648), (596, 648), (640, 862), (384, 862)], APRON)
    ellipse(512, 856, 128, 26, APRON, lit=0.3)
    rrect(512, 700, 176, 128, 34, APRON, lit=0.55)
    capsule(448, 656, 470, 612, 13, APRON_D)                        # straps
    capsule(576, 656, 554, 612, 13, APRON_D)
    capsule(404, 742, 352, 716, 11, APRON_D)                        # bow tails
    capsule(620, 742, 672, 716, 11, APRON_D)
    ellipse(512, 742, 118, 12, APRON_D, 0.65, flat=True)            # waistband
    rrect(512, 798, 104, 74, 18, APRON_D, lit=0.35)                 # pocket
    rrect(512, 792, 104, 60, 16, (232, 112, 92), lit=0.45)
    ellipse(512, 782, 20, 16, (255, 214, 120), lit=0.5)             # pocket button
    # flour battle damage on the apron: irregular smear clusters, not ovals
    for cx, cy in ((452, 712), (578, 826), (512, 672)):
        for dx, dy, rr, aa in ((-34, 6, 26, 0.92), (-8, -8, 34, 0.96),
                               (22, 4, 28, 0.94), (40, 14, 16, 0.88),
                               (2, 16, 24, 0.93), (-22, -16, 15, 0.9)):
            ellipse(cx + dx, cy + dy, rr * 0.85, rr * 0.42, FLOUR, aa,
                    rot=dx * 0.01, flat=True)
    for hx, hy in ((468, 806), (562, 700)):                         # handprints
        ellipse(hx, hy, 17, 20, FLOUR, 0.9, flat=True)
        for fi in range(4):
            capsule(hx - 14 + fi * 9, hy - 14, hx - 17 + fi * 11, hy - 34,
                    4.5, FLOUR, 0.9)
    speckle(rng, 512, 760, 120, 110, 240, FLOUR, 0.75, 5)

    # neck + head: big mint dome so flour dusting reads white on it
    rrect(512, 618, 92, 54, 20, TEAL_D, lit=0.5)
    ellipse(334, 540, 30, 50, TEAL_D, lit=0.65)                     # ear caps
    ellipse(690, 540, 30, 50, TEAL_D, lit=0.65)
    ellipse(334, 540, 15, 28, ORANGE, lit=0.55)
    ellipse(690, 540, 15, 28, ORANGE, lit=0.55)
    rrect(512, 528, 372, 300, 128, MINT, lit=0.8)
    # antenna with a flour puff on top
    capsule(512, 386, 512, 338, 10, TEAL_D, lit=0.5)
    ellipse(512, 326, 26, 26, GLOW, lit=0.7)
    ellipse(504, 318, 9, 9, (255, 248, 220), 0.9, flat=True)
    speckle(rng, 512, 322, 30, 22, 22, FLOUR, 0.9, 5)

    # face plate
    rrect(512, 545, 296, 212, 92, FACE, lit=0.55)
    ellipse(512, 478, 120, 34, (120, 150, 200), 0.28, flat=True)   # glass sheen
    # hopeful wide eye (left) with starry highlight
    ellipse(448, 528, 40, 52, GLOW, lit=0.35)
    ellipse(448, 536, 24, 34, (255, 224, 140), flat=True)
    ellipse(436, 512, 11, 14, (255, 252, 240), flat=True)
    ellipse(460, 548, 6, 8, (255, 252, 240), 0.9, flat=True)
    # proud squinting eye (right): a happy squeezed arc, glowing
    arc(584, 532, 42, 30, math.pi * 1.08, math.pi * 1.92, 13, GLOW)
    arc(584, 532, 42, 30, math.pi * 1.15, math.pi * 1.85, 6, (255, 232, 160))
    # raised brows: earnest effort
    arc(448, 482, 40, 22, math.pi * 1.2, math.pi * 1.76, 8, (255, 176, 92))
    arc(584, 478, 40, 22, math.pi * 1.24, math.pi * 1.8, 8, (255, 176, 92))
    # small open grin, tongue of effort
    arc(516, 580, 46, 38, math.pi * 0.12, math.pi * 0.88, 11, (255, 224, 160))
    ellipse(516, 612, 26, 15, (240, 120, 110), lit=0.4)
    # rosy cheeks
    ellipse(402, 592, 30, 19, (248, 140, 130), 0.75, flat=True)
    ellipse(628, 592, 30, 19, (248, 140, 130), 0.75, flat=True)
    # flour dusted over head and face: cap of white + smudge + speckle
    ellipse(438, 408, 118, 44, FLOUR, 0.92, rot=-0.18, flat=True)
    ellipse(610, 420, 84, 34, FLOUR, 0.85, rot=0.22, flat=True)
    for cx, cy in ((656, 556), (374, 596)):                        # cheek smudges
        for dx, dy, rr in ((0, 0, 19), (-11, 13, 13), (9, -11, 10)):
            ellipse(cx + dx, cy + dy, rr, rr * 0.8, FLOUR, 0.82, flat=True)
    speckle(rng, 512, 452, 185, 78, 170, FLOUR, 0.8, 5)
    speckle(rng, 512, 560, 150, 100, 26, FLOUR, 0.4, 3.5)


def loaf(rng):
    tilt = 0.16  # board + loaf lean right, about to slide
    # soft shadow the loaf casts on the robot's head
    ellipse(512, 392, 240, 28, (70, 90, 80), 0.26, flat=True)
    # wooden board, tilted, ends clear of the head so the grip reads
    rrect(512, 400, 680, 42, 20, (140, 88, 50), rot=tilt, lit=0.35)
    rrect(512, 392, 680, 36, 17, (214, 160, 100), rot=tilt, lit=0.55)
    for off in (-120, 0, 120):
        capsule(512 + off - 250, 392 + off * tilt - 40,
                512 + off + 250, 392 + off * tilt + 40, 3, (176, 124, 74), 0.5)
    ellipse(186, 340, 28, 16, (140, 88, 50), rot=tilt, lit=0.4)     # board knob end
    ellipse(838, 446, 28, 16, (140, 88, 50), rot=tilt, lit=0.4)

    # the loaf: a round boule, high proud dome left, sagging flop right;
    # it sits ON the board, so its belly ends where the board begins
    ellipse(498, 266, 254, 142, CRUST_D, rot=tilt, lit=0.5)         # dark base
    ellipse(484, 248, 254, 146, CRUST, rot=tilt, lit=0.85)          # main body
    ellipse(388, 204, 176, 136, CRUST, rot=0.08, lit=0.9)           # tall left dome
    ellipse(688, 300, 130, 98, CRUST, rot=0.35, lit=0.8)            # sagging right
    capsule(762, 344, 782, 428, 49, CRUST, lit=0.75)                # droop over edge
    ellipse(784, 434, 55, 42, CRUST, lit=0.8)                       # droop fold
    arc(784, 416, 39, 25, math.pi * 0.15, math.pi * 0.85, 7,
        CRUST_D, 0.75)                                              # fold crease
    ellipse(766, 450, 25, 14, (244, 196, 128), 0.8, flat=True)      # soft underside
    # baked gradient: darker crust low, golden crown high
    ellipse(416, 164, 160, 54, (242, 184, 98), 0.7, rot=0.06, flat=True)
    ellipse(496, 350, 232, 34, CRUST_D, 0.5, rot=tilt, flat=True)
    # curved score across the crown in two strokes, plus a wonky second
    for a0, a1 in ((1.22, 1.46), (1.52, 1.74)):
        arc(452, 284, 188, 120, math.pi * a0, math.pi * a1, 13, CRUST_D, 0.85)
        arc(452, 280, 188, 120, math.pi * a0, math.pi * a1, 9, CRUMB)
        arc(452, 278, 188, 120, math.pi * (a0 + 0.04), math.pi * (a1 - 0.04),
            4, (255, 242, 200))
    capsule(618, 250, 700, 296, 12, CRUST_D, 0.8)
    capsule(618, 244, 700, 290, 10, CRUMB, lit=0.4)
    # flour dusting on the crust + baked speckle
    ellipse(430, 150, 130, 30, FLOUR, 0.38, rot=0.05, flat=True)
    ellipse(604, 228, 92, 28, FLOUR, 0.32, rot=0.2, flat=True)
    speckle(rng, 484, 254, 248, 104, 260, FLOUR, 0.55, 5, rot=tilt)
    speckle(rng, 484, 284, 256, 108, 200, (140, 84, 38), 0.35, 4, rot=tilt)
    speckle(rng, 484, 214, 228, 74, 120, (255, 214, 140), 0.5, 4, rot=tilt)

    # steam curls + pride sparkles
    for cx, cy, ph in ((356, 62, 0.0), (548, 44, 2.1), (712, 84, 4.0)):
        for i in range(22):
            t = i / 21
            x = cx + math.sin(ph + t * 5.2) * 22 * (1 - t * 0.4)
            y = cy + 44 - t * 72
            r = 7 + t * 15
            ellipse(x, y, r, r * 0.8, (255, 250, 238), 0.16 * (1 - t * 0.55),
                    flat=True)
    for sx, sy, sr in ((196, 210, 26), (838, 268, 30), (760, 128, 20),
                       (268, 96, 18)):
        sparkle(sx, sy, sr, (255, 196, 84), 0.9)
        sparkle(sx, sy, sr * 0.45, (255, 240, 196), 0.95)

    # mitten hands gripping the board from below, fingers curled over it
    for hx, hy in ((252, 386), (782, 458)):
        ellipse(hx, hy + 16, 44, 36, MINT, lit=0.65)
        for fi in range(3):
            capsule(hx - 22 + fi * 22, hy + 4, hx - 23 + fi * 23, hy - 17,
                    13, MINT, lit=0.55)
        ellipse(hx - 12, hy + 4, 13, 10, (255, 250, 238), 0.55, flat=True)
        speckle(rng, hx, hy + 10, 36, 28, 18, FLOUR, 0.85, 4)


def atmosphere(rng):
    # drifting flour motes in the light
    for _ in range(150):
        x = rng.uniform(60, 964)
        y = rng.uniform(60, 880)
        r = rng.uniform(1.5, 4.5)
        ellipse(x, y, r, r, FLOUR, rng.uniform(0.12, 0.4), flat=True)
    # flour puffs kicked up around the feet
    for cx, cy, cr in ((330, 884, 40), (700, 890, 46), (392, 856, 26),
                       (648, 850, 28)):
        for i in range(7):
            ellipse(cx + rng.uniform(-cr, cr) * 0.8, cy + rng.uniform(-12, 10),
                    cr * rng.uniform(0.35, 0.6), cr * 0.32, FLOUR, 0.35,
                    flat=True)
    # (no vignette pass: the warm wall gradient already centres the eye)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    rng = random.Random(20261214)
    background(rng)
    flour_sack(rng)
    robot(rng)
    loaf(rng)
    atmosphere(rng)
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
