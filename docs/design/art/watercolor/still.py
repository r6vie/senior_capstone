"""Watercolour covers, a new theme: still lifes (Josef, 2026-12-05: "5 more new designs, this time in a new theme other
than environments ... 5 new directions in the same watercolor style"). Everyday objects a person's work lives
among, each one painted as a few big wet patches with pooled rims and a simple silhouette, on a wall wash painted to
the top; the title's ink comes from the paint (ink.py). The title area (world x 18-200, y 20-175) stays calm wall;
left of x ~200 nothing rises above y ~180. Light comes from the left; shadows fall right.

python3 still.py [teapot|books|fruit|cello|cranes ...] -> out/<name>-xl.png and out/<name>-sm.png"""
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


def teapot():
    """The second cup: a round cobalt teapot and two cream cups on a warm wooden table against a soft rose wall;
    steam rising from the near cup as lifted paper; the teapot lit on its upper left, its shadow thrown right."""
    p = Paper(seed=301)
    wall(p, [ROSE, APRICOT, BLUSH], [(0, 300, 1.0, 0.6, 0.7), (120, 290, 0.0, 1.0, 0.45), (0, 160, 0.6, 0.0, 0.3)])
    tb = 282
    tab = table(p, tb, [RAW, SIENNA, APRICOT, RAW], 0.9, UMBER, 0.9)
    body = p.rough(p.ellipse(150, 262, 46, 36) * (Yw < 293), 1.2, 8, fine=0.5)
    foot = p.rough(p.ellipse(150, 292, 30, 5), 0.6, 4)
    lid = p.rough(np.maximum(p.ellipse(150, 229, 26, 8) * (Yw < 231), p.ellipse(150, 218, 6, 5)), 0.6, 4, fine=0.4)
    spout = p.rough(p.poly([(108, 254), (94, 244), (82, 228), (72, 222), (70, 228), (80, 246), (98, 276),
                            (110, 280)]), 0.8, 5, fine=0.4)
    handle = p.rough(np.clip(p.ellipse(196, 258, 20, 23) - p.ellipse(196, 258, 12, 15), 0, 1) * (Xw > 188), 0.6, 4)
    pot = np.clip(np.maximum.reduce([body, foot, lid, spout, handle]), 0, 1)
    # its shadow: one flat wet patch on the table, thrown right of the base
    sh = p.rough(p.ellipse(186, 298, 46, 9), 1.0, 8) * tab
    p.wash(sh * (1 - pot), VIOLET, 1.1, rim=0.6, flow=0.5)
    p.lift(pot, 0.9)
    p.loose(pot, [COBALT, ULTRA, COBALT, CERUL], 1.0, n=6, rough=0.6, patch=0.4, ground=0.85)
    lit(p, pot, 128, 244, 26, 18, 0.5)
    p.wash(pot * np.clip(ramp_x(130, 200, 0.0, 1.0) * 0.7 + ramp_y(240, 296, 0.0, 1.0) * 0.5, 0, 1), INDIGO, 0.8,
           rim=0, flow=0.5)
    p.wash(p.rough(p.stroke([(108, 236), (150, 232), (192, 236)], 3.0, taper=False), 0.4, 6) * body, CREAMW, 0.5,
           rim=0.6)                                                          # a pale painted band round the shoulder
    p.wash(lid * ramp_y(212, 232, 0.0, 1.0), INDIGO, 0.6, rim=0)
    # two cups on saucers, the near one larger and in front, the far one set back and overlapped
    for cx, cy, s in [(102, 300, 0.8), (54, 318, 1.2)]:
        sau = p.rough(p.ellipse(cx, cy + 4 * s, 26 * s, 5 * s), 0.5, 4)
        cup = p.rough(np.maximum(p.ellipse(cx, cy - 12 * s, 17 * s, 13 * s) * (Yw > cy - 12 * s),
                                 p.ellipse(cx, cy - 12 * s, 17 * s, 4 * s)), 0.5, 4, fine=0.3)
        ring = p.rough(np.clip(p.ellipse(cx + 18 * s, cy - 8 * s, 6 * s, 6 * s) - p.ellipse(cx + 18 * s, cy - 8 * s,
                                                                                     3 * s, 3 * s), 0, 1), 0.3, 2)
        c = np.clip(np.maximum.reduce([sau, cup, ring]), 0, 1)
        shadow(p, c, 8, 3, VIOLET, 0.8, 2, tab)
        p.lift(c, 0.92)
        p.wash(c, CREAMW, 0.6, rim=1.0, flow=0.4)
        p.wash(c * ramp_x(cx - 10 * s, cx + 24 * s, 0.0, 1.0), SLATE, 0.45, rim=0, flow=0.4)
        p.wash(p.rough(p.ellipse(cx, cy - 12 * s, 16 * s, 3.5 * s), 0.3, 3) - p.ellipse(cx, cy - 11.5 * s, 13 * s,
                                                                                         2.4 * s), COBALT, 1.0,
               rim=0.8)                                                      # the blue rim
        p.wash(p.ellipse(cx, cy - 11.5 * s, 13 * s, 2.4 * s), SIENNA, 0.9, rim=0.6)   # the tea
    for pts, w in [([(52, 296), (46, 276), (58, 256), (50, 234), (58, 212)], 4.5),
                   ([(62, 298), (66, 280), (58, 264), (66, 246)], 3)]:
        p.lift(p.soften(p.rough(p.stroke(pts, w), 0.8, 8), 1.6), 0.5)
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


def fruit():
    """Lemons, mostly: a shallow cobalt bowl heaped with lemons and two pears on a dusty mauve cloth against a soft
    lilac wall; one lemon fallen on the cloth with a leaf tucked under it; violet shadows thrown right."""
    p = Paper(seed=321)
    wall(p, [MAUVE, VIOLET, BLUSH], [(0, 300, 1.0, 0.5, 0.55), (0, 300, 0.4, 1.0, 0.45), (0, 160, 0.7, 0.0, 0.25)])
    tb = 274
    tab = table(p, tb, [MAUVE, APRICOT, SIENNA, MAUVE], 0.75, UMBER, 0.8)
    bx, by = 128, 286
    bowl = p.rough(np.maximum(p.ellipse(bx, by, 74, 30) * (Yw > by), p.ellipse(bx, by, 74, 9)), 1.0, 8, fine=0.4)
    foot = p.rough(p.ellipse(bx, by + 30, 32, 5), 0.5, 4)
    fruit_ = []
    for kind, cx, cy, rx, ry, rot in [("pear", 128, 252, 0, 0, 0.0), ("pear", 190, 256, 0, 0, 0.4),
                                      ("lemon", 92, 270, 22, 14, -0.2), ("lemon", 166, 268, 23, 15, 0.25),
                                      ("lemon", 130, 278, 22, 13, 0.0)]:
        if kind == "lemon":
            c, s_ = math.cos(rot), math.sin(rot)
            pts = [(cx + c * u * rx - s_ * v * ry, cy + s_ * u * rx + c * v * ry)
                   for u, v in [(-1.18, 0), (-0.8, -0.62), (-0.2, -1), (0.4, -0.95), (0.85, -0.55), (1.18, 0),
                                (0.85, 0.55), (0.4, 0.95), (-0.2, 1), (-0.8, 0.62)]]
            fruit_.append(("lemon", cx, cy, rx, ry, p.rough(p.poly(pts), 0.3, 6, fine=0.2)))
        else:
            m = np.maximum(p.ellipse(cx, cy + 6, 19, 22), p.ellipse(cx + rot * 6, cy - 16, 11, 13))
            m = np.maximum(m, p.poly([(cx - 12, cy - 4), (cx + 12, cy - 4), (cx + rot * 6 + 10, cy - 18),
                                      (cx + rot * 6 - 10, cy - 18)]))
            fruit_.append(("pear", cx, cy, 19, 22, p.rough(m, 0.6, 5, fine=0.4)))
    cut = 1 - bowl * (Yw > by + 2)
    fm = np.clip(np.maximum.reduce([f[-1] for f in fruit_]), 0, 1) * cut
    all_ = np.clip(np.maximum.reduce([fm, bowl, foot]), 0, 1)
    shadow(p, all_, 18, 8, VIOLET, 1.0, 3, tab)
    for kind, cx, cy, rx, ry, m in fruit_:                     # back to front, each lifted so nothing shows through
        m = m * cut
        p.lift(m, 0.95)
        if kind == "lemon":
            p.wash(m, LEMON, 1.1, rim=0.8, flow=0.5)
            p.wash(m * p.soften(p.ellipse(cx + rx * 0.5, cy + ry * 0.4, rx * 0.7, ry * 0.7), 4), GOLDEN, 1.0,
                   rim=0.5)                                    # one ochre shadow patch on the right
        else:
            p.loose(m, [SAGE, LEMON, SAP], 1.0, n=3, rough=0.5, patch=0.6, ground=0.85)
            p.wash(m * p.soften(p.ellipse(cx - 6, cy + 2, 8, 9), 4), APRICOT, 0.6, rim=0)
            p.wash(m * ramp_x(cx - 4, cx + rx, 0.0, 1.0), OLIVE, 0.5, rim=0)
            p.wash(p.rough(p.stroke([(cx, cy - 28), (cx + 3, cy - 38)], 2.2, taper=False), 0.2, 2), UMBER, 1.2,
                   rim=0.4)
        lit(p, m, cx - rx * 0.4, cy - ry * 0.4, rx * 0.5, ry * 0.5, 0.3)
    bw = np.clip(np.maximum(bowl, foot), 0, 1)
    p.lift(bw * (1 - fm), 0.9)
    p.loose(bw, [COBALT, ULTRA, COBALT], 1.0, n=5, rough=0.5, patch=0.45, ground=0.85)
    p.wash(bw * ramp_x(bx - 30, bx + 74, 0.0, 1.0), INDIGO, 0.7, rim=0)
    p.lift(bw * p.soften(p.ellipse(bx - 44, by + 8, 16, 5), 4), 0.35)          # the glaze catching the light
    # the leaf first, then the fallen lemon lying on it
    leaf = p.rough(p.poly([(212, 330), (196, 330), (180, 334), (170, 340), (186, 340), (204, 336)]), 0.4, 3)
    fl_pts = [(214 + u * 18, 318 + v * 12) for u, v in [(-1.18, 0), (-0.8, -0.62), (-0.2, -1), (0.4, -0.95),
                                                       (0.85, -0.55), (1.18, 0), (0.85, 0.55), (0.4, 0.95),
                                                       (-0.2, 1), (-0.8, 0.62)]]
    fl = p.rough(p.poly(fl_pts), 0.3, 6, fine=0.2)
    shadow(p, np.maximum(fl, leaf), 10, 4, VIOLET, 0.9, 2, tab)
    p.lift(leaf, 0.9)
    p.wash(leaf, SAP, 0.9, rim=1.0)
    p.wash(leaf * ramp_x(170, 212, 1.0, 0.0), CYPRESS, 0.6, rim=0)
    p.lift(fl, 0.95)
    p.wash(fl, LEMON, 1.1, rim=0.8, flow=0.5)
    p.wash(fl * p.soften(p.ellipse(224, 322, 13, 9), 4), GOLDEN, 1.0, rim=0.5)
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


SCENES = {"teapot": teapot, "books": books, "fruit": fruit, "cello": cello, "cranes": cranes}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/{name}-xl.png")
        p.save(f"out/{name}-sm.png", (352, 514))
