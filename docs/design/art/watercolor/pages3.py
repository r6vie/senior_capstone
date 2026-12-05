"""Watercolour title pages for the covers that had none (Josef, 2026-12-05: "the elaborate and detailed book screens").
Same principles as pages.py and pages2.py: the same place or idea as the cover, opened up into a much richer scene;
570 x 684 world units at 2 px; the text corner (x 0-470, y 0-350) left as paper, the art climbing on the right. Same
abstraction as the covers: big wet patches, simple silhouettes, no fine lines, no specks.

python3 pages3.py [prairie|umbrellas|cranes|bloom|tulip ...] -> out/page-<name>.png and out/page-<name>-sm.png"""
import math
import sys
import numpy as np
sys.path.insert(0, ".")
import pages                                     # configures paint for the page size before anything else loads
from pages import (Paper, blur, smooth, ramp_x, ramp_y, ridge, band, y_at, bleed, sky, blob, cottage, H, W, S, Xw,
                   Yw)
from paint import warped
from abstract import (ULTRA, CERUL, PAYNE, SIENNA, RAW, ROSE, SAP, OLIVE, UMBER, TERRA, VIOLET, APRICOT, SAGE, TEAL,
                      CYPRESS, MAUVE, LEMON)
from abstract2 import INDIGO, BLUSH, PINK, GOLDEN, TURQ, SLATE, CORAL
from covers import spline
from still import PLUM, MUSTARD, RUST, COBALT


def prairie():
    """Weather the Season, wider: a storm building over open prairie. A great supercell towers up the right side, its
    anvil spreading high, its belly violet and Payne's grey, veils of rain hanging from it onto the far fields; under
    its edge, low on the left, the evening light breaks gold along the horizon. A farmstead sits in that light: a
    rust barn, a round silo, a windbreak of dark trees; a far grain elevator and a line of poles. The prairie runs
    toward us in long bands of gold, ochre and sage; a straight road runs out to the horizon, its puddles holding the
    gold; a stock pond on the right holds the storm."""
    p = Paper(seed=701)
    rng = np.random.default_rng(702)
    hz = 500
    fade = bleed(300, 440, 200)
    sky(p, [SLATE, PAYNE, VIOLET, GOLDEN], [(0, 500, 1.0, 0.3, 1.2), (100, 480, 1.0, 0.1, 0.7),
                                           (360, 500, 0.0, 1.0, 0.5), (440, 500, 0.0, 1.0, 1.0)], fade)
    # the light breaking low on the left, under the storm's edge
    gold = p.soften(p.poly([(-20, 456), (330, 468), (330, hz + 2), (-20, hz + 2)]), 14) * fade
    p.lift(gold, 0.55)
    p.wash(gold, GOLDEN, 1.2, rim=0)
    p.wash(p.soften(p.ellipse(120, 490, 140, 16), 12) * fade, APRICOT, 0.5, rim=0)
    # the supercell: a tower of patches on the right, flat anvil spreading at the top, dark belly, gold rim low left
    cell = np.zeros((H, W), np.float32)
    for cx, cy, rx, ry in [(500, 430, 110, 40), (536, 370, 64, 56), (548, 300, 52, 54), (540, 244, 46, 40),
                           (548, 196, 80, 18), (600, 190, 60, 18), (410, 448, 90, 26), (330, 462, 70, 16),
                           (570, 250, 34, 50), (480, 392, 40, 34), (584, 330, 30, 60), (510, 206, 36, 12)]:
        cell = np.maximum(cell, p.rough(p.ellipse(cx, cy, rx, ry), ry * 0.25, max(6, rx * 0.4), fine=0.6))
    cell = p.soften(cell, 2.0)
    p.loose(cell, [SLATE, VIOLET, MAUVE, SLATE, VIOLET], 0.6, n=20, rough=0.8, patch=0.26, ground=0.6)
    p.wash(cell * ramp_y(360, 470, 0.0, 1.0), PAYNE, 0.4, rim=0, flow=0.6, blotch=0.3)      # the dark belly
    p.wash(cell * p.soften(p.ellipse(560, 190, 90, 20), 8), LEMON, 0.25, rim=0)            # the anvil lit from above
    rimg = cell * (1 - p.soften(p.rough(p.ellipse(520, 330, 120, 140), 8, 30), 14))
    p.wash(rimg * ramp_x(340, 520, 1.0, 0.0), GOLDEN, 0.55, rim=0)                         # its lit left edge
    # rain veils: soft slanting curtains from the belly down to the far fields
    for x0, w, d in [(360, 80, 0.6), (470, 90, 0.7)]:
        veil = p.soften(p.rough(p.poly([(x0, 440), (x0 + w, 440), (x0 + w - 26, hz + 8), (x0 - 26, hz + 8)]), 4, 20),
                        12)
        p.wash(veil * ramp_y(440, hz + 8, 1.0, 0.6), SLATE, d, rim=0.3, flow=0.7, blotch=0.3)
        p.wash(veil * ramp_y(440, hz + 8, 0.6, 0.2), VIOLET, d * 0.4, rim=0)
    # the far edge: a line of trees and a grain elevator in the gold, poles stepping off to the left
    far = p.rough(p.poly(band(ridge(-20, 600, hz, [(2, 80, 0.3), (1.5, 31, 1.0)]), hz + 8)), 0.5, 8, fine=0.3)
    p.wash(far, VIOLET, 0.6, rim=0.8)
    for i, x in enumerate([130, 172, 210, 244]):
        h = 18 - i * 2.5
        p.wash(p.soften(p.rough(p.stroke([(x, hz + 2), (x, hz + 2 - h)], 2.0, taper=False), 0.2, 2), 0.4), VIOLET,
               0.5, rim=0.6)
    # the prairie: long bands toward us, gold and ochre in the light, sage and olive where the storm shades them
    land = p.rough(p.poly([(-20, hz + 4), (600, hz + 6), (600, 704), (-20, 704)]), 1.0, 30, fine=0.4)
    p.wash(land, GOLDEN, 0.45, rim=0.6, flow=0.5)
    # big overlapping fields, each a wet patch of its own, wider and taller toward us
    for cx, cy, rx, ry, col, d in [(90, 516, 120, 10, GOLDEN, 0.6), (330, 520, 120, 9, RAW, 0.55),
                                   (520, 524, 90, 10, OLIVE, 0.5), (60, 552, 110, 20, OLIVE, 0.5),
                                   (200, 560, 90, 16, APRICOT, 0.55), (420, 556, 130, 18, SAGE, 0.5),
                                   (110, 610, 150, 30, GOLDEN, 0.65), (380, 640, 140, 34, RAW, 0.55),
                                   (560, 620, 90, 30, SIENNA, 0.45), (240, 600, 60, 22, LEMON, 0.4)]:
        m = p.rough(p.ellipse(cx, cy, rx, ry), ry * 0.4, rx * 0.35, fine=0.5) * land
        p.wash(m, col, d, rim=1.2, rimw=1.4, flow=0.6, blotch=0.3)
    # a long furrow wash running in toward the farmstead
    fur = p.soften(p.stroke([(-20, 640), (90, 590), (190, 548), (230, 532)], 14, taper=True), 4)
    p.wash(fur * land, SIENNA, 0.45, rim=0.6, flow=0.6)
    p.wash(p.soften(p.poly([(330, hz), (600, hz), (600, 704), (420, 704)]), 30) * ramp_y(hz, 704, 0.9, 0.3), VIOLET,
           0.35, rim=0, flow=0.6)                                                          # the storm's shadow on the land
    # the farmstead in the light: windbreak, barn, silo
    for x, r in [(300, 10), (316, 12), (332, 9), (350, 11), (40, 9), (24, 11)]:
        blob(p, x, 504 - r * 0.3, r, [SAGE, VIOLET], 0.45, flat=0.7)               # far shelterbelts, paler
    for x, r in [(104, 16), (124, 20), (146, 17), (166, 21), (186, 15), (138, 12), (204, 12)]:
        blob(p, x, 518 - r * 0.3, r, [CYPRESS, PAYNE], 0.85, flat=0.75)
    silo = p.rough(np.maximum(p.poly([(194, 544), (194, 474), (222, 474), (222, 544)]), p.ellipse(208, 474, 14, 9)),
                   0.5, 3, fine=0.3)
    p.lift(silo, 0.8)
    p.wash(silo, SLATE, 0.6, rim=1.0, flow=0.5)
    p.wash(silo * ramp_x(194, 222, 0.0, 1.0), VIOLET, 0.9, rim=0)
    p.wash(silo * ramp_x(194, 206, 1.0, 0.0), GOLDEN, 0.5, rim=0)
    cottage(p, 226, 548, 46, 28, 52, [SIENNA, TERRA, UMBER], [PAYNE, INDIGO], window=GOLDEN, ground=1.0, k=1.6)
    # the road: a pale straight band running out to the horizon, its puddles holding the gold
    left = spline([(268, 550), (256, 594), (234, 644), (198, 704)], 20)
    right = spline([(284, 550), (306, 594), (340, 644), (390, 704)], 20)
    road = p.soften(p.rough(p.poly(left + right[::-1]), 1.6, 14, fine=0.4), 1.8)
    p.lift(road, 0.5)
    p.loose(road, [APRICOT, GOLDEN, RAW], 0.6, n=5, rough=0.6, patch=0.5, ground=0.7)
    p.wash(p.soften(p.stroke(spline([(274, 548), (266, 600), (250, 650), (226, 704)], 12), 7, taper=False), 3)
           * road, UMBER, 0.65, rim=0.8, flow=0.6)                                                   # the worn rut
    # the stock pond on the right, holding the storm
    pond = p.soften(p.rough(p.ellipse(480, 592, 84, 16), 5, 24, fine=0.5), 3)
    p.lift(pond, 0.3)
    p.wash(p.soften(p.rough(p.ellipse(470, 596, 110, 26), 6, 30), 4) * (1 - pond), OLIVE, 0.5, rim=1.0, flow=0.6)
    p.loose(pond, [SLATE, VIOLET, CERUL], 0.55, n=5, rough=0.6, patch=0.5, ground=0.7)
    p.wash(p.soften(p.ellipse(440, 586, 22, 4), 2) * pond, GOLDEN, 0.6, rim=0)
    p.wash(pond * ramp_x(400, 470, 1.0, 0.0), ULTRA, 0.5, rim=1.2, flow=0.5)
    # the near grass: big dark wet patches anchoring the bottom
    near = p.soften(p.rough(p.poly([(-20, 630), (80, 640), (170, 664), (200, 704), (-20, 704)]), 5, 24, fine=0.5), 2)
    p.wash(near, OLIVE, 0.8, rim=1.3, rimw=1.4, flow=0.6, blotch=0.4)
    p.wash(near * ramp_y(630, 704, 0.0, 1.0), CYPRESS, 0.5, rim=0, flow=0.6)
    near2 = p.rough(p.poly([(400, 704), (440, 660), (600, 640), (600, 704)]), 4, 20, fine=0.5)
    p.loose(near2, [OLIVE, VIOLET, SAP], 0.5, n=5, rough=0.9, patch=0.4, ground=0.7)
    p.finish()
    return p


def slide(m, dx, dy):
    """A mask moved along the light, without wrapping round the page's edges."""
    out = np.zeros_like(m)
    dx, dy = int(dx * S), int(dy * S)
    h, w = m.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = m[max(-dy, 0):h - max(dy, 0),
                                                                  max(-dx, 0):w - max(dx, 0)]
    return out


def umbrella(p, cx, cy, r, col, dark, rot, n=8, shadow=1.0):
    """An open umbrella from straight above: a ring of panels lit on the upper left, shaded lower right, its shadow
    thrown down-right onto the wet paving."""
    lx, ly = -0.7071, -0.7071
    tips = [(cx + r * math.cos(rot + k * 2 * math.pi / n), cy + r * math.sin(rot + k * 2 * math.pi / n))
            for k in range(n)]
    panels = []
    for k in range(n):
        a = rot + (k + 0.5) * 2 * math.pi / n
        mid = (cx + 0.86 * r * math.cos(a), cy + 0.86 * r * math.sin(a))
        m = p.rough(p.poly([(cx, cy), tips[k], mid, tips[(k + 1) % n]]), 0.3 + r * 0.008, 6, fine=0.3)
        panels.append((m, math.cos(a) * lx + math.sin(a) * ly))
    um = np.clip(np.maximum.reduce([m for m, _ in panels]), 0, 1)
    sh = p.soften(slide(um, r * 0.18, r * 0.14), 2 + r * 0.05) * (1 - um)
    p.wash(sh * shadow, PAYNE, 0.9, rim=0.3, flow=0.5)
    p.lift(um, 0.9)
    for i, (m, lit_) in enumerate(panels):
        p.wash(m, col, 0.95 + 0.12 * (i % 2), rim=0.9, flow=0.6, blotch=0.4)
        p.wash(m, dark, max(0.0, 0.5 - 0.6 * lit_), rim=0.5, flow=0.5)
        if lit_ > 0.4:
            p.lift(m * p.soften(p.ellipse(cx + lx * r * 0.45, cy + ly * r * 0.45, r * 0.35, r * 0.35), r * 0.2), 0.3)
    p.wash(p.rough(p.ellipse(cx, cy, r * 0.06 + 0.8, r * 0.06 + 0.8), 0.2, 2), UMBER, 1.4, rim=0.4)
    return um


def umbrellas():
    """Under One Roof, wider: a rainy square seen from straight above. Wet slate paving bleeds in from the right and
    below, its big flagstones in loose glazes; a broad zebra crossing slants across the lower left in pale lifted
    bands; a plane tree's crown, a huge soft green cloud, fills the upper right; a cafe's striped awning edges in at
    the bottom right. Under it all a crowd of open umbrellas drifts across the square in one loose stream, mustard,
    teal, plum, coral and ink, the big ones near, the small ones far; puddles hold their colours."""
    p = Paper(seed=711)
    rng = np.random.default_rng(712)
    fade = bleed(250, 400, 220)
    sky(p, [SLATE, CERUL, PAYNE], [(0, 684, 0.8, 1.0, 0.8), (0, 684, 0.6, 0.3, 0.35), (300, 684, 0.0, 1.0, 0.55)],
        fade)
    # the flagstones: big uneven glazes, the joints left as slightly paler paving between them
    for _ in range(12):                      # a few big soft glazes, no small stones
        x, y = rng.uniform(-10, 600), rng.uniform(360, 700)
        st = p.soften(p.rough(p.ellipse(x, y, rng.uniform(70, 120), rng.uniform(30, 50)), 8, 30, fine=0.4), 3)
        p.wash(st * fade, str(rng.choice([SLATE, PAYNE, CERUL, VIOLET])), rng.uniform(0.1, 0.18), rim=0.8, flow=0.5,
               blotch=0.2)
    # warmer wet patches in the paving, grey-ochre where the light catches it
    for cx, cy, rx, ry, col in [(130, 400, 120, 34, RAW), (360, 470, 110, 30, UMBER), (300, 380, 90, 24, MAUVE)]:
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), 8, 30, fine=0.4), 3)
        p.wash(m * fade, col, 0.22, rim=1.2, rimw=1.4, flow=0.6, blotch=0.3)
    # the zebra crossing: pale bands lifted across the lower left, sheared with the street
    for k in range(5):
        x0 = 6 + k * 42
        band_ = p.soften(p.rough(p.poly([(x0, 700), (x0 + 26, 700), (x0 + 126, 470), (x0 + 100, 470)]), 1.6, 12,
                                 fine=0.3), 1.6)
        p.lift(band_ * fade * ramp_y(470, 520, 0.0, 1.0), 0.75)
        p.wash(band_ * fade * ramp_y(470, 520, 0.0, 1.0), CERUL, 0.15, rim=1.4, rimw=1.2)
    # the plane tree, from above: one huge soft crown on the upper right, darker at its heart, its shadow below
    crown = np.zeros((H, W), np.float32)
    for cx, cy, rx, ry in [(536, 226, 62, 58), (510, 176, 40, 36), (560, 150, 34, 34), (520, 296, 50, 36),
                           (494, 246, 26, 30), (566, 296, 34, 34), (580, 216, 26, 40)]:
        crown = np.maximum(crown, p.rough(p.ellipse(cx, cy, rx, ry), ry * 0.3, max(6, rx * 0.4), fine=0.6))
    crown = p.soften(crown, 1.5)
    p.wash(p.soften(slide(crown, 14, 12), 6) * (1 - crown) * fade, PAYNE, 0.6, rim=0, flow=0.5)
    p.loose(crown, [SAGE, SAP, OLIVE, SAGE, LEMON], 0.85, n=18, rough=0.8, patch=0.28, ground=0.6)
    p.wash(crown * p.soften(p.ellipse(546, 236, 36, 36), 16), CYPRESS, 0.9, rim=0)
    # the cafe awning, its stripes running in from the bottom right edge
    # two cafe tables beside it, round tops seen from above with their shadows
    for cx, cy in [(496, 546), (552, 516)]:
        tb = p.rough(p.ellipse(cx, cy, 19, 19), 1.0, 6, fine=0.3)
        p.wash(p.soften(slide(tb, 5, 4), 3) * (1 - tb), PAYNE, 0.7, rim=0)
        p.lift(tb, 0.7)
        p.wash(tb, SIENNA, 0.8, rim=1.2, flow=0.6, blotch=0.3)
        p.wash(tb * ramp_x(cx - 19, cx + 19, 0.0, 1.0), UMBER, 0.6, rim=0)
    aw = p.rough(p.poly([(420, 610), (600, 566), (600, 704), (452, 704)]), 1.0, 10, fine=0.3)
    p.wash(p.soften(slide(aw, -8, -6), 4) * (1 - aw), PAYNE, 0.6, rim=0)
    p.lift(aw, 0.85)
    for k in range(6):
        if k % 2 == 0:
            st = p.poly([(420 + k * 28, 614 - k * 7), (448 + k * 28, 607 - k * 7), (480 + k * 28, 704),
                         (452 + k * 28, 704)]) * aw
            p.wash(p.rough(st, 0.6, 6, fine=0.3), SAP, 1.0, rim=0.9, flow=0.6, blotch=0.3)
            p.wash(p.rough(st, 0.6, 6, fine=0.3), CYPRESS, 0.3, rim=0)
    p.wash(aw * ramp_y(580, 704, 0.0, 0.6), PAYNE, 0.35, rim=0)
    # puddles: pale lifted pools holding the colours of the umbrellas above them
    for cx, cy, rx, ry, col in [(330, 560, 40, 14, MUSTARD), (170, 560, 46, 12, TEAL), (420, 430, 30, 10, PLUM),
                                (90, 470, 40, 10, CORAL), (250, 440, 34, 9, INDIGO)]:
        pud = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), ry * 0.4, rx * 0.4, fine=0.4), 1.2)
        p.lift(pud, 0.6)
        p.wash(pud, CERUL, 0.3, rim=1.0)
        p.wash(pud * p.soften(p.ellipse(cx - rx * 0.3, cy, rx * 0.4, ry * 0.5), 3), col, 0.6, rim=0)
    # the crowd: one loose stream of umbrellas crossing the square, near ones big, far ones small
    for cx, cy, r, col, dark, rot in [
            (500, 400, 30, TEAL, CYPRESS, 0.3), (440, 470, 36, CORAL, TERRA, 0.1), (530, 470, 26, INDIGO, PAYNE, 0.5),
            (372, 520, 54, MUSTARD, SIENNA, 0.2), (290, 600, 52, TEAL, CYPRESS, -0.1),
            (384, 624, 38, INDIGO, PAYNE, 0.4), (214, 664, 48, PLUM, INDIGO, 0.2), (330, 680, 34, CORAL, TERRA, 0.7),
            (560, 380, 20, MUSTARD, SIENNA, 0.1),
            # a second, looser stream from the lower left up across the crossing
            (60, 520, 22, CORAL, TERRA, 0.4), (120, 490, 18, TEAL, CYPRESS, 0.2), (170, 520, 24, INDIGO, PAYNE, 0.1),
            (230, 480, 20, MUSTARD, SIENNA, 0.5), (210, 560, 30, CORAL, TERRA, -0.2), (300, 470, 22, PLUM, INDIGO, 0.3),
            (350, 430, 18, TEAL, CYPRESS, 0.6), (130, 600, 34, INDIGO, PAYNE, 0.3), (410, 380, 16, CORAL, TERRA, 0.2),
            (460, 360, 18, PLUM, INDIGO, 0.5),
            (80, 664, 60, TEAL, CYPRESS, 0.15)]:                                         # the big near one
        umbrella(p, cx, cy, r, col, dark, rot)
    p.finish()
    return p


def facet_peak(p, apex, left, right, lit, shade, d=0.8, fade=None):
    """A mountain folded from paper: two flat facets meeting at the ridge that runs down from the apex; the left one
    lit, the right in shade, each its own wet glaze with a pooled rim, so the fold is where the two washes meet."""
    ax, ay = apex
    foot = (ax + (right[0] - ax) * 0.3 + (left[0] - ax) * 0.1, max(left[1], right[1]))
    h = max(left[1], right[1]) - ay
    # uneven shoulders: the left flank breaks once and spreads out low; the right carries a lower second summit
    sl = (ax + (left[0] - ax) * 0.42, ay + h * 0.3)
    sr1 = (ax + (right[0] - ax) * 0.3, ay + h * 0.32)
    sr2 = (ax + (right[0] - ax) * 0.5, ay + h * 0.22)
    sr3 = (ax + (right[0] - ax) * 0.72, ay + h * 0.55)
    lfoot = (left[0] - (right[0] - left[0]) * 0.15, left[1] + 2)
    rfoot = (right[0] + (right[0] - left[0]) * 0.15, right[1] + 2)
    lm = p.rough(p.poly([apex, sl, lfoot, foot]), 0.8, 10, fine=0.3)
    rm = p.rough(p.poly([apex, foot, rfoot, sr3, sr2, sr1]), 0.8, 10, fine=0.3)
    f = 1.0 if fade is None else fade
    p.wash(lm * f, lit, d, rim=1.2, rimw=1.3, flow=0.5, blotch=0.2)
    p.wash(rm * f, shade, d * 1.05, rim=1.2, rimw=1.3, flow=0.5, blotch=0.2)
    return np.maximum(lm, rm)


def crane(p, x, y, s, col, dark, flip=1, rot=0.0, down=False):
    """A paper crane facing right (flip -1 faces left), turned by rot; its wings raised, or beating down."""
    c, sn = math.cos(rot), math.sin(rot)

    def P(pts, r=0.9):
        q = [(flip * u * s, v * s) for u, v in pts]
        return p.rough(p.poly([(x + u * c - v * sn, y + u * sn + v * c) for u, v in q]), min(r, 0.25 + s * 0.4), 5,
                       fine=0.5)
    wy = 1 if down else -1
    body = P([(-14, 0), (0, -6), (14, 0), (0, 7)])
    neck = P([(6, -2), (32, -16), (34, -13), (10, 3)])
    head = P([(31, -17), (40, -10), (33, -12)])
    tail = P([(-6, -2), (-34, -14), (-33, -10), (-10, 3)])
    near = P([(-12, wy * 3), (-8, wy * (34 if down else 40)), (12, wy * 3)])
    far = P([(-4, wy * 2), (-22, wy * (22 if down else 30)), (6, wy * 2)])
    allm = np.clip(np.maximum.reduce([body, neck, head, tail, near, far]), 0, 1)
    p.lift(allm, 0.9)
    p.wash(allm, col, 1.0, rim=1.0, flow=0.6, blotch=0.5)
    p.wash(np.maximum(far, body * (Yw > y)), dark, 0.9, rim=0.8, flow=0.5)
    p.wash(near * ramp_x(x - 12 * s, x + 12 * s, 0.0, 1.0) * (flip > 0) +
           near * ramp_x(x + 12 * s, x - 12 * s, 0.0, 1.0) * (flip < 0), dark, 0.5, rim=0)
    return allm


def cranes():
    """A Thousand Folds, wider: paper cranes flying out over a valley folded from paper at sunrise. The sky an apricot
    and rose wash bleeding into the page, a pale sun low on the right; ranges of mountains made of flat folded facets,
    lit rose on their left faces and violet on their right, paler and bluer as they recede, the nearest climbing high
    on the right; bands of morning mist lying between them; a river folding back and forth down the valley toward us,
    holding the sky; near hills of sage and teal facets. Through it all a flock of cranes: one big and close on the
    upper right, a handful in mid-flight, a long string of small ones going away over the ranges."""
    p = Paper(seed=721)
    rng = np.random.default_rng(722)
    fade = bleed(290, 430, 230)
    sky(p, [APRICOT, ROSE, LEMON, CERUL], [(0, 520, 1.0, 0.4, 0.9), (200, 520, 0.0, 1.0, 0.5),
                                           (380, 520, 0.0, 1.0, 0.5), (0, 300, 0.6, 0.0, 0.3)], fade)
    sun = p.soften(p.rough(p.ellipse(300, 412, 34, 34), 1.2, 10), 2)
    p.lift(p.soften(p.ellipse(300, 412, 90, 60), 34) * fade, 0.4)
    p.lift(sun * fade, 0.7)
    p.wash(sun * fade, GOLDEN, 0.8, rim=1.4, rimw=1.3, flow=0.5)
    p.wash(sun * fade * ramp_y(380, 446, 0.0, 1.0), APRICOT, 0.5, rim=0)
    # the ranges, far to near: paler and bluer far off, the near ones deeper, the highest on the right
    ranges = [
        (0.35, [(60, 452, -20, 486, 150, 486), (230, 430, 150, 486, 320, 486), (380, 380, 300, 486, 470, 486),
                (560, 328, 470, 486, 640, 486)], [BLUSH, LEMON]),
        (0.5, [(40, 470, 0, 504, 110, 504), (150, 452, 70, 504, 240, 504), (280, 446, 200, 504, 360, 504),
               (400, 400, 320, 504, 480, 504), (520, 360, 440, 504, 600, 504)], [BLUSH, CERUL]),
        (0.65, [(-10, 500, -60, 540, 70, 540), (110, 486, 30, 540, 200, 540), (250, 478, 160, 540, 330, 540),
                (470, 390, 360, 540, 580, 540), (570, 330, 500, 540, 640, 540)], [ROSE, VIOLET]),
        (0.8, [(60, 516, -30, 572, 160, 572), (210, 506, 120, 572, 300, 572), (540, 420, 420, 580, 640, 580)],
         [APRICOT, MAUVE]),
    ]
    for k, (d, peaks, (lit, shade)) in enumerate(ranges):
        for ax, ay, lx, ly, rx, ry in peaks:
            facet_peak(p, (ax, ay), (lx, ly), (rx, ry), lit, shade, d, fade=np.clip(fade * 1.6, 0, 1))
        # mist lying along the foot of each range
        my = [486, 504, 540, 576][k]
        mist = p.soften(p.rough(p.poly([(-20, my - 18), (600, my - 24), (600, my + 8), (-20, my + 10)]), 6, 50), 9)
        p.lift(mist, 0.75)
        p.wash(mist, LEMON, 0.18, rim=0.5, rimw=2)
    # the valley floor and the river folding toward us
    vf = p.soften(p.rough(p.poly(band(ridge(-20, 600, 582, [(6, 140, 0.3), (3, 47, 1.1)]))), 4, 30, fine=0.4), 4)
    p.lift(p.soften(p.rough(p.poly([(-20, 568), (600, 566), (600, 590), (-20, 594)]), 6, 50), 8), 0.6)
    p.loose(vf, [SAGE, LEMON, SAP], 0.5, n=6, rough=0.8, patch=0.4, ground=0.7)
    river = spline([(400, 582), (420, 596), (330, 618), (210, 646), (236, 690), (250, 730)], 30)
    rv = np.maximum.reduce([p.stroke(river[i:i + 2], 14 + 40 * (river[i][1] - 580) / 124, taper=False)
                            for i in range(len(river) - 1)])
    rv = p.soften(p.rough(rv, 2, 16, fine=0.4), 1.5) * vf
    p.lift(rv, 0.8)
    p.wash(rv, APRICOT, 0.5, rim=1.4, rimw=1.3, flow=0.5)
    p.wash(rv * ramp_y(590, 704, 0.0, 1.0), CERUL, 0.6, rim=0.8, flow=0.5)
    # the near hills: folded facets of sage and teal at both corners
    for apex, left, right, lit, shade in [((90, 612), (-40, 704), (220, 704), SAGE, TEAL),
                                          ((500, 590), (380, 704), (640, 704), SAP, CYPRESS)]:
        facet_peak(p, apex, left, right, lit, shade, 0.85)
    # the dark anchors: deep facet masses in both bottom corners
    for apex, left, right, lit, shade in [((20, 640), (-80, 720), (150, 720), OLIVE, CYPRESS),
                                          ((560, 630), (450, 710), (660, 710), OLIVE, UMBER)]:
        facet_peak(p, apex, left, right, lit, shade, 1.0)
    # the flock: a long string of small ones going away over the ranges, a handful mid-flight, one big and close
    for i in range(9):
        t = i / 8
        x, y = 350 + 130 * t + rng.uniform(-8, 8), 420 - 56 * t + rng.uniform(-6, 6)
        crane(p, x, y, 0.29 - 0.12 * t, str(rng.choice([RUST, COBALT, TEAL, PLUM])), INDIGO, 1, -0.2,
              bool(i % 2))
    for x, y, s, col, dark, fl, rot, dn in [(170, 420, 0.85, GOLDEN, SIENNA, 1, -0.1, True),
                                            (260, 400, 0.8, PINK, PLUM, 1, 0.1, False),
                                            (420, 372, 1.05, COBALT, INDIGO, 1, -0.25, True),
                                            (520, 230, 1.5, TURQ, TEAL, -1, -0.1, False)]:
        crane(p, x, y, s, col, dark, fl, rot, dn)
    p.finish()
    return p


def lobe(cx, cy, a, r0, r1, w, k=28):
    """A petal: a rounded oval running outward from radius r0 to r1 along angle a, w wide."""
    mr, hr = (r0 + r1) / 2, (r1 - r0) / 2
    c, s_ = math.cos(a), math.sin(a)
    pts = []
    for t in np.linspace(0, 2 * math.pi, k, endpoint=False):
        u, v = mr + hr * math.cos(t), w * math.sin(t) * (0.75 + 0.25 * math.cos(t))
        pts.append((cx + u * c - v * s_, cy + u * s_ + v * c))
    return pts


def peony(p, rng, cx, cy, R, cols, heart=True, d=1.0):
    """A peony from above: rings of petals, outer ones big and pale, deepening ring by ring to the heart."""
    k = R / 138
    rings = [(22, 138, 40, cols[0], 0.55, 8), (16, 112, 34, cols[0], 0.6, 8), (12, 88, 28, cols[1], 0.6, 7),
             (8, 64, 21, cols[1], 0.75, 7), (4, 42, 15, cols[2], 0.85, 6), (1, 24, 9, cols[3], 0.8, 5)]
    petals = []
    for j, (r0, r1, w, col, dd, n) in enumerate(rings):
        off = rng.uniform(0, 2 * math.pi)
        for i in range(n):
            a = off + i * 2 * math.pi / n + rng.uniform(-0.15, 0.15)
            m = p.soften(p.rough(p.poly(lobe(cx, cy, a, r0 * k, r1 * k * rng.uniform(0.9, 1.08),
                                             w * k * rng.uniform(0.85, 1.1))), (1.4 + 0.3 * (5 - j)) * max(0.5, k),
                                 12 * max(0.5, k), fine=0.4), 0.6 * max(0.6, k))
            petals.append((m, col, dd, r1))
    # clear the paper under the flower to exactly its own outline, so it sits clean on the leaves with no halo
    p.lift(np.clip(np.maximum.reduce([m for m, *_ in petals]), 0, 1), 0.85)
    for m, col, dd, r1 in petals:
        p.wash(m, col, dd * d, rim=1.0, rimw=1.3, flow=0.6, blotch=0.4)
        p.wash(m * np.clip(1 - np.hypot(Xw - cx, Yw - cy) / (r1 * k * 0.9), 0, 1), cols[3], 0.25 * d, rim=0)
    if heart:
        deep = p.soften(p.rough(p.ellipse(cx, cy, 30 * k, 26 * k), 3 * k, 14 * k, fine=0.4), 3 * k)
        p.wash(deep, cols[3], 0.5 * d, rim=0.6, flow=0.6, blotch=0.4)
        h = p.soften(p.rough(p.ellipse(cx, cy, 10 * k, 9 * k), 1.4 * k, 5 * k), 1.0 * k)
        p.lift(h, 0.6)
        p.wash(h, GOLDEN, 1.0, rim=0.8, flow=0.6, blotch=0.4)
        p.wash(h * ramp_x(cx - 6 * k, cx + 6 * k, 0.0, 1.0), MUSTARD, 0.6, rim=0)


def bloom():
    """Coming into Bloom, wider: the whole peony bed seen from above in early summer. A carpet of big leaves in sage,
    sap and olive spreads up the right side and along the bottom, bleeding out into the paper toward the text; in it
    the peonies at every stage: the great open one low on the right, deeper than on the cover; a cream one and a
    coral one half open beside it; others further off, smaller; tight buds on the leaves' edges, one just splitting
    to show pink; a curving path of pale flagstones running in from the lower left with fallen petals on it."""
    p = Paper(seed=731)
    rng = np.random.default_rng(732)
    fade = bleed(280, 420, 240)
    sky(p, [SAGE, LEMON, BLUSH], [(0, 684, 0.6, 1.0, 0.5), (0, 684, 0.6, 0.0, 0.25), (250, 684, 0.0, 0.7, 0.3)], fade)
    # the leaves: a carpet of big lobes, darker toward the bottom, out of the text corner
    bed = np.clip(fade * 1.5, 0, 1)
    carpet = p.soften(p.rough(np.clip(bed * 1.3 - 0.25, 0, 1), 8, 40, fine=0.4), 4)
    p.loose(carpet, [SAGE, SAP, OLIVE, SAGE], 0.55, n=14, rough=0.9, patch=0.3, ground=0.7)
    for _ in range(170):
        x, y = rng.uniform(-20, 600), rng.uniform(320, 704)
        if x < 470 and y < 400 + rng.uniform(0, 40):
            continue
        a = rng.uniform(0, 2 * math.pi)
        L, w = rng.uniform(55, 100), rng.uniform(20, 34)
        lf = p.soften(p.rough(p.poly(lobe(x, y, a, 0, L, w)), 2, 12, fine=0.4), 1.0)
        col = str(rng.choice([SAGE, SAP, OLIVE, SAP, TEAL]))
        p.wash(lf * np.clip(fade * 1.4, 0, 1), col, rng.uniform(0.45, 0.75), rim=1.0, rimw=1.3, flow=0.6, blotch=0.4)
    p.wash(np.clip(fade * 1.4, 0, 1) * ramp_y(450, 704, 0.0, 1.0), CYPRESS, 0.35, rim=0, flow=0.6, blotch=0.3)
    # the path: pale flagstones curving in from the lower left, petals fallen on them
    for cx, cy, rx, ry in [(34, 688, 56, 27), (106, 660, 46, 22), (172, 642, 40, 19), (234, 626, 33, 16),
                           (288, 612, 27, 13)]:
        st = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), ry * 0.3, rx * 0.4, fine=0.4), 1.0)
        p.lift(st, 0.75)
        p.wash(st, APRICOT, 0.35, rim=1.6, rimw=1.3, flow=0.5)
        p.wash(st, RAW, 0.35, rim=0.8, flow=0.5)
        p.wash(st * ramp_x(cx - rx, cx + rx, 0.0, 1.0), UMBER, 0.3, rim=0)
        p.wash(p.soften(st, 3) * (1 - st), SAP, 0.4, rim=0)                         # the bed creeping over its edge
        p.wash(st * ramp_x(cx - rx, cx + rx, 0.0, 1.0), SLATE, 0.3, rim=0)
    for x, y, a_ in [(80, 420, 0.4), (180, 440, 2.6), (40, 500, 1.2), (250, 400, 3.8)]:   # lighter young leaves
        lf = p.soften(p.rough(p.poly(lobe(x, y, a_, 0, 70, 26)), 2, 12, fine=0.4), 1.0)
        p.wash(lf, LEMON, 0.6, rim=1.2, rimw=1.3, flow=0.6, blotch=0.3)
        p.wash(lf, SAGE, 0.3, rim=0)
    # the peonies: far small ones first, then the near ones, the great one last
    # leaves and a bloom filling the upper right
    for x, y, a_, L, w in [(500, 230, 2.4, 80, 28), (540, 280, 1.2, 90, 30), (480, 300, 3.4, 70, 26),
                           (556, 232, 4.4, 70, 24)]:
        lf = p.soften(p.rough(p.poly(lobe(x, y, a_, 0, L, w)), 2, 12, fine=0.4), 1.0)
        p.wash(lf, SAP, 0.7, rim=1.2, rimw=1.3, flow=0.6, blotch=0.3)
    for cx, cy, R, cols in [(520, 250, 46, [BLUSH, PINK, ROSE, PLUM]), (470, 380, 22, [LEMON, BLUSH, APRICOT, ROSE]),
                            (370, 470, 34, [PINK, ROSE, PLUM, PLUM]), (240, 530, 18, [BLUSH, BLUSH, PINK, ROSE]),
                            (548, 346, 28, [CORAL, APRICOT, CORAL, ROSE])]:
        peony(p, rng, cx, cy, R, cols)
    for x, y, a_ in [(372, 430, 1.0), (580, 300, 2.2), (226, 506, 0.3)]:          # leaves tucked over the far ones
        lf = p.soften(p.rough(p.poly(lobe(x, y, a_, 0, 46, 16)), 1.6, 10, fine=0.4), 1.0)
        p.wash(lf, SAP, 0.6, rim=1.2, flow=0.6, blotch=0.3)
    peony(p, rng, 330, 600, 62, [GOLDEN, LEMON, APRICOT, CORAL], d=1.1)             # the cream one
    peony(p, rng, 514, 456, 56, [CORAL, APRICOT, CORAL, ROSE])              # the coral one, half open
    peony(p, rng, 450, 596, 140, [BLUSH, PINK, ROSE, PLUM], d=1.1)          # the great one
    # buds on the leaves' edges, one splitting to show pink
    for x, y, r, split in [(430, 410, 12, False), (350, 500, 14, True), (270, 566, 13, True), (500, 330, 14, False),
                           (580, 560, 13, True), (560, 420, 12, False)]:
        bud = p.soften(p.rough(p.ellipse(x, y, r, r * 1.05), 1.0, 6), 0.8)
        p.lift(bud, 0.6)
        p.wash(bud, SAP, 0.8, rim=1.4, rimw=1.3, flow=0.6)
        p.wash(bud * ramp_x(x - r, x + r, 0.0, 1.0), CYPRESS, 0.35, rim=0)
        if split:
            p.wash(bud * p.soften(p.ellipse(x - r * 0.2, y - r * 0.3, r * 0.6, r * 0.5), r * 0.3), PINK, 0.9, rim=0.6)
    p.finish()
    return p


def tulip():
    """Late Bloomer, wider: a tulip farm in spring, side-on. A pale washed sky of turquoise and blush with soft long
    clouds; far off, a line of poplars and a low farmhouse with a barn by a canal; the fields running to the
    horizon in long converging bands of colour, coral, gold, rose, plum, with green rows between; the canal holding
    the sky; close in front on the right, tall tulips climbing the page, one great open coral cup among gold and rose
    ones, and beside them one bud still tightly closed, the late one."""
    p = Paper(seed=741)
    rng = np.random.default_rng(742)
    hz = 470
    fade = bleed(280, 420, 240)
    sky(p, [TURQ, SAGE, BLUSH, APRICOT], [(0, 470, 0.9, 0.3, 0.5), (200, 470, 0.0, 0.8, 0.25),
                                         (300, 470, 0.0, 1.0, 0.35), (400, 470, 0.0, 1.0, 0.3)], fade)
    for cx, cy, rx, ry, col, d in [(520, 260, 90, 10, BLUSH, 0.35), (300, 380, 140, 8, BLUSH, 0.3),
                                   (480, 340, 100, 9, CERUL, 0.2)]:
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), 3, 30, fine=0.4), 3) * fade
        p.wash(m, col, d, rim=0.6, rimw=1.4, flow=0.6, blotch=0.3)
    # the far edge: poplars, a farmhouse and barn
    for x, h in [(20, 40), (36, 52), (52, 44), (300, 48), (316, 60), (332, 50), (348, 42)]:
        pm = p.soften(p.rough(p.ellipse(x, hz - h / 2, 7, h / 2), 1.0, 6, fine=0.4), 0.8)
        p.wash(pm, SAP, 0.6, rim=1.0, flow=0.5)
        p.wash(pm * ramp_x(x - 7, x + 7, 0.0, 1.0), CYPRESS, 0.5, rim=0)
    p.wash(p.soften(p.rough(p.poly(band(ridge(-20, 600, hz, [(2, 90, 0.2)]), hz + 6)), 0.6, 10), 0.8), SAGE, 0.6,
           rim=0.8)
    cottage(p, 90, hz + 2, 22, 13, 30, [APRICOT, RAW], [UMBER, SIENNA], window=GOLDEN, ground=1.0)
    cottage(p, 150, hz + 2, 30, 16, 40, [SLATE, CERUL], [PAYNE, INDIGO], ground=1.0)
    # the fields: long bands converging on a point on the horizon, colour and green rows alternating
    vx = 240
    cols = [CORAL, SAP, GOLDEN, SAP, PINK, OLIVE, PLUM, SAP, APRICOT, SAP, CORAL, SAGE, GOLDEN]
    widths = np.array([1.4, 0.6, 1.1, 0.5, 1.6, 0.7, 1.0, 0.5, 1.3, 0.6, 1.5, 0.6, 1.2])
    edges = -700 + np.concatenate([[0], np.cumsum(widths)]) / widths.sum() * 2000
    land = p.rough(p.poly([(-20, hz + 4), (600, hz + 4), (600, 704), (-20, 704)]), 0.6, 20, fine=0.3)
    for k, col in enumerate(cols):
        x0, x1 = edges[k], edges[k + 1]
        m = p.rough(p.poly([(vx, hz + 3), (vx + 1, hz + 3), (x1, 704), (x0, 704)]), 3, 20, fine=0.4) * land
        m = p.soften(m, 2.4)
        d = 0.75 if col not in (SAP, OLIVE, SAGE) else 0.55
        p.wash(m, col, d, rim=1.4, rimw=1.3, flow=0.4, blotch=0.06)
    p.wash(land * ramp_y(hz, 560, 0.6, 0.0), LEMON, 0.25, rim=0)                         # the haze far off
    # the far fields as solid ground: a few big wet patches along the horizon
    for cx, cy, rx, ry, col, d in [(120, 476, 160, 9, RAW, 0.4), (360, 474, 150, 8, SAGE, 0.45),
                                   (520, 478, 110, 10, APRICOT, 0.35)]:
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), 3, 30, fine=0.4), 2) * land
        p.wash(m, col, d, rim=1.2, rimw=1.3, flow=0.5, blotch=0.1)
    # the right-hand strips given weight, leading to the great tulip
    for cx, cy, rx, ry, col in [(380, 520, 110, 20, VIOLET), (500, 540, 90, 22, SIENNA)]:
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), 4, 30, fine=0.4), 3) * land
        p.wash(m, col, 0.4, rim=1.2, rimw=1.3, flow=0.5, blotch=0.1)
    # the canal along the left side, holding the sky
    bank = p.soften(p.rough(p.poly([(-20, 600), (60, 560), (200, hz + 6), (226, hz + 6), (80, 590), (-20, 650)]), 3,
                            16), 1.6)
    p.wash(bank, CYPRESS, 0.7, rim=1.2, flow=0.6, blotch=0.3)                    # the canal's near bank, deep
    canal = p.soften(p.rough(p.poly([(-20, 500), (200, hz + 6), (226, hz + 6), (-20, 600)]), 2, 14), 1.4)
    p.lift(canal, 0.8)
    p.wash(canal, TURQ, 0.6, rim=1.4, rimw=1.3, flow=0.5)
    p.wash(canal * ramp_y(hz, 600, 0.0, 1.0), CERUL, 0.4, rim=0)
    p.wash(canal * p.soften(p.ellipse(70, 530, 60, 10), 6), BLUSH, 0.5, rim=0)              # the sky in it

    def flower(bx, by, size, tilt, cs, dens):
        for k, (da, r1, w, col, d) in enumerate([(-0.42, 1.0, 0.34, cs[0], dens[0]), (0.42, 1.0, 0.34, cs[0], dens[0]),
                                                (0.0, 1.06, 0.36, cs[1], dens[1]),
                                                (-0.26, 0.96, 0.33, cs[2], dens[2]),
                                                (0.26, 0.98, 0.33, cs[2], dens[2])]):
            a = -math.pi / 2 + tilt + da
            m = p.soften(p.rough(p.poly(lobe(bx, by, a, -size * 0.06, size * r1, size * w)), 1.0 + size * 0.01, 10,
                                 fine=0.4), 0.7)
            if k == 0:
                p.lift(p.soften(p.ellipse(bx, by - size * 0.5, size * 0.4, size * 0.45), size * 0.08), 0.6)
            p.wash(m, col, d, rim=1.0, rimw=1.3, flow=0.6, blotch=0.4)
            if k >= 3:
                tip = (bx + size * 0.8 * math.cos(a), by + size * 0.8 * math.sin(a))
                p.lift(m * p.soften(p.ellipse(tip[0], tip[1], size * 0.22, size * 0.22), size * 0.12), 0.35)

    def stem(pts, w, d=0.8):
        m = p.soften(p.rough(p.stroke(spline(pts, 12), w, taper=False), 1.2, 10), 1.6)
        p.wash(m, SAP, d, rim=0.9, flow=0.6, blotch=0.3)
        p.wash(m * ramp_x(min(x for x, _ in pts) - 6, max(x for x, _ in pts) + 6, 0.0, 1.0), CYPRESS, 0.35, rim=0)

    def leaf(base, tip, bulge, d=0.75):
        (x0, y0), (x1, y1) = base, tip
        nx, ny = -(y1 - y0), x1 - x0
        nl = math.hypot(nx, ny)
        m1 = (x0 + (x1 - x0) * 0.4 + nx / nl * bulge, y0 + (y1 - y0) * 0.4 + ny / nl * bulge)
        m2 = (x0 + (x1 - x0) * 0.45 - nx / nl * bulge * 0.25, y0 + (y1 - y0) * 0.45 - ny / nl * bulge * 0.25)
        m = p.soften(p.rough(p.poly(spline([base, m1, tip], 12) + spline([tip, m2, base], 12)[1:]), 1.6, 14,
                             fine=0.4), 1.2)
        p.wash(m, SAP, d, rim=1.0, rimw=1.3, flow=0.6, blotch=0.4)
        p.wash(m * p.soften(p.stroke([base, m2, tip], bulge * 0.5, taper=True), bulge * 0.3), CYPRESS, 0.35, rim=0)

    # the close tulips on the right: back ones first, then the great one and the closed bud beside it
    for bx, by, sz, tilt, cs, ds, base in [
            (300, 560, 48, -0.1, [GOLDEN, GOLDEN, LEMON], [0.7, 0.8, 0.6], (296, 710)),
            (370, 470, 50, 0.08, [PINK, ROSE, BLUSH], [0.7, 0.8, 0.6], (360, 710)),
            (590, 360, 56, 0.12, [GOLDEN, APRICOT, LEMON], [0.7, 0.85, 0.6], (580, 720))]:
        stem([base, ((base[0] + bx) / 2, (base[1] + by) / 2), (bx, by)], 13, 0.75)
        flower(bx, by, sz, tilt, cs, ds)
    # the deep green under the close flowers, so the cups have something dark to stand against
    for cx, cy, rx, ry, col, d in [(380, 660, 100, 50, CYPRESS, 0.8), (520, 620, 90, 60, SAP, 0.75),
                                   (450, 700, 140, 40, CYPRESS, 0.7), (560, 690, 60, 40, PAYNE, 0.5),
                                   (320, 700, 60, 30, OLIVE, 0.7)]:
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), ry * 0.25, rx * 0.4, fine=0.4), 1.2)
        p.wash(m, col, d, rim=1.5, rimw=1.4, flow=0.5, blotch=0.1)
    for bx, by, sz, cs in [(300, 446, 46, [PINK, ROSE, BLUSH]), (412, 504, 53, [GOLDEN, MUSTARD, LEMON])]:
        stem([(bx - 4, 720), (bx - 2, (720 + by) / 2), (bx, by)], 13, 0.8)
        flower(bx, by, sz, 0.05, cs, [0.75, 0.85, 0.6])
    # a mass of broad leaves at the bottom right, overlapping
    for base, tip, bulge, d in [((300, 720), (250, 600), 26, 0.6), ((350, 720), (330, 560), 32, 0.7),
                                ((400, 720), (360, 500), 40, 0.75), ((450, 720), (420, 540), 36, 0.7),
                                ((490, 720), (580, 520), 40, 0.7), ((540, 720), (600, 600), 28, 0.65),
                                ((420, 720), (500, 590), 30, 0.8), ((330, 720), (420, 640), 24, 0.75)]:
        leaf(base, tip, bulge, d + 0.15)
    stem([(500, 720), (504, 580), (508, 470), (510, 446)], 15)
    flower(510, 446, 112, 0.04, [CORAL, CORAL, APRICOT], [0.85, 0.85, 0.75])
    pool = p.soften(p.rough(p.ellipse(512, 394, 20, 26), 3, 12, fine=0.3), 6)
    p.wash(pool, SIENNA, 0.45, rim=0.8, flow=0.7, blotch=0.3)
    # the late one: a closed bud on its own stem, leaning in from the right edge
    stem([(596, 720), (588, 520), (572, 390), (562, 350)], 16, 0.85)
    bud = p.soften(p.rough(p.poly(lobe(562, 354, -math.pi / 2 - 0.3, -4, 70, 19)), 1.2, 10), 1.0)
    p.lift(bud, 0.75)
    p.wash(bud, SAGE, 0.9, rim=1.4, rimw=1.3, flow=0.6, blotch=0.3)
    p.wash(bud * ramp_x(520, 580, 0.0, 1.0), SAP, 0.5, rim=0)
    p.wash(bud * p.soften(p.ellipse(542, 296, 12, 22), 9), CORAL, 0.9, rim=0.6)        # colour just showing
    p.finish()
    return p


SCENES = {"prairie": prairie, "umbrellas": umbrellas, "cranes": cranes, "bloom": bloom, "tulip": tulip}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/page-{name}.png")
        p.save(f"out/page-{name}-sm.png", (285, 342))
