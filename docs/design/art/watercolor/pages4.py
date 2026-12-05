"""Watercolour title pages, the next three (Josef, 2026-12-05: "take the next 3 ... some will be beautiful by expanding
like the cranes ... some will be nicer simple and expanded like the umbrellas"). Same principles as pages3.py: the
cover's place or idea opened up; 570 x 684 world units at 2 px; the text corner (x 0-470, y 0-350) left as paper, the
art climbing on the right; big wet patches, no fine lines, no specks.

  ripple  the earlier three-stone layout restyled smooth like its cover, three ginkgo leaves
  rain    expanded: the whole street beyond the rainy window at dusk, lights blurred, the sill and a mug in front
  flock   simple: a wide dusk over the marsh, the murmuration one great turning ribbon of birds
  thread  expanded: loose ribbons of thread drifting down the page and weaving into cloth, one pulled loose

python3 pages4.py [rain|flock|thread ...] -> out/page-<name>.png and out/page-<name>-sm.png"""
import math
import sys
import numpy as np
sys.path.insert(0, ".")
import pages                                     # configures paint for the page size before anything else loads
from pages import Paper, ramp_x, ramp_y, bleed, sky, H, W, S, Xw, Yw
from paint import smooth
from paint import warped
from abstract import (ULTRA, CERUL, PAYNE, SIENNA, RAW, ROSE, SAP, UMBER, TERRA, VIOLET, APRICOT, SAGE, TEAL,
                      CYPRESS, MAUVE, LEMON)
from abstract2 import INDIGO, BLUSH, PINK, GOLDEN, TURQ, SLATE, CORAL
from covers import spline
from still import PLUM, RUST, CREAMW, MUSTARD
from metaphor import NIGHTW
from metaphor2 import polys
from pages3 import slide


def smooth_(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def disc(p, x, y, r, col, d, fade=1.0, lift=0.5, blotch=0.35):
    """A light out of focus: a soft round wet bloom with its pigment pooled at the rim."""
    m = p.soften(p.rough(p.ellipse(x, y, r, r), 0.6 + r * 0.03, 8, fine=0.3), 1.0 + r * 0.04) * fade
    p.lift(m, lift)
    p.wash(m, col, d, rim=1.1, rimw=1.5, flow=0.6, blotch=blotch)
    return m


def rain():
    """Waiting It Out, wider, kept light and calm (Josef, 2026-12-05: the first one was too dark, busy and the mug
    unwanted): a rainy window in the blue hour. A pale wash of cerulean, slate and lavender bleeds up the right side,
    streaked a little where the rain runs down the glass; through it, low on the right, a handful of the street's lights
    blurred into big soft discs of gold, apricot and blush, overlapping, with their warm reflections pulled down into
    the wet below; a few large clear drops on the glass. Nothing else."""
    p = Paper(seed=841)
    rng = np.random.default_rng(842)
    fade = bleed(370, 500, 260)
    sky(p, [CERUL, SLATE, VIOLET, ULTRA], [(0, 684, 0.5, 0.9, 0.45), (300, 684, 0.0, 1.0, 0.3),
                                          (0, 684, 0.6, 0.2, 0.25), (520, 700, 0.0, 1.0, 0.35)], fade)
    # the rain running down the glass: broad pale vertical streaks lifted out of the wash, soft, never lines
    for _ in range(9):
        x = rng.uniform(200, 580)
        y0 = rng.uniform(380, 480)
        st = p.soften(p.rough(p.stroke([(x, y0), (x + rng.uniform(-3, 3), y0 + 120), (x + rng.uniform(-4, 4), 700)],
                                       rng.uniform(10, 18), taper=False), 2, 20, fine=0.4), 6) * fade
        p.lift(st, 0.18)
    # the warm haze where the lights are
    # the lower right deepening toward the cover's indigo, the page still light above and to the left
    deep = p.soften(p.rough(p.ellipse(540, 700, 190, 120), 10, 40, fine=0.4), 26) * fade
    p.wash(deep, INDIGO, 0.75, rim=0.5, rimw=2, flow=0.6, blotch=0.4)
    for cx, cy, rx, ry, col in ((440, 380, 140, 80, CERUL), (160, 520, 160, 70, VIOLET), (380, 640, 200, 60, SLATE)):
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), 8, 40, fine=0.4), 8) * fade
        p.wash(m, col, 0.22, rim=1.0, rimw=1.6, flow=0.6, blotch=0.3)
    haze = p.soften(p.ellipse(450, 550, 150, 80), 50) * fade
    p.lift(haze, 0.2)
    p.wash(haze, APRICOT, 0.3, rim=0)
    # the lights: a few big soft discs, one clearly the largest, the rest stepping down
    lights = [(470, 520, 46, GOLDEN, 0.55), (424, 552, 30, APRICOT, 0.55), (528, 566, 34, BLUSH, 0.55),
              (346, 600, 24, TURQ, 0.35), (560, 466, 14, APRICOT, 0.4)]
    for x, y, r, col, d in lights:
        # its reflection in the wet below: a broad soft column, warm, fading down
        rf = p.soften(p.rough(p.stroke([(x, y + r * 0.8), (x + rng.uniform(-3, 3), y + r + 50), (x, 704)],
                                       r * 1.0, taper=True), 2, 10, fine=0.3), 6 + r * 0.2)
        rf = rf * ramp_y(y + r, 700, 0.9, 0.1) * fade
        p.lift(rf, 0.5)
        p.wash(rf, APRICOT if col == GOLDEN else col, d * 1.3, rim=0.5, flow=0.6, blotch=0.3)
    for x, y, r, col, d in lights:
        disc(p, x, y, r, col, d, fade, lift=0.45 if r > 40 else 0.3, blotch=0.25)
        if r > 40:
            p.wash(p.soften(p.ellipse(x, y, r * 0.8, r * 0.8), r * 0.3) * fade, APRICOT, 0.3, rim=0)
    # a few large clear drops on the glass, pale beads with a soft light cap, none in the text corner
    for x, y, r in ((420, 450, 12), (540, 410, 13), (520, 616, 11)):
        drop = p.soften(p.rough(p.ellipse(x, y, r * 0.85, r), 0.8, 5), 2.0) * fade
        p.lift(drop, 0.35)
        p.wash(drop * ramp_y(y - r, y + r, 0.0, 1.0), CERUL, 0.25, rim=0.8, rimw=1.8, flow=0.5)
    p.finish()
    return p


def flock():
    """Changing Course, wider (Josef, 2026-12-05: "something with the birds has to be more interesting, maybe more
    detail on them or them sitting on power lines"): starlings on the wires at dusk, the moment they lift off. A
    wooden pole on the right with its crossarm; two wires sagging away to the left, softening into the dusk; along
    them a row of starlings, each painted on its own, plump, beaked, tails down, some turned, a few with a sheen of
    teal and plum; near the pole they are leaning and opening their wings, a few already in the air with wings
    spread, and above them the rest rising into the murmuration, smaller and many, climbing the right side. The sky
    a lavender, rose and apricot dusk; a pale low sun; soft fields at the foot."""
    p = Paper(seed=851)
    rng = np.random.default_rng(852)
    fade = bleed(260, 430, 330)
    sky(p, [VIOLET, ROSE, APRICOT, LEMON], [(0, 684, 0.6, 0.3, 0.45), (250, 684, 0.2, 1.0, 0.5),
                                            (420, 684, 0.0, 1.0, 0.5), (540, 660, 0.0, 1.0, 0.3)], fade)
    for cx, cy, rx, ry, col, d, rot in ((540, 220, 70, 40, VIOLET, 0.28, -0.6), (500, 330, 120, 40, ROSE, 0.25, -0.5),
                                        (400, 450, 150, 40, MAUVE, 0.22, -0.4), (330, 560, 170, 44, APRICOT, 0.28, -0.3),
                                        (500, 520, 110, 50, ROSE, 0.2, -0.5), (180, 600, 140, 34, VIOLET, 0.2, -0.2)):
        e = np.exp(-(((Xw - cx) * math.cos(rot) + (Yw - cy) * math.sin(rot)) ** 2 / (2 * (rx / 1.6) ** 2)
                     + ((-(Xw - cx) * math.sin(rot) + (Yw - cy) * math.cos(rot)) ** 2) / (2 * (ry / 1.6) ** 2)))
        m = p.soften(p.rough((e > 0.3).astype(np.float32), 6, 40, fine=0.4), 5) * fade
        p.wash(m, col, d, rim=0.9, rimw=1.6, flow=0.4, blotch=0.08)
    sx, sy = 330, 626
    p.lift(p.soften(p.ellipse(sx, sy, 120, 60), 50) * fade, 0.35)
    sun = p.soften(p.rough(p.ellipse(sx, sy, 22, 22), 1.0, 8), 3)
    p.lift(sun * fade, 0.7)
    p.wash(sun * fade, LEMON, 0.55, rim=0.6)
    # the fields at the foot, two soft planes
    for top, rise, col, d in ((655, 40, MAUVE, 0.55), (672, 40, PLUM, 0.85)):
        line = [(x, top - rise * smooth_(x, 0, 560) + 1.5 * math.sin(x / 61 + top)) for x in np.linspace(-20, 600, 100)]
        m = p.soften(p.rough(p.poly(line + [(600, 704), (-20, 704)]), 1.5, 40, fine=0.3), 2.0)
        p.wash(m, col, d, rim=1.0, rimw=1.5, flow=0.4, blotch=0.08)
        p.wash(m * ramp_x(200, 600, 0.0, 1.0) * ramp_y(top - rise, 704, 0.0, 1.0), NIGHTW, 0.35 * (col == PLUM), rim=0)
    # the pole and its crossarm, soft wet wood, darkest at the foot
    pole = p.soften(p.rough(p.poly([(538, 330), (552, 330), (556, 704), (534, 704)]), 0.8, 10, fine=0.3), 1.0)
    arm = p.soften(p.rough(p.poly([(490, 366), (604, 360), (604, 372), (490, 378)]), 0.6, 10, fine=0.3), 0.8)
    wood = np.clip(pole + arm, 0, 1)
    p.wash(wood, UMBER, 0.85, rim=1.0, rimw=1.3, flow=0.6, blotch=0.4)
    p.lift(pole * ramp_x(552, 536, 0.0, 1.0), 0.3)
    p.wash(wood * ramp_x(540, 556, 0.0, 1.0), NIGHTW, 0.6, rim=0)
    p.wash(pole * ramp_y(400, 704, 0.0, 1.0), PLUM, 0.4, rim=0)

    def wire(x0, y0, x1, y1, sag):
        return [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + sag * 4 * t * (1 - t)) for t in np.linspace(0, 1, 60)]
    wires = [wire(500, 374, -20, 500, 46), wire(566, 368, -20, 540, 60)]
    for w in wires:
        m = p.soften(p.stroke(w, 3.2, taper=False), 0.9) * np.clip(fade * 1.5, 0, 1) * ramp_x(0, 170, 0.0, 1.0)
        p.wash(m, PLUM, 0.6, rim=0.4, flow=0.5)
        p.wash(m, PAYNE, 0.35, rim=0)

    def on_wire(w, x):
        xs = [q[0] for q in w]
        ys = [q[1] for q in w]
        return float(np.interp(x, xs[::-1], ys[::-1]))

    def perched(x, y, s, f, sheen, lean=0.0, opening=False):
        # a starling sitting on the wire at (x, y), facing f (1 right, -1 left), s ~ 1 for about 12 units long
        c, sn = math.cos(lean), math.sin(lean)

        def T(pts):
            return [(x + f * (u * c - v * sn) * s, y + (f * u * sn * f + v * c) * s) for u, v in pts]
        body = [(4.6 * math.cos(a) - 0.5, -4.2 + 3.3 * math.sin(a) - 1.2 * math.cos(a)) for a in
                np.linspace(0, 2 * math.pi, 18, endpoint=False)]
        head = [(3.6 + 2.2 * math.cos(a), -7.8 + 2.1 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12,
                                                                                         endpoint=False)]
        beak = [(5.4, -8.6), (8.6, -7.8), (5.4, -7.0)]
        tail = [(-3.6, -2.4), (-8.0, 2.4), (-6.0, 3.0), (-2.0, -0.6)]
        whole = polys([T(body), T(head), T(beak), T(tail)])
        m = p.soften(whole, 0.35)
        p.wash(m, NIGHTW, 0.95, rim=0.6, flow=0.5)
        wing = polys([T([(-3.5, -6.0), (2.5, -7.2), (3.0, -4.8), (-4.5, -2.6)])])
        p.wash(p.soften(wing, 0.5) * m, PAYNE, 0.5, rim=0.3)
        if opening:                                  # about to go: the wing half open above the back
            ow = polys([T([(-1.5, -6.0), (-5.0, -13.5), (-1.0, -12.0), (2.5, -6.5)])])
            p.wash(p.soften(ow, 0.4), NIGHTW, 0.9, rim=0.5)
        if sheen is not None:                        # the starling's sheen on the breast
            br = polys([T([(1.0, -6.2), (4.4, -6.0), (3.6, -2.2), (0.6, -1.8)])])
            p.lift(p.soften(br, 0.9) * m, 0.4)
            p.wash(p.soften(br, 0.9) * m, sheen, 1.0, rim=0)

    def flying(x, y, s, f, up, col=NIGHTW, d=0.95):
        # a starling in the air: a short body, pointed wings raised (up) or swept down
        wy = -1 if up else 0.6

        def T(pts):
            return [(x + f * u * s, y + v * s) for u, v in pts]
        body = T([(-4.5, 0.2), (-1, -1.2), (4.2, -0.8), (5.6, -0.2), (4.0, 0.8), (-1, 1.2)])
        lw = T([(-3.2, 0.0), (-6.0, 4 * wy - 2.2), (-8.0, 9 * wy), (-2.6, 5 * wy + 1.2), (1.8, 0.6)])
        rw = T([(-0.8, 0.0), (4.4, 5 * wy - 2.4), (8.8, 10 * wy), (4.6, 5 * wy + 1.6), (3.2, 0.7)])
        tail = T([(-4.0, -0.4), (-7.2, -1.4), (-7.2, 1.4), (-4.0, 0.6)])
        m = p.soften(polys([body, lw, rw, tail]), 0.35)
        p.wash(m, col, d, rim=0.6, flow=0.5)

    # the row on the wires: denser toward the pole, sparse far off where the wire fades
    sheens = [TEAL, PLUM, None, None]
    for k, w in enumerate(wires):
        x = 170 + k * 24
        while x < 490 + k * 60:
            group = int(rng.choice([2, 3, 4]))          # little clusters with uneven bare wire between them
            for g in range(group):
                y = on_wire(w, x)
                fv = fade[min(H - 1, int(y * S)), min(W - 1, int(max(0, x) * S))]
                s = 0.55 + 0.85 * np.clip((x - 150) / 380, 0, 1)
                if fv > 0.35:
                    near = x > 430
                    lean = rng.uniform(-0.12, 0.12) + (0.3 if near and rng.uniform() < 0.5 else 0.0)
                    perched(x, y, s, -1 if rng.uniform() < 0.33 else 1, sheens[int(rng.integers(len(sheens)))], lean,
                            opening=False)
                x += rng.uniform(15, 20) * s
            x += rng.uniform(26, 64)
    for x, f in ((508, 1), (528, 1), (588, -1)):        # a few on the crossarm itself
        perched(x, 366 - (x - 490) * 0.05, 1.25, f, TEAL if f < 0 else None)
    # the flock (Josef, 2026-12-05: "remove the flock of small birds all together ... a small, more distributed
    # flock of birds from the larger designs"): a few dozen of the big flying starlings, loosely spread along one
    # sweep from the pole down across the wires toward the sun, a little smaller the further they are, none tiny
    path = spline([(505, 330), (450, 380), (390, 420), (340, 470), (300, 520), (280, 560), (290, 580)], 60)
    seg = np.hypot(np.diff([q[0] for q in path]), np.diff([q[1] for q in path]))
    cum = np.concatenate([[0], np.cumsum(seg)]) / seg.sum()
    placed = []
    tries = 0
    while len(placed) < 34 and tries < 20000:
        tries += 1
        u = rng.uniform() ** 0.9
        cx = float(np.interp(u, cum, [q[0] for q in path]))
        cy = float(np.interp(u, cum, [q[1] for q in path]))
        x, y = cx + rng.normal(0, 30), cy + rng.normal(0, 34)
        # none high above the pole, none knotted into the birds at the pole top, none on the sun
        if ((x < 482 and y < 360) or y < 312 or y > 600 or x > 530 or x < 170
                or (430 < x < 530 and 350 < y < 420 and rng.uniform() < 0.7) or math.hypot(x - sx, y - sy) < 50):
            continue
        s = (1.45 - 0.75 * u) * rng.uniform(0.9, 1.1)
        # spaced apart so each bird reads on its own; no clumps, no strays far off the sweep
        if any(math.hypot(x - qx, y - qy) < 9 * (s + qs) for qx, qy, qs in placed):
            continue
        placed.append((x, y, s))
    for x, y, s in placed:
        flying(x, y, s, 1 if rng.uniform() < 0.75 else -1, rng.uniform() < 0.5)
    p.finish()
    return p


def thread():
    """Pulling the Thread, wider, started over (Josef, 2026-12-05: the woven cloth was "just ugly"): a dyer's
    workshop. A pale warm wall; a wooden rod on a peg across the right half; hanging from it a row of hanks of
    hand-dyed yarn, each gathered at the rod, twisted a third of the way down and swelling into a full soft loop, and
    each dip-dyed in two colours that bloom into each other halfway: plum into pink, indigo into sky, madder into
    apricot, teal into sage, gold into lemon, ultramarine into turquoise, coral into blush. Their shadows fall warm on
    the wall; below them the dye has run into broad pools that bleed into one another; in the near corner a deep
    indigo dye vat."""
    p = Paper(seed=861)
    rng = np.random.default_rng(862)
    fade = bleed(320, 470, 300)
    sky(p, [RAW, APRICOT, VIOLET], [(0, 684, 0.6, 1.0, 0.32), (200, 684, 0.0, 1.0, 0.22), (560, 704, 0.0, 1.0, 0.2)],
        fade)
    # the shadowed back of the room behind the hanks, the page's dark
    dark = p.soften(p.rough(p.ellipse(470, 520, 150, 120), 10, 40, fine=0.4), 30) * fade
    p.wash(dark, UMBER, 0.55, rim=0.6, rimw=2, flow=0.6, blotch=0.3)
    p.wash(dark, PLUM, 0.25, rim=0)
    floor = p.soften(p.rough(p.poly([(-20, 640), (600, 632), (600, 704), (-20, 704)]), 3, 40, fine=0.4), 6) * fade
    p.wash(floor, RAW, 0.4, rim=0.6, flow=0.5, blotch=0.15)
    p.wash(floor * ramp_x(150, 600, 0.0, 1.0), UMBER, 0.55, rim=0.6, flow=0.5, blotch=0.15)
    rod_y = lambda x: 386 + 6 * math.sin(math.pi * (x - 210) / 390) - 10 * (x - 210) / 390    # a slight sag
    skeins = [  # x, width, length, top colour, foot colour
        (260, 30, 168, PLUM, PINK), (304, 60, 246, INDIGO, CERUL), (352, 40, 196, RUST, APRICOT),
        (404, 58, 230, TEAL, SAGE), (446, 30, 182, GOLDEN, LEMON), (494, 52, 224, CERUL, TURQ),
        (540, 40, 200, TERRA, APRICOT), (574, 32, 170, MAUVE, BLUSH)]
    masks = []
    for x, w, ln, c0, c1 in skeins:
        y0 = rod_y(x)
        sway = rng.uniform(-8, 8)
        prof = lambda t: 0.55 + 0.45 * smooth_(t, 0.0, 0.45) - 0.12 * smooth_(t, 0.6, 1.0)   # pinched, full, tail
        left, right = [], []
        for t in np.linspace(0, 1, 40):
            hw = w / 2 * prof(t)
            cx = x + sway * t ** 2
            left.append((cx - hw, y0 + ln * t))
            right.append((cx + hw, y0 + ln * t))
        foot = [(x + sway + w / 2 * prof(1) * (1 - 2 * u), y0 + ln + rng.uniform(-4, 12))      # a ragged tail
                for u in np.linspace(0, 1, 9)]
        cap = [(x + w / 2 * 0.55 * math.cos(a), y0 - 2 - 6 * math.sin(a)) for a in np.linspace(0, math.pi, 10)]
        m = p.soften(p.rough(p.poly(cap + left + foot + right[::-1]), 1.4, 14, fine=0.4), 1.6)
        masks.append((m, x, w, ln, y0, c0, c1, sway))
    # a second rod further back on the left, its hanks paler and smaller, half lost in the wall's warmth
    for x, w, ln, c0, c1 in ((140, 28, 130, TEAL, SAGE), (164, 38, 176, MUSTARD, LEMON), (214, 26, 120, ROSE, BLUSH),
                             (236, 36, 160, VIOLET, CERUL)):
        y0 = 430
        prof = lambda t: 0.55 + 0.45 * smooth_(t, 0.0, 0.45) - 0.12 * smooth_(t, 0.6, 1.0)
        left = [(x - w / 2 * prof(t), y0 + ln * t) for t in np.linspace(0, 1, 30)]
        right = [(x + w / 2 * prof(t), y0 + ln * t) for t in np.linspace(0, 1, 30)]
        foot = [(x + w / 2 * math.cos(a), y0 + ln + w * 0.3 * math.sin(a)) for a in np.linspace(math.pi, 0, 12)]
        m = p.soften(p.rough(p.poly(left + foot + right[::-1]), 1.4, 14, fine=0.4), 2.4) * np.clip(fade * 1.6, 0, 1)
        p.wash(m, c1, 0.4, rim=1.0, rimw=1.6, flow=0.6, blotch=0.15)
        p.wash(m * ramp_y(y0, y0 + ln * 0.6, 1.0, 0.0), c0, 0.5, rim=0.6, flow=0.6)
    back = p.soften(p.rough(p.poly([(90, 426), (290, 424), (290, 432), (90, 434)]), 0.6, 10), 1.2)
    p.wash(back * np.clip(fade * 1.6, 0, 1) * ramp_x(90, 170, 0.0, 1.0), UMBER, 0.55, rim=0.8)
    # the wall shadows, warm, to the right
    for m, *_ in masks:
        p.wash(p.soften(slide(m, 13, 8), 6) * fade, UMBER, 0.4, rim=0, flow=0.5)
    # the pools of dye, broad and bleeding into each other
    for m, x, w, ln, y0, c0, c1, sway in masks:
        px = x + sway + rng.uniform(-10, 14)
        if w < 50:
            continue
        pool = p.soften(p.rough(p.ellipse(px, 664, w * 1.3 + 20, 16), 6, 24, fine=0.4), 5) * fade
        p.lift(pool, 0.4)
        p.wash(pool, c1, 0.4, rim=1.2, rimw=2.0, flow=0.6, blotch=0.15)
        p.wash(pool * p.soften(p.ellipse(px, 666, w * 0.5, 7), 6), c0, 0.3, rim=0.4, flow=0.6)
    # the hanks: the foot colour first, then the top colour run down to meet it in a wet bloom
    for m, x, w, ln, y0, c0, c1, sway in masks:
        m = m * np.clip(fade * 2, 0, 1)
        p.lift(m, 0.85)
        p.wash(m, c1, 0.75, rim=1.2, rimw=1.5, flow=0.6, blotch=0.15)
        meet = y0 + ln * rng.uniform(0.42, 0.55)
        top = m * ramp_y(meet - 24, meet + 14, 1.0, 0.0)
        p.wash(top, c0, 1.6 if c0 == INDIGO else 1.1, rim=1.4, rimw=1.8, flow=0.7, blotch=0.4)   # pooled edge
        p.wash(m * ramp_y(y0, meet, 1.0, 0.0), c0, 0.4, rim=0)             # deepest at the top
        # the crease down the middle where the loop's two halves hang side by side
        cr = p.soften(p.stroke([(x, y0 + 2), (x + sway * 0.25, y0 + ln * 0.5), (x + sway, y0 + ln + w * 0.15)], 4,
                               taper=True), 2.0) * m
        p.wash(cr, c0, 0.45, rim=0)
        for k in range(7):                           # the strands: lighter and darker, gently crimped
            fx = x + (k - 3) / 3.4 * w * 0.4
            pts = [(fx + 1.2 * math.sin(yy / 9 + k) + sway * ((yy - y0) / ln) ** 2, yy)
                   for yy in np.linspace(y0 + 4, y0 + ln + 4, 40)]
            fib = p.soften(p.stroke(pts, 3.6, taper=True), 1.4) * m
            if k % 2:
                p.lift(fib, 0.22)
            else:
                p.wash(fib, c0, 0.2, rim=0)
        p.wash(m * ramp_x(x, x + w / 2 + 6, 0.0, 1.0), c0, 0.3, rim=0)    # the shade down its right side
    # the rod on its peg, over the tops of the hanks
    rod = p.soften(p.rough(p.poly([(212, rod_y(212) - 5)] + [(x, rod_y(x) - 5) for x in np.linspace(240, 600, 12)]
                                  + [(x, rod_y(x) + 5) for x in np.linspace(600, 240, 12)] + [(212, rod_y(212) + 5)]),
                           0.8, 10, fine=0.3), 1.0)
    peg = p.soften(p.rough(p.ellipse(212, rod_y(212) + 2, 9, 12), 0.8, 6), 1.0)
    wood = np.clip(rod + peg, 0, 1) * np.clip(fade * 2.5, 0, 1)
    p.wash(wood, SIENNA, 1.0, rim=1.0, rimw=1.3, flow=0.6, blotch=0.4)
    p.wash(wood * np.clip((Yw - (386 - 10 * (Xw - 210) / 390)) / 6 + 0.5, 0, 1), UMBER, 0.6, rim=0)
    spill = p.soften(p.rough(p.ellipse(244, 672, 40, 12), 4, 12, fine=0.5), 3)
    p.wash(spill, INDIGO, 0.55, rim=1.4, rimw=2, flow=0.7, blotch=0.5)
    p.finish()
    return p


def ripple():
    """Small Stones, wider: the earlier layout of this page restyled smooth (Josef, 2026-12-05: "I still wanted the
    three ripples, just smoothened out ... a re-styling of the previous layout, not the book cover layout"). The whole
    still pond from just above, teal deepening to indigo, a pale patch of reflected evening sky on the right; three
    stones thrown one after another, an old set wide and faint, a middle one gone quiet and the newest bright and
    close, spreading through each other; three ginkgo leaves riding the crests. Painted like the cover: big soft
    washes with no hard glaze edges, every ring one continuous blurred band. No shore: only the water."""
    from metaphor import ring
    p = Paper(seed=571)
    rng = np.random.default_rng(572)
    corner = 1 - (1 - ramp_x(470, 540, 0.0, 1.0)) * (1 - ramp_y(350, 420, 0.0, 1.0))      # the title's block stays bare
    q = p.soften(np.clip(bleed(300, 460, 200) * 1.15, 0, 1) * corner, 30)
    # the water: a smooth teal ground deepening down the page, no blotch
    for col, d, y0, y1 in ((TEAL, 0.6, 300, 500), (ULTRA, 0.4, 400, 640), (INDIGO, 0.4, 520, 720)):
        p.wash(q * ramp_y(y0, y1, 0.0, 1.0) if col != TEAL else q, col, d, rim=0, flow=0.2, blotch=0.0)
    # the earlier page's glazes, kept where they were but blurred into soft clouds in the water
    for cx_, cy_, rx_, ry_, glz in ((150, 430, 210, 70, ((TEAL, 0.25),)),
                                    (340, 520, 240, 70, ((SLATE, 0.2), (ULTRA, 0.1))),
                                    (560, 520, 120, 95, ((ULTRA, 0.22),)),
                                    (200, 650, 190, 52, ((ULTRA, 0.4),)),
                                    (450, 630, 180, 70, ((INDIGO, 0.55),)),
                                    (545, 672, 95, 42, ((INDIGO, 0.4),))):              # the dark anchor
        m = p.soften(p.ellipse(cx_, cy_, rx_, ry_), 34) * q
        for col, d_ in glz:
            p.wash(m, col, d_, rim=0, flow=0.2, blotch=0.0)
    skyw = p.soften(p.ellipse(538, 392, 62, 22), 14) * q                               # reflected sky, soft
    p.lift(skyw, 0.5)
    p.wash(skyw, RAW, 0.1, rim=0, flow=0.2, blotch=0.0)
    calm = q * (1 - 0.85 * skyw)
    # the oldest rings may run higher up the right than the water's tint, as they did on the earlier page
    high = p.soften(np.clip(bleed(260, 410, 240) * 1.2, 0, 1) * corner, 24) * (1 - 0.85 * skyw)
    sq = 0.78
    sets = [(500, 430, 70, 340, 0.9, False),                                        # the oldest: wide, faint
            (196, 502, 28, 110, 0.95, False),                                       # a smaller one, gone quiet
            (380, 590, 8, 200, 1.5, True)]                                          # the newest, bright
    for n_, (cx, cy, r0, rmax, strength, new) in enumerate(sets):
        mask = high if n_ == 0 else calm
        ang = np.arctan2((Yw - cy) / sq, Xw - cx)
        litv = np.cos(ang + 0.75 * math.pi)                                            # 1 on the upper left
        rad = r0
        while rad < rmax:
            w = 2.0 + rad * 0.08
            amp = math.exp(-rad / 200) * strength
            k1, k2 = rng.integers(2, 4), rng.uniform(0, 2 * math.pi)
            # one continuous soft band, only gently stronger and weaker round its circle
            brk = (0.8 + 0.2 * np.sin(k1 * ang + k2)) if rad > 30 else 1.0
            crest = p.soften(np.clip(ring(cx, cy, rad, w, sq) * 1.6, 0, 1), 1.8 + w * 0.6) * brk * mask
            trough = p.soften(np.clip(ring(cx, cy, rad - w * 1.5, w * 1.1, sq) * 1.6, 0, 1), 1.8 + w * 0.55) * brk * mask
            p.wash(trough, INDIGO, 0.7 * amp + 0.06, rim=0, flow=0.2, blotch=0.0)
            if new:
                p.lift(crest * (0.55 + 0.45 * litv), 0.6 * amp + 0.06)                # lit where it faces the light
            else:
                p.lift(crest, 0.45 * amp + 0.04)
                p.wash(crest, TEAL, 0.2 * amp, rim=0, flow=0.2, blotch=0.0)
            rad = rad * rng.uniform(1.3, 1.5) + rng.uniform(2, 6)
    cx, cy = sets[2][0], sets[2][1]                                                 # where the newest stone went in
    p.lift(p.soften(p.ellipse(cx, cy, 18, 14), 9) * q, 0.55)
    p.lift(p.soften(p.ellipse(cx, cy, 8, 6.5), 3.5) * q, 0.55)

    def ginkgo(lx, ly, rot, sc):
        cr, sr = math.cos(rot), math.sin(rot)

        def R(u, v):
            return (lx + (u * cr - v * sr) * sc, ly + (u * sr + v * cr) * sc)
        fan = [R(0, 0)] + [R(20 * math.cos(a), -17 * math.sin(a)) for a in np.linspace(math.radians(20),
                                                                                       math.radians(160), 14)]
        notch = p.rough(p.poly([R(0, -6), R(-3, -17), R(3, -17)]), 0.2, 2)
        lf = p.rough(p.poly(fan), 0.6, 4, fine=0.4) * (1 - notch)
        stem = p.rough(p.stroke([R(0, 0), R(3, 9), R(8, 13)], 1.1 * sc, taper=False), 0.1, 2)
        lm = p.soften(np.clip(np.maximum(lf, stem), 0, 1), 0.6)
        p.wash(p.soften(slide(lm, 3, 4), 3) * (1 - lm), NIGHTW, 0.4, rim=0)
        p.lift(p.soften(lm, 4) * (1 - lm), 0.2)
        p.lift(lm, 0.9)
        p.wash(lm, MUSTARD, 1.15, rim=0.9, flow=0.5)
        p.wash(lm * ramp_x(lx - 18 * sc, lx + 18 * sc, 0.0, 1.0), SIENNA, 0.5, rim=0)
        for a in np.linspace(math.radians(35), math.radians(145), 6):
            p.wash(p.soften(p.stroke([R(0, -1), R(17 * math.cos(a), -14 * math.sin(a))], 0.5, taper=False), 0.2) * lf,
                   SIENNA, 0.5, rim=0)
    for gx, gy, sc, rot in ((215, 446, 0.8, -0.9), (452, 428, 0.9, 0.5), (468, 556, 1.1, -0.15)):
        ginkgo(gx, gy, rot, sc)
    p.finish()
    return p


SCENES = {"rain": rain, "flock": flock, "thread": thread, "ripple": ripple}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/page-{name}.png")
        p.save(f"out/page-{name}-sm.png", (285, 342))
