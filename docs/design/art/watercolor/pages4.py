"""Watercolour title pages, the next three (Josef, 2026-12-05: "take the next 3 ... some will be beautiful by expanding
like the cranes ... some will be nicer simple and expanded like the umbrellas"). Same principles as pages3.py: the
cover's place or idea opened up; 570 x 684 world units at 2 px; the text corner (x 0-470, y 0-350) left as paper, the
art climbing on the right; big wet patches, no fine lines, no specks.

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
from paint import warped
from abstract import (ULTRA, CERUL, PAYNE, SIENNA, RAW, ROSE, SAP, UMBER, TERRA, VIOLET, APRICOT, SAGE, TEAL,
                      CYPRESS, MAUVE, LEMON)
from abstract2 import INDIGO, BLUSH, PINK, GOLDEN, TURQ, SLATE, CORAL
from covers import spline
from still import PLUM, RUST, CREAMW
from metaphor import NIGHTW
from metaphor2 import polys
from pages3 import slide


def disc(p, x, y, r, col, d, fade=1.0, lift=0.5):
    """A light out of focus: a soft round wet bloom with its pigment pooled at the rim."""
    m = p.soften(p.rough(p.ellipse(x, y, r, r), 0.6 + r * 0.03, 8, fine=0.3), 1.0 + r * 0.04) * fade
    p.lift(m, lift)
    p.wash(m, col, d, rim=1.1, rimw=1.5, flow=0.6, blotch=0.35)
    return m


def rain():
    """Waiting It Out, wider: looking out through a rainy window at dusk. Beyond the glass a whole street gone soft:
    the deep blue evening bleeding up the right side; dark blocks of buildings with their windows blurred into warm
    squares; a row of street lamps going away from us, each a soft golden disc, big and near on the right, small far
    off; a lit shop window glowing apricot on the left; cars' tail lights and headlights as pairs of coral and gold
    discs on the wet road, each pulled down into a long soft reflection. On the glass, big beads of rain and a few
    running down. In front, the dark sill with a mug on it, its steam rising."""
    p = Paper(seed=811)
    rng = np.random.default_rng(812)
    fade = bleed(300, 450, 210)
    sky(p, [INDIGO, ULTRA, TEAL, NIGHTW], [(0, 684, 0.6, 1.0, 1.0), (0, 684, 0.7, 0.4, 0.45),
                                           (380, 684, 0.0, 1.0, 0.35), (480, 684, 0.0, 1.0, 0.5)], fade)
    # the last light low over the street, a warm haze where the road goes away
    haze = p.soften(p.ellipse(250, 520, 170, 70), 50) * fade
    p.lift(haze, 0.3)
    p.wash(haze, APRICOT, 0.3, rim=0)
    # the buildings: soft dark blocks on both sides, going away toward the haze
    for x0, x1, top, d in [(500, 600, 320, 0.6), (440, 520, 380, 0.5), (380, 450, 440, 0.4), (330, 392, 476, 0.3),
                           (190, 300, 452, 0.35),
                           (-20, 110, 440, 0.45), (100, 190, 470, 0.35)]:
        b = p.soften(p.rough(p.poly([(x0, top), (x1, top + 4), (x1, 600), (x0, 600)]), 5, 24, fine=0.4), 9) * fade
        p.wash(b, NIGHTW, d, rim=0.6, rimw=1.6, flow=0.6, blotch=0.4)
        # its windows, blurred into small warm squares
        for _ in range(int((x1 - x0) * (600 - top) / 900)):
            wx, wy = rng.uniform(x0 + 8, x1 - 8), rng.uniform(top + 10, 540)
            if rng.uniform() < 0.45:
                continue
            s = rng.uniform(4, 7) * (1 + 0.4 * (x0 > 460))
            w_ = p.soften(p.rough(p.poly([(wx - s, wy - s), (wx + s, wy - s), (wx + s, wy + s * 1.2),
                                          (wx - s, wy + s * 1.2)]), 0.8, 4), 2.4) * fade
            p.lift(w_, 0.4)
            p.wash(w_, str(rng.choice([GOLDEN, APRICOT, LEMON, CORAL])), 0.55, rim=0.6, flow=0.5)
    # the shop window on the left, a big glow
    shop = p.soften(p.rough(p.poly([(20, 500), (150, 494), (150, 580), (20, 586)]), 2, 14, fine=0.4), 6) * fade
    p.lift(shop, 0.6)
    p.wash(shop, APRICOT, 0.7, rim=0.9, rimw=1.6, flow=0.6, blotch=0.4)
    p.wash(shop * ramp_y(494, 586, 0.0, 1.0), CORAL, 0.35, rim=0)
    for x, col in ((50, PLUM), (104, INDIGO)):                     # two shoppers inside, soft shapes, no detail
        sh = p.soften(p.rough(p.ellipse(x, 556, 12, 30), 2, 8), 3) * shop
        p.wash(sh, col, 0.5, rim=0.4, flow=0.5)
    # the wet road: darker and glossier toward us
    road = p.soften(p.rough(p.poly([(-20, 590), (600, 584), (600, 704), (-20, 704)]), 3, 30, fine=0.4), 6) * fade
    p.lift(road, 0.3)
    p.wash(road, VIOLET, 0.5, rim=0.6, flow=0.6, blotch=0.4)
    p.wash(road * ramp_y(590, 700, 0.0, 1.0), INDIGO, 0.45, rim=0)

    def reflection(x, y, r, col, d, length):
        # a light's reflection on the wet road: pulled straight down, wobbling, paling as it goes
        pts = [(x, y + r * 0.6)] + [(x + rng.uniform(-2, 2), y + r * 0.6 + length * t) for t in (0.3, 0.6, 1.0)]
        m = p.soften(p.rough(p.stroke(pts, max(15, r * 1.5), taper=True), 1.2, 6, fine=0.3), 4 + r * 0.1)
        m = m * ramp_y(y, y + length, 1.0, 0.15) * fade
        p.lift(m, 0.35)
        p.wash(m, col, d, rim=0.4, flow=0.6, blotch=0.4)

    # the street lamps going away along the right side, each with its pool of reflection
    for x, y, r in [(520, 400, 40), (452, 448, 24), (404, 476, 15), (372, 494, 9), (352, 504, 5)]:
        if r > 6:
            reflection(x, y, r, GOLDEN, 0.5, 600 - y + 50 * r / 40 + 20)
        disc(p, x, y, r, GOLDEN, 0.8 if r < 40 else 0.9, fade)
    p.lift(p.soften(p.ellipse(520, 400, 70, 60), 30) * fade, 0.25)
    p.wash(p.soften(p.ellipse(520, 400, 70, 60), 30) * fade, APRICOT, 0.25, rim=0)
    for x, y, r in [(236, 478, 14)]:                                  # one on the far side, dimmer
        disc(p, x, y, r, APRICOT, 0.55, fade)
    # the cars: tail lights coral going away on the right lane, headlights gold coming toward us on the left
    for x, y, r, sep, col in [(338, 572, 9, 40, RUST), (440, 598, 16, 70, RUST), (118, 604, 17, 64, LEMON)]:
        for dx in (-sep / 2, sep / 2):
            if r > 7:
                reflection(x + dx, y, r, col, 0.5, 50 + r * 3)
            disc(p, x + dx, y, r, col, 0.85, fade, lift=0.6)
    # loose bokeh over everything beyond the glass: soft overlapping discs, warmest low on the right
    for _ in range(6):
        x, y = rng.normal(300, 120), rng.normal(530, 40)
        if not (-20 < x < 600 and 360 < y < 680):
            continue
        r = rng.uniform(16, 30)
        disc(p, x, y, r, str(rng.choice([GOLDEN, CORAL, TURQ, APRICOT, PINK, GOLDEN])), rng.uniform(0.25, 0.4),
             fade, lift=0.25)
    # on the glass: big flat beads of rain, a lifted body with a dark lower lip; none in the text corner
    for _ in range(60):
        x, y = rng.uniform(0, 570), rng.uniform(340, 620)
        fv = fade[min(H - 1, int(y * S)), min(W - 1, int(x * S))]
        if fv < 0.7 or rng.uniform() < 0.88:
            continue
        r = rng.uniform(6, 10)
        drop = p.soften(p.rough(p.ellipse(x, y, r * 0.85, r), 0.6, 4), 1.2)
        p.lift(drop, 0.25)
        p.wash(drop, CERUL, 0.2, rim=0.8, rimw=1.4, flow=0.5)
        p.lift(p.soften(p.ellipse(x - r * 0.3, y - r * 0.35, r * 0.35, r * 0.3), 1.0) * drop, 0.3)
    for x0, y0, ln in ((470, 360, 60), (250, 452, 40)):
        run = p.soften(p.rough(p.stroke([(x0, y0), (x0 + 2, y0 + ln * 0.5), (x0 - 1, y0 + ln)], 10, taper=True),
                               0.8, 6), 2.4)
        p.lift(run, 0.25)
        p.wash(run, CERUL, 0.2, rim=0.6)
    # the sill in front, dark, and the mug on it with its steam
    sill = p.soften(p.rough(p.poly([(-20, 626), (200, 622), (600, 616), (600, 704), (-20, 704)]), 3, 24, fine=0.4), 2.4)
    p.lift(sill, 0.8)
    p.wash(sill, SIENNA, 0.8, rim=0.6, rimw=1.4, flow=0.4, blotch=0.12)
    p.wash(sill * ramp_y(616, 634, 1.0, 0.0), UMBER, 0.5, rim=0)
    p.wash(sill * ramp_y(634, 660, 0.0, 1.0), UMBER, 0.8, rim=0)
    p.wash(sill * ramp_y(650, 700, 0.0, 1.0), NIGHTW, 0.5, rim=0)
    # the window's frame on the left, the page's darkest corner
    frame = p.soften(p.rough(p.poly([(-20, 470), (34, 474), (40, 704), (-20, 704)]), 3, 20, fine=0.4), 5)
    p.wash(frame * ramp_y(440, 560, 0.0, 1.0), NIGHTW, 0.9, rim=0.6, flow=0.6, blotch=0.3)
    mx, my = 190, 632
    K = 1.4
    mug = p.soften(p.rough(p.poly([(mx - 24 * K, my - 52 * K), (mx + 24 * K, my - 52 * K), (mx + 22 * K, my - 4 * K),
                                   (mx + 16 * K, my + 2 * K), (mx - 16 * K, my + 2 * K), (mx - 22 * K, my - 4 * K)]),
                           0.7, 6, fine=0.3), 0.8)
    handle = p.soften(p.rough(p.stroke(spline([(mx + 22 * K, my - 42 * K), (mx + 38 * K, my - 36 * K),
                                                (mx + 38 * K, my - 20 * K), (mx + 22 * K, my - 14 * K)], 10), 7 * K,
                                       taper=False), 0.4, 4), 0.6)
    handle = np.clip(handle - p.soften(p.ellipse(mx + 28 * K, my - 28 * K, 6 * K, 7 * K), 0.6), 0, 1)
    m_all = np.clip(mug + handle, 0, 1)
    p.wash(p.soften(np.clip(slide(m_all, 16, 2) - m_all, 0, 1), 4) * ramp_y(600, 650, 0.0, 1.0), NIGHTW, 0.5, rim=0)
    p.lift(m_all, 0.85)
    p.wash(m_all, TERRA, 0.8, rim=1.1, rimw=1.3, flow=0.6, blotch=0.4)
    p.wash(m_all * ramp_x(mx - 24 * K, mx + 30 * K, 0.0, 1.0), RUST, 0.6, rim=0)    # lit from the street, left
    p.wash(m_all * ramp_x(mx + 4 * K, mx + 40 * K, 0.0, 1.0), NIGHTW, 0.45, rim=0)
    rim_ = p.soften(p.ellipse(mx, my - 52 * K, 23 * K, 4 * K), 0.8)
    p.wash(rim_, NIGHTW, 0.5, rim=0.4)
    steam = np.maximum(
        p.soften(p.stroke(spline([(mx - 4, my - 74), (mx - 14, my - 96), (mx + 2, my - 120), (mx - 6, my - 146)], 16),
                          20, taper=True), 9),
        p.soften(p.stroke(spline([(mx + 14, my - 76), (mx + 24, my - 98), (mx + 14, my - 122)], 12), 14, taper=True),
                 8))
    steam = steam * ramp_y(my - 150, my - 90, 0.2, 1.0)
    p.lift(steam, 0.5)
    p.wash(steam, CREAMW, 0.2, rim=0)
    p.finish()
    return p


def flock():
    """Changing Course, wider: dusk over the marsh, kept simple. A wide sky of lavender, rose and apricot bleeding into
    the page, long soft streaks of cloud lying across it, the low sun on the right sinking into the marsh; a flat line
    of water holding the sky and the sun's reflection; a soft dark band of reeds along the bottom, a few clumps standing
    taller. Across the sky the murmuration, much bigger than on the cover: one great ribbon of birds rising from the
    lower left, swelling and folding over itself on the right, deep where it folds and thin and loose at its tail, a
    small second flock breaking away above it."""
    p = Paper(seed=821)
    rng = np.random.default_rng(822)
    fade = bleed(250, 420, 330)
    sky(p, [VIOLET, ROSE, APRICOT, LEMON], [(0, 684, 0.6, 0.3, 0.45), (250, 684, 0.2, 1.0, 0.5),
                                            (420, 684, 0.0, 1.0, 0.55), (520, 640, 0.0, 1.0, 0.3)], fade)
    for cx, cy, rx, ry, col, d in ((560, 200, 90, 40, VIOLET, 0.3), (540, 280, 110, 34, ROSE, 0.25),
                                   (560, 340, 120, 30, MAUVE, 0.25),
                                   (300, 430, 260, 22, ROSE, 0.3), (380, 556, 240, 26, APRICOT, 0.3),
                                   (420, 566, 180, 16, MAUVE, 0.2)):
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), 6, 40, fine=0.4), 5) * fade
        p.wash(m, col, d, rim=0.7, rimw=1.4, flow=0.6, blotch=0.3)
    sx, sy = 380, 612
    p.lift(p.soften(p.ellipse(sx, sy, 110, 70), 50) * fade, 0.4)
    sun = p.soften(p.rough(p.ellipse(sx, sy, 24, 24), 1.0, 8), 3.5)
    p.lift(sun, 0.75)
    p.wash(sun, LEMON, 0.6, rim=0.6)
    # the water: a flat line holding the sky, the sun drawn down into it
    hz = 618
    water = p.soften(p.rough(p.poly([(-20, hz), (600, hz - 2), (600, 650), (-20, 652)]), 0.8, 30, fine=0.3), 1.0)
    p.lift(water, 0.5)
    p.wash(water, ROSE, 0.4, rim=0.6, flow=0.6, blotch=0.3)
    p.wash(water * ramp_x(300, 560, 0.0, 1.0), APRICOT, 0.35, rim=0)
    p.wash(water * ramp_y(hz, 650, 0.0, 1.0), VIOLET, 0.35, rim=0)
    glint = p.soften(p.rough(p.poly([(sx - 30, hz + 2), (sx + 30, hz + 2), (sx + 16, 650), (sx - 16, 650)]), 3, 5), 5) * water
    p.lift(glint, 0.6)
    p.wash(glint, LEMON, 0.5, rim=0)
    # the reeds: a soft dark band, a few clumps standing taller, all wet patches, no single stalks
    back = [(x, 634 - 3 * math.sin(x / 41 + 2) - 2 * math.sin(x / 13)) for x in np.linspace(-20, 600, 120)]
    bk = p.soften(p.rough(p.poly(back + [(600, 704), (-20, 704)]), 3, 30, fine=0.5), 3)
    p.wash(bk, MAUVE, 0.6, rim=1.0, rimw=1.5, flow=0.6, blotch=0.4)
    top = [(x, 648 - 56 * math.exp(-((x - 570) / 60) ** 2) - 2 * math.sin(x / 31) - 1.5 * math.sin(x / 11 + 1))
           for x in np.linspace(-20, 600, 160)]
    reeds = p.soften(p.rough(p.poly(top + [(600, 704), (-20, 704)]), 3, 30, fine=0.5), 3)
    p.wash(reeds, PLUM, 0.85, rim=1.0, rimw=1.5, flow=0.6, blotch=0.4)
    p.wash(reeds * ramp_y(610, 690, 0.0, 1.0), NIGHTW, 0.85, rim=0)
    # the murmuration: D is how thick the flock is along its ribbon
    path = np.array(spline([(120, 520), (190, 506), (260, 486), (330, 450), (390, 412), (446, 392), (500, 398),
                            (536, 424), (532, 462), (494, 476), (458, 458), (452, 430), (470, 404), (500, 398)], 50))
    D = np.zeros((H, W), np.float32)
    n = len(path)
    for i, (x, y) in enumerate(path):
        u = i / (n - 1)
        w = 3 + 24 * math.sin(math.pi * u ** 0.55) ** 1.4 * (1 + 0.35 * math.sin(u * 9.1 + 0.4))
        D = np.maximum(D, np.exp(-((Xw - x) ** 2 + (Yw - y) ** 2) / (2 * w * w)).astype(np.float32)
                       * (0.2 + 0.8 * math.sin(math.pi * u ** 0.55) ** 1.5))
    for bx, by, rx, ry, k in ((488, 428, 42, 30, 1.0), (430, 404, 20, 12, 0.6), (510, 330, 22, 10, 0.45),
                              (540, 318, 10, 6, 0.35)):     # the folds, and the breakaway
        D = np.maximum(D, (k * np.exp(-((Xw - bx) ** 2 / (2 * rx * rx) + (Yw - by) ** 2 / (2 * ry * ry))))
                       .astype(np.float32))
    spine = np.array(spline([(150, 512), (240, 488), (320, 456), (400, 418), (470, 404), (510, 420)], 30))
    for x, y in spine:
        D = np.maximum(D, (0.9 * np.exp(-((Xw - x) ** 2 + (Yw - y) ** 2) / (2 * 9.0 ** 2))).astype(np.float32))
    D = np.clip(D * (0.85 + 0.3 * warped(30 * S, 78)), 0, 1)
    birds = []
    for _ in range(140000):
        x, y = rng.uniform(0, 570), rng.uniform(280, 620)
        dv = D[min(H - 1, int(y * S)), min(W - 1, int(x * S))]
        if dv < 0.12 or rng.uniform() > 0.55 * dv ** 2.4:
            continue
        r = rng.uniform(0.7, 1.25)
        t = rng.uniform(-0.35, 0.35)
        c, s_ = math.cos(t), math.sin(t)

        def P(u, v):
            return (x + (u * c - v * s_) * r, y + (u * s_ + v * c) * r)
        lift_ = rng.uniform(-0.6, 0.4)
        birds.append([P(-2.0, lift_), P(-0.9, -0.1), P(0, 0.35), P(0.9, -0.1), P(2.0, lift_), P(0.8, 0.35),
                      P(0, 0.75), P(-0.8, 0.35)])
    bm = polys(birds)
    p.wash(p.soften(bm, 0.3), PAYNE, 0.85, rim=0.2, flow=0.4)
    p.wash(p.soften(bm, 0.3) * np.clip(D * 1.5, 0, 1), NIGHTW, 0.35, rim=0)
    p.finish()
    return p


def thread():
    """Pulling the Thread, wider: a corner of woven cloth low on the left, its warp deep indigo and its weft the
    cover's blues, teals and terracotta, over and under; to the right the weft comes undone, each thread leaving the
    cloth and rising in loose wavy ribbons up the right side of the page, wetter and paler as they go; one terracotta
    thread pulled furthest, curling up high on the right. A pale warm ground bleeds in under it all."""
    p = Paper(seed=831)
    rng = np.random.default_rng(832)
    fade = bleed(300, 450, 340)
    sky(p, [RAW, APRICOT, TEAL], [(0, 684, 0.5, 1.0, 0.35), (250, 684, 0.0, 1.0, 0.25), (520, 684, 0.0, 1.0, 0.14)],
        fade)
    cols = [ULTRA, TEAL, TERRA, CERUL, INDIGO, TEAL, TERRA, ULTRA]

    def ribbon(pts, w, col, d, m_extra=1.0, strands=False):
        body = p.soften(p.rough(p.stroke(pts, w, taper=False), 0.8, 10, fine=0.4), w * 0.1) * m_extra
        p.wash(body, col, d, rim=1.2, rimw=1.6, flow=0.7, blotch=0.4)
        if strands:                                      # a darker strand settling inside the ribbon
            off = rng.uniform(-w * 0.25, w * 0.25)
            st = p.soften(p.rough(p.stroke([(x, y + off) for x, y in pts], rng.uniform(2.2, 3.2), taper=False),
                                  0.5, 5), 0.8)
            p.wash(st * body, col, d * 0.6, rim=0.3, flow=0.6)
        return body

    # the cloth: x 0..edge(y), y 596..704, its right edge ragged where it comes undone
    top, pitch_x, pitch_y = 556, 36, 28
    rows = list(np.arange(top + 8, 704, pitch_y))
    edge = [250 + 36 * math.sin(j * 1.9) + 22 * j for j in range(len(rows))]   # the weave ends unevenly
    warps = list(np.arange(10, 420, pitch_x))
    sag = [(x, top - 6 + 10 * math.sin(x / 70 + 0.6) + 4 * math.sin(x / 23)) for x in np.linspace(-20, 230, 30)]
    cloth = p.soften(p.rough(p.poly(sag + [(edge[j] + 10, r) for j, r in enumerate(rows)] +
                                    [(edge[-1] - 10, 704), (-20, 704)]), 5, 20, fine=0.5), 5)
    cloth = p.soften(cloth, 6) * ramp_x(150, 330, 1.0, 0.35) * ramp_y(top - 40, top + 10, 0.0, 1.0)   # frays, feathers
    p.wash(cloth, RAW, 0.7, rim=0.6, flow=0.6, blotch=0.4)
    p.wash(cloth, TEAL, 0.25, rim=0, flow=0.6, blotch=0.4)
    warp_m = []
    for k, x in enumerate(warps):
        m = ribbon([(x + rng.uniform(-1, 1), top - 40 + rng.uniform(0, 30)), (x + rng.uniform(-4, 4), 630), (x, 708)],
                   rng.uniform(34, 42),
                   INDIGO if k % 2 else ULTRA, 0.6, cloth, strands=False)
        warp_m.append(m)
    # the weft: each row woven over and under across the cloth, then leaving it at the edge and rising loose
    for j, ry in enumerate(rows):
        col = cols[j % len(cols)]
        ex = edge[j]
        rise = 250 + j * 46 + rng.uniform(-20, 20)       # how high this thread climbs at the right edge
        amp, lam, ph = rng.uniform(8, 20), rng.uniform(90, 160), rng.uniform(0, 6.3)
        pts = []
        for x in np.linspace(-20, 620, 160):
            t = np.clip((x - ex) / (600 - ex), 0, 1)
            y = ry + (rise - ry) * (t ** 1.3) + amp * t * math.sin(2 * math.pi * x / lam + ph)
            pts.append((x, y))
        wj = 30 if j == len(rows) - 1 else rng.uniform(18, 28)
        body = ribbon(pts, wj, INDIGO if j == len(rows) - 1 else col, 0.8, np.clip(fade * 1.6, 0, 1))
        # over and under: where the warp should lie on top, paint the warp again over this row
        for k, x in enumerate(warps):
            if x > ex - 6 or (k + j) % 2:
                continue
            cell = p.soften(p.rough(p.poly([(x - 17, ry - 14), (x + 17, ry - 14), (x + 17, ry + 14), (x - 17, ry + 14)]),
                                    1.4, 8), 2.4) * body
            p.lift(cell, 0.55)
            p.wash(cell, INDIGO if k % 2 else ULTRA, 0.75, rim=0.8, flow=0.6, blotch=0.4)
    # a few loose threads drifting free above, paler, not from the cloth
    for j in range(2):
        y0, y1 = 520 + j * 40, 230 + j * 60
        amp, lam, ph = rng.uniform(10, 22), rng.uniform(100, 180), rng.uniform(0, 6.3)
        pts = [(x, y0 + (y1 - y0) * ((x - 240) / 380) + amp * math.sin(2 * math.pi * x / lam + ph))
               for x in np.linspace(240, 620, 100)]
        ribbon(pts, rng.uniform(18, 24), cols[(j + 3) % len(cols)], 0.45, fade * ramp_x(240, 330, 0.0, 1.0))
    # the dark anchor: a deep indigo pool where the weave comes apart
    pool = p.soften(p.rough(p.ellipse(290, 604, 50, 34), 6, 20, fine=0.4), 7)
    p.wash(pool, INDIGO, 0.6, rim=1.0, rimw=1.6, flow=0.6, blotch=0.4)
    # the pulled thread: terracotta, from inside the cloth curling up high on the right
    pull = spline([(150, 612), (250, 606), (350, 580), (420, 520), (466, 452), (516, 400), (546, 330), (544, 250),
                   (530, 190), (544, 130)], 30)
    pm = p.soften(p.rough(p.stroke(pull, 19, taper=False), 0.8, 10, fine=0.4), 2) * np.clip(fade * 2, 0, 1)
    pm = pm * ramp_y(120, 260, 0.2, 1.0)                           # its loose end fading out
    p.lift(pm, 0.7)
    p.wash(pm, RUST, 0.9, rim=1.0, flow=0.7, blotch=0.4)
    p.wash(pm * ramp_y(300, 600, 1.0, 0.0), CORAL, 0.35, rim=0)
    p.finish()
    return p


SCENES = {"rain": rain, "flock": flock, "thread": thread}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/page-{name}.png")
        p.save(f"out/page-{name}-sm.png", (285, 342))
