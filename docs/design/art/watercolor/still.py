"""Watercolour covers, a new theme: still lifes (Josef, 2026-12-05: "5 more new designs, this time in a new theme other
than environments ... 5 new directions in the same watercolor style"). Everyday objects a person's work lives
among, each one painted as a few big wet patches with pooled rims and a simple silhouette, on a wall wash painted to
the top; the title's ink comes from the paint (ink.py). The title area (world x 18-200, y 20-175) stays calm wall;
left of x ~200 nothing rises above y ~180. Light comes from the left; shadows fall right.

python3 still.py [umbrellas|window|books|cello|cranes ...] -> out/<name>-xl.png and out/<name>-sm.png"""
import math
import sys
import numpy as np
sys.path.insert(0, ".")
from paint import Paper, ramp_y, ramp_x, blur, S, W, H
from abstract import (ULTRA, CERUL, PAYNE, SIENNA, RAW, ROSE, SAP, OLIVE, UMBER, TERRA, VIOLET, APRICOT, SAGE, TEAL,
                      CYPRESS, MAUVE, LEMON, Xw, Yw, sky)
from abstract2 import INDIGO, BLUSH, PINK, TURQ, SLATE, GOLDEN

PLUM = "#8E5C7E"
MUSTARD = "#D9B25A"
COBALT = "#4F6FB0"
CREAMW = "#F4E9D6"
RUST = "#B0603E"


def wall(p, cols, stops):
    """The wall behind the objects: wet-in-wet, painted to the top."""
    sky(p, cols, stops)


def table(p, top, cols, d=0.8, edge=None, front=0.45):
    """A table top or floor from y top down, in loose patches, darker toward us."""
    m = p.rough(p.poly([(-20, top), (260, top - 1), (260, 360), (-20, 360)]), 0.4, 14, fine=0.2)
    p.loose(m, cols, d, n=6, rough=0.8, patch=0.4, ground=0.75)
    p.wash(m * ramp_y(top, 344, 0.0, 1.0), edge or UMBER, front, rim=0, flow=0.5)
    return m


def slide(m, dx, dy):
    """A mask moved along the light, without wrapping round the page's edges."""
    out = np.zeros_like(m)
    dx, dy = int(dx * S), int(dy * S)
    h, w = m.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = m[max(-dy, 0):h - max(dy, 0),
                                                                  max(-dx, 0):w - max(dx, 0)]
    return out


def shadow(p, mask, dx, dy, col=VIOLET, d=0.8, soft=1.5, ground=None):
    """A cast shadow: the object's mask slid right along the light, softened, laid on the ground only."""
    sh = p.soften(slide(mask, dx, dy), soft)
    if ground is not None:
        sh = sh * ground
    p.wash(sh * (1 - mask), col, d, rim=0.4, flow=0.5)


def lit(p, m, cx, cy, rx, ry, amt=0.45):
    """Light on a rounded form: paper lifted on its upper left."""
    p.lift(m * p.soften(p.ellipse(cx, cy, rx, ry), max(rx, ry) * 0.5), amt)


def umbrellas():
    """Under one roof: three open umbrellas seen from straight above on wet slate paving, cropped by the page's
    right and bottom edges; each a ring of panels, lit on the upper left and shaded lower right, their shadows
    thrown right."""
    p = Paper(seed=351)
    wall(p, [SLATE, CERUL, PAYNE], [(0, 344, 0.8, 1.0, 0.7), (0, 344, 1.0, 0.4, 0.35), (150, 344, 0.0, 1.0, 0.45)])
    ground = np.ones((H, W), np.float32)
    # the paving, one plane seen from above, darkening wet-in-wet toward the umbrellas with no edge to read as a horizon
    p.wash(ground, PAYNE, 0.6, rim=0, flow=0.5, blotch=0.3, vary=ramp_y(120, 344, 0.0, 1.0))
    lx, ly = -0.7071, -0.7071                                  # toward the light, upper left

    def umbrella(cx, cy, r, col, dark, rot, n=8):
        tips = [(cx + r * math.cos(rot + k * 2 * math.pi / n), cy + r * math.sin(rot + k * 2 * math.pi / n))
                for k in range(n)]
        panels = []
        for k in range(n):
            a = rot + (k + 0.5) * 2 * math.pi / n
            mid = (cx + 0.86 * r * math.cos(a), cy + 0.86 * r * math.sin(a))
            m = p.rough(p.poly([(cx, cy), tips[k], mid, tips[(k + 1) % n]]), 0.5, 6, fine=0.3)
            panels.append((m, math.cos(a) * lx + math.sin(a) * ly))
        um = np.clip(np.maximum.reduce([m for m, _ in panels]), 0, 1)
        sh = p.soften(slide(um, r * 0.16, r * 0.12), 3) * (1 - um)
        p.wash(sh, PAYNE, 1.2, rim=0.4, flow=0.5)
        p.lift(um, 0.92)
        for i, (m, lit_) in enumerate(panels):
            p.wash(m, col, 1.0 + 0.1 * (i % 2), rim=0.9, flow=0.6, blotch=0.4)
            p.wash(m, dark, max(0.0, 0.55 - 0.65 * lit_), rim=0.5, flow=0.5)
            if lit_ > 0.4:
                p.lift(m * p.soften(p.ellipse(cx + lx * r * 0.45, cy + ly * r * 0.45, r * 0.35, r * 0.35), r * 0.2),
                       0.3)
        p.wash(p.rough(p.ellipse(cx, cy, r * 0.06 + 1.2, r * 0.06 + 1.2), 0.2, 2), UMBER, 1.5, rim=0.4)   # the tip
        return um

    umbrella(176, 274, 66, MUSTARD, SIENNA, 0.2)
    umbrella(62, 330, 48, TEAL, CYPRESS, -0.15)
    umbrella(226, 196, 34, PLUM, INDIGO, 0.35)
    p.finish()
    return p


def window():
    """Late afternoon: no object, only light. Low sun through a four-paned window falls across a shaded plaster wall
    as a slanting warm patch, its panes split by the soft cross of the frame; the shadows of leaves outside dapple
    the light, thickest toward the right; the wall in shade a cool violet, calm in the title's corner."""
    p = Paper(seed=371)
    wall(p, [VIOLET, MAUVE, SLATE], [(0, 344, 0.8, 1.0, 0.8), (0, 344, 1.0, 0.4, 0.45), (180, 344, 0.0, 1.0, 0.55)])
    # the window's light: a 2 x 2 grid of panes, sheared down to the left, the frame left as shade between them
    q = [(128, 198), (300, 192), (212, 366), (40, 372)]        # top left, top right, bottom right, bottom left

    def at(u, v):
        top = (q[0][0] + (q[1][0] - q[0][0]) * u, q[0][1] + (q[1][1] - q[0][1]) * u)
        bot = (q[3][0] + (q[2][0] - q[3][0]) * u, q[3][1] + (q[2][1] - q[3][1]) * u)
        return (top[0] + (bot[0] - top[0]) * v, top[1] + (bot[1] - top[1]) * v)
    g = 0.035
    panes = []
    for u0, u1 in [(0, 0.5 - g), (0.5 + g, 1)]:
        for v0, v1 in [(0, 0.5 - g * 0.8), (0.5 + g * 0.8, 1)]:
            panes.append(p.rough(p.poly([at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]), 0.8, 10, fine=0.3))
    light = p.soften(np.clip(np.maximum.reduce(panes), 0, 1), 2.5)
    p.wash(p.soften(light, 26) * (1 - light), ROSE, 0.45, rim=0, flow=0.6)       # the light bouncing off the wall
    p.lift(light, 0.88)
    p.wash(light, APRICOT, 0.8, rim=0.5, flow=0.6, blotch=0.4)
    p.wash(light * ramp_x(40, 260, 0.0, 1.0), LEMON, 0.5, rim=0, flow=0.5)
    p.wash(light * ramp_y(160, 362, 0.0, 1.0), ROSE, 0.35, rim=0, flow=0.5)
    # leaf shadows from a branch outside on the right, laid only in the light
    rng = np.random.default_rng(372)
    leaves = np.zeros((H, W), np.float32)
    branch = [(250, 190), (216, 226), (186, 256), (146, 296), (108, 336)]
    for _ in range(9):                                        # clusters of leaves, each a few overlapping blades
        k = rng.integers(0, len(branch) - 1)
        t = rng.uniform()
        cx_ = branch[k][0] + (branch[k + 1][0] - branch[k][0]) * t + rng.normal(0, 14)
        cy_ = branch[k][1] + (branch[k + 1][1] - branch[k][1]) * t + rng.normal(0, 12)
        for _ in range(rng.integers(4, 8)):
            r = rng.uniform(7, 14)
            a = rng.uniform(0, math.pi)
            bx, by = cx_ + rng.normal(0, 7), cy_ + rng.normal(0, 7)
            pts = [(bx + math.cos(a) * r * c_ - math.sin(a) * r * 0.42 * s2, by + math.sin(a) * r * c_ +
                    math.cos(a) * r * 0.42 * s2) for c_, s2 in [(-1, 0), (-0.3, 0.9), (0.4, 0.8), (1, 0),
                                                                (0.4, -0.8), (-0.3, -0.9)]]
            leaves = np.maximum(leaves, p.rough(p.poly(pts), 0.6, 5, fine=0.3))
    leaves = np.maximum(leaves, p.rough(p.stroke(branch, 2.6), 0.4, 6))
    p.wash(p.soften(leaves, 1.3) * light, VIOLET, 0.8, rim=0.4, flow=0.6, blotch=0.4)
    p.wash(p.soften(leaves, 1.3) * light * ramp_x(100, 260, 0.0, 1.0), PLUM, 0.4, rim=0)
    p.finish()
    return p


def books():
    """Notes in the margins: a stack of five books lying on an oak desk against a dusty blue wall, thick and thin,
    pushed left and right, one turned; each book one wet patch overlapping the next; a terracotta pot on top whose
    plant trails a few large leaves down the side of the stack."""
    p = Paper(seed=311)
    wall(p, [CERUL, VIOLET, SLATE], [(0, 300, 1.0, 0.6, 0.7), (0, 300, 0.3, 1.0, 0.45), (0, 140, 0.6, 0.0, 0.3)])
    tb = 290
    tab = table(p, tb, [RAW, SIENNA, RAW, APRICOT], 0.9, UMBER, 1.0)
    # (left x, bottom y, length, thickness, colour, rise of the right end): bottom to top
    rows = [(62, 306, 158, 24, TERRA, 0.0), (86, 283, 128, 9, MUSTARD, -2.5), (70, 275, 146, 18, TEAL, 0.0),
            (96, 258, 112, 13, PLUM, 1.0), (78, 246, 134, 7, SAGE, -1.0)]
    stack = np.zeros((H, W), np.float32)
    masks = []
    for x, base, w, h, col, tilt in rows:
        # each book reaches 1.5 down under the one below it, so no paper shows between them
        m = p.rough(p.poly([(x, base + 1.5), (x + 0.6, base - h), (x + w, base - h - tilt),
                            (x + w - 0.4, base + 1.5 - tilt)]), 0.6, 6, fine=0.4)
        masks.append((x, base, w, h, col, tilt, m))
        stack = np.maximum(stack, m)
    sh = p.rough(p.poly([(150, 300), (240, 300), (240, 312), (150, 314)]), 0.8, 8) * tab
    p.wash(p.soften(sh, 2) * (1 - stack), UMBER, 1.0, rim=0.6, flow=0.5)
    p.lift(stack, 0.9)
    for x, base, w, h, col, tilt, m in masks:
        p.wash(m, col, 1.05, rim=0.9, flow=0.6, blotch=0.5)
        p.wash(m * ramp_y(base - h, base, 0.0, 1.0), PAYNE, 0.4, rim=0)          # each spine rounds under
    tx, tbase = 70, 275                                                          # one small band on the teal book
    p.wash(p.rough(p.poly([(tx + 104, tbase - 15), (tx + 112, tbase - 15), (tx + 112, tbase - 2),
                           (tx + 104, tbase - 2)]), 0.3, 3), CREAMW, 0.6, rim=0.6)
    p.wash(stack * ramp_x(130, 230, 0.0, 1.0), INDIGO, 0.4, rim=0)
    px, pb = 176, 239
    pot = p.rough(p.poly([(px - 16, pb - 22), (px + 16, pb - 22), (px + 12, pb), (px - 12, pb)]), 0.5, 4, fine=0.3)
    rim_ = p.rough(p.poly([(px - 18, pb - 26), (px + 18, pb - 26), (px + 18, pb - 21), (px - 18, pb - 21)]), 0.4, 3)
    pm = np.clip(np.maximum(pot, rim_), 0, 1)
    p.lift(pm, 0.9)
    p.loose(pm, [TERRA, SIENNA, TERRA], 1.1, n=3, rough=0.3, patch=0.6, ground=0.85)
    p.wash(pm * ramp_x(px - 6, px + 18, 0.0, 1.0), UMBER, 0.7, rim=0)
    # the plant: a few big leaves of different sizes, the trailing strand thinning out as it falls
    leaves = [(px - 8, pb - 34, 11, 7, -0.5), (px + 10, pb - 38, 10, 7, 0.4), (px + 26, pb - 26, 9, 6, 0.8),
              (px - 24, pb - 26, 8, 6, -0.9), (px + 34, pb - 4, 9, 6, 1.2), (px + 40, pb + 22, 7, 5, 1.4),
              (px + 36, pb + 46, 5.5, 4, 1.3), (px + 42, pb + 64, 4, 3, 1.5)]
    p.wash(p.rough(p.stroke([(px + 18, pb - 24), (px + 34, pb - 8), (px + 40, pb + 20), (px + 36, pb + 46),
                             (px + 42, pb + 68)], 1.3), 0.3, 3), CYPRESS, 0.9, rim=0.3)
    for i, (lx, ly, rx, ry, a) in enumerate(leaves):
        pts = [(lx + math.cos(a) * rx * c - math.sin(a) * ry * s_, ly + math.sin(a) * rx * c + math.cos(a) * ry * s_)
               for c, s_ in [(-1, 0), (-0.4, 0.8), (0.5, 0.7), (1, 0), (0.5, -0.7), (-0.4, -0.8)]]
        m = p.rough(p.poly(pts), 0.6, 4, fine=0.4)
        p.lift(m, 0.7)
        p.wash(m, [SAP, CYPRESS, SAGE][i % 3], 1.0, rim=1.0, flow=0.6)
        p.wash(m * ramp_x(lx - rx, lx + rx, 0.0, 1.0), CYPRESS, 0.4, rim=0)
    p.finish()
    return p


def cello():
    """Practice, daily: a cello leaning a little to the right in a dim teal room, its varnish warm sienna and umber,
    a wide lower bout and a narrower upper one, the fingerboard running from the scroll partway down the body; its
    bow leaning on the wall to the left; a warm slant of window light falling across the floor onto the cello's
    left side; its shadow thrown right."""
    p = Paper(seed=331)
    wall(p, [TEAL, PAYNE, CERUL], [(0, 320, 1.0, 0.6, 0.7), (0, 200, 0.6, 0.0, 0.3), (100, 320, 0.0, 1.0, 0.4)])
    fl_top = 312
    floor = table(p, fl_top, [UMBER, SIENNA, RAW, UMBER], 0.9, PAYNE, 0.6)
    # the window's light: a warm slant down the wall and across the floor to the cello
    beam = p.soften(p.poly([(20, 236), (90, 226), (196, 344), (60, 344)]), 7)
    p.lift(beam, 0.4)
    p.wash(beam, APRICOT, 0.5, rim=0, flow=0.6)
    # the window itself, thrown onto the wall as two tall warm panes split by a soft mullion
    for x0 in (14, 52):
        pane = p.soften(p.rough(p.poly([(x0, 188), (x0 + 32, 184), (x0 + 36, 262), (x0 + 4, 266)]), 1.2, 12), 2.5)
        p.lift(pane, 0.35)
        p.wash(pane, APRICOT, 0.45, rim=0.6, rimw=1.4, flow=0.6, blotch=0.3)
    # a faded rose rug under it all, loose and wet
    rug = p.soften(p.rough(p.ellipse(120, 334, 110, 16), 3, 20, fine=0.4), 1.2)
    p.wash(rug, ROSE, 0.55, rim=0.9, flow=0.6, blotch=0.4)
    p.wash(rug * ramp_y(326, 350, 0.0, 1.0), TERRA, 0.35, rim=0)
    # a plain wooden chair turned a little, where the player sits
    chair = np.zeros((H, W), np.float32)
    for pts, w_ in (([(52, 200), (54, 286)], 3.0), ([(86, 198), (88, 284)], 3.0),          # the back's uprights
                    ([(52, 214), (86, 212)], 2.6), ([(52, 232), (86, 230)], 2.2),          # its rails
                    ([(50, 312), (52, 284)], 2.6), ([(98, 318), (100, 288)], 2.6),         # the legs
                    ([(70, 320), (72, 292)], 2.2), ([(116, 314), (114, 288)], 2.2)):
        chair = np.maximum(chair, p.stroke(pts, w_, taper=False))
    seat = p.poly([(46, 282), (96, 280), (122, 290), (70, 294)])
    chair = p.soften(p.rough(np.maximum(chair, seat), 0.6, 6, fine=0.3), 0.6)
    p.wash(p.soften(slide(chair, 9, 0), 3) * floor * (1 - chair), PAYNE, 0.5, rim=0)
    p.lift(chair, 0.6)
    p.wash(chair, SIENNA, 0.9, rim=0.9, flow=0.6, blotch=0.35)
    p.wash(chair * ramp_x(40, 120, 0.0, 1.0), UMBER, 0.5, rim=0)
    # the music stand beside it, its score open, the notes only soft bands
    stand = p.soften(p.rough(np.maximum.reduce([p.stroke([(128, 318), (130, 226)], 1.6, taper=False),
                                                p.stroke([(118, 322), (130, 312), (142, 322)], 1.4, taper=False)]),
                             0.3, 4), 0.5)
    p.wash(stand, PAYNE, 1.1, rim=0.5, flow=0.5)
    score = p.soften(p.rough(p.poly([(104, 206), (154, 200), (158, 232), (108, 238)]), 0.8, 8, fine=0.3), 0.6)
    p.lift(score, 0.85)
    p.wash(score, CREAMW, 0.5, rim=1.0, flow=0.6, blotch=0.3)
    for k in range(4):
        y0 = 210 + k * 6.5
        band = p.soften(p.stroke([(110, y0 + 0.5), (152, y0 - 4.5)], 1.6, taper=False), 0.8) * score
        p.wash(band, SLATE, 0.45, rim=0.3, flow=0.6)
    # loose pages fallen on the floor
    for pts in ([(14, 326), (46, 320), (52, 334), (18, 340)], [(40, 338), (72, 334), (76, 346), (42, 348)]):
        pg = p.soften(p.rough(p.poly(pts), 0.6, 6), 0.6)
        p.lift(pg, 0.8)
        p.wash(pg, CREAMW, 0.45, rim=1.0, flow=0.6)
        p.wash(pg * ramp_y(pts[0][1] - 6, pts[0][1] + 18, 0.0, 1.0), SLATE, 0.2, rim=0)
    # the cello in its own frame: u across, v up the axis from the endpin, leaning a = 8 degrees to the right
    px, py, a = 176, 338, math.radians(8)
    ca, sa = math.cos(a), math.sin(a)
    U = (Xw - px) * ca + (Yw - py) * sa
    V = (Xw - px) * sa - (Yw - py) * ca

    def pt(u, v):
        return (px + u * ca + v * sa, py + u * sa - v * ca)

    def ell(u0, v0, ru, rv):
        e = ((U - u0) / ru) ** 2 + ((V - v0) / rv) ** 2
        return np.clip((1 - e) * min(ru, rv) * S * 0.5, 0, 1).astype(np.float32)

    def box(u0, u1, v0, v1):
        return (np.clip((U - u0) * S, 0, 1) * np.clip((u1 - U) * S, 0, 1) * np.clip((V - v0) * S, 0, 1)
                * np.clip((v1 - V) * S, 0, 1)).astype(np.float32)

    lower = ell(0, 54, 40, 44)
    upper = ell(0, 128, 30, 34)
    waist = box(-24, 24, 70, 112)
    cbouts = np.maximum(ell(-34, 92, 13, 17), ell(34, 92, 13, 17))
    body = p.rough(np.clip(np.maximum.reduce([lower, upper, waist]) - cbouts, 0, 1), 0.8, 6, fine=0.4)
    neck = box(-4, 4, 156, 226)
    pegbox = box(-4.5, 4.5, 222, 240)
    scroll = ell(1.5, 245, 7, 7.5)
    pin = box(-1.2, 1.2, 0, 14)
    head = p.rough(np.clip(np.maximum.reduce([neck, pegbox, scroll, pin]), 0, 1), 0.3, 3)
    cel = np.clip(np.maximum(body, head), 0, 1)
    # the bow on the wall to the left: stick and its pale hair
    bow = p.rough(p.stroke([(136, 338), (146, 270), (156, 196)], 2.2, taper=False), 0.2, 3)
    hair = p.rough(p.stroke([(140, 336), (149, 270), (159, 198)], 1.0, taper=False), 0.2, 3)
    p.wash(p.soften(slide(np.maximum(bow, cel), 10, 0), 3) * floor * (1 - cel), PAYNE, 0.9, rim=0.3, flow=0.5)
    p.lift(np.clip(np.maximum(cel, bow), 0, 1), 0.9)
    p.loose(cel, [SIENNA, TERRA, SIENNA, RAW], 1.15, n=6, rough=0.6, patch=0.4, ground=0.85)
    p.wash(cel * np.clip((U + 6) / 40, 0, 1), UMBER, 0.9, rim=0, flow=0.5)
    p.wash(cel * np.clip((U - 12) / 30, 0, 1), PAYNE, 0.5, rim=0)
    p.wash(body * np.clip((-U - 10) / 30, 0, 1), APRICOT, 0.5, rim=0)          # the window light on its left
    lit(p, body, *pt(-14, 132), 14, 14, 0.35)
    lit(p, body, *pt(-18, 62), 18, 18, 0.3)
    p.wash(p.rough(box(-3.2, 3.2, 112, 226), 0.2, 3), PAYNE, 1.5, rim=0.6)        # the fingerboard
    p.wash(p.rough(box(-5, 5, 18, 42) * np.clip(1 - np.abs(U) / (5 - (V - 18) * 0.08), 0, 1), 0.2, 2), UMBER, 1.6,
           rim=0.5)                                                             # the tailpiece, warm dark
    p.wash(p.rough(box(-11, 11, 62, 64.5), 0.2, 2), RAW, 1.0, rim=0.5)            # the bridge
    for sx in (-1, 1):                                                         # the f-holes
        p.wash(p.rough(p.stroke([pt(sx * 15, 58), pt(sx * 12, 68), pt(sx * 15, 78), pt(sx * 13, 86)], 1.1), 0.05, 2),
               PAYNE, 1.2, rim=0.3)
    p.wash(np.maximum(pegbox, scroll) * np.clip((U + 4) / 10, 0, 1), PAYNE, 0.8, rim=0)
    p.wash(ell(2.5, 245, 2.6, 2.6), UMBER, 1.4, rim=0.4)                     # the eye of the scroll
    p.wash(bow, UMBER, 1.4, rim=0.4)
    p.wash(hair, CREAMW, 0.6, rim=0)
    p.finish()
    return p


def cranes():
    """A thousand folds: five paper cranes in flight across a warm wall that deepens toward the bottom; rust, gold,
    teal, indigo and pink, each two or three overlapping wet patches, one lit wing and one shaded; different
    headings and wingbeats, two of them overlapping."""
    p = Paper(seed=341)
    wall(p, [APRICOT, LEMON, ROSE], [(0, 344, 0.7, 1.0, 0.65), (0, 200, 0.7, 0.2, 0.4), (170, 344, 0.0, 1.0, 0.45)])
    p.wash(p.soften(p.rough(p.ellipse(170, 300, 140, 80), 20, 40), 20), TERRA, 0.4, rim=0, flow=0.5)
    p.wash(p.soften(p.rough(p.ellipse(120, 350, 160, 50), 20, 40), 16), SIENNA, 0.5, rim=0, flow=0.5)

    def crane(x, y, s, col, dark, flip=1, rot=0.0, down=False):
        """A crane facing right (flip -1 faces left), turned by rot; its wings raised, or beating down."""
        c, sn = math.cos(rot), math.sin(rot)

        def P(pts, r=0.9):
            q = [(flip * u * s, v * s) for u, v in pts]
            return p.rough(p.poly([(x + u * c - v * sn, y + u * sn + v * c) for u, v in q]), r, 5, fine=0.5)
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
        p.wash(np.maximum(far, body * (Yw > y)), dark, 0.9, rim=0.8, flow=0.5)      # the shaded fold
        p.wash(near * ramp_x(x - 12 * s, x + 12 * s, 0.0, 1.0) * (flip > 0) +
               near * ramp_x(x + 12 * s, x - 12 * s, 0.0, 1.0) * (flip < 0), dark, 0.5, rim=0)

    for x, y, s, col, dark, fl, rot, dn in [(204, 222, 1.4, RUST, UMBER, -1, -0.15, False),
                                            (92, 250, 1.3, TURQ, TEAL, 1, 0.2, False),
                                            (132, 270, 1.05, GOLDEN, SIENNA, 1, -0.05, True),
                                            (52, 318, 1.2, COBALT, INDIGO, 1, -0.3, False),
                                            (176, 314, 0.95, PINK, PLUM, -1, 0.3, True)]:
        crane(x, y, s, col, dark, fl, rot, dn)
    p.finish()
    return p


SCENES = {"umbrellas": umbrellas, "window": window, "books": books, "cello": cello, "cranes": cranes}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/{name}-xl.png")
        p.save(f"out/{name}-sm.png", (352, 514))
