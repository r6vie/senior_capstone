"""Story covers, three more directions (Josef, 2026-12-05: "come up with 3 new directions"). Same rules as the
rest: big flat wet patches, one place for the eye, the title's corner kept calm, nothing drawn in fine line.

  bloom      coming into bloom: a peony seen from above, its petals overlapping wet washes, opening low on the right
  crossroads choosing a path: a meadow from above, two worn paths crossing in warm light low on the right
  rain       waiting it out: rain on a window at dusk, the lights beyond blurred into soft wet discs

python3 metaphor4.py [bloom|crossroads|rain ...] -> out/<name>-xl.png and out/<name>-sm.png"""
import math
import sys
import numpy as np
sys.path.insert(0, ".")
from paint import Paper, ramp_y, ramp_x, S, W, H
from abstract import (ULTRA, CERUL, PAYNE, SIENNA, RAW, ROSE, SAP, OLIVE, UMBER, TERRA, VIOLET, APRICOT, SAGE, TEAL,
                      CYPRESS, MAUVE, LEMON, Xw, Yw, sky)
from abstract2 import INDIGO, CORAL, BLUSH, PINK, TURQ, SLATE, GOLDEN
from still import slide, PLUM, MUSTARD, CREAMW
from metaphor import NIGHTW, spline, patches
from metaphor2 import quiet, quiet_at, polys


def lobe(cx, cy, a, r0, r1, w, k=28):
    """A petal: a rounded oval running outward from radius r0 to r1 along angle a, w wide."""
    mr, hr = (r0 + r1) / 2, (r1 - r0) / 2
    c, s_ = math.cos(a), math.sin(a)
    pts = []
    for t in np.linspace(0, 2 * math.pi, k, endpoint=False):
        u, v = mr + hr * math.cos(t), w * math.sin(t) * (0.75 + 0.25 * math.cos(t))   # wider at the tip
        pts.append((cx + u * c - v * s_, cy + u * s_ + v * c))
    return pts


def bloom():
    """Coming into Bloom: a single peony seen from above, filling the lower right; its outer petals big pale blush
    washes, deepening ring by ring to pink and plum at the heart, each petal its own wet patch with a pooled edge and
    the overlaps darker; gold at its centre; two leaves and a bud in sage at the edges; the paper round it pale
    cream and sage, open in the title's corner."""
    p = Paper(seed=611)
    sky(p, [SAGE, CREAMW, APRICOT], [(0, 344, 0.1, 0.5, 0.35), (0, 344, 0.4, 0.0, 0.2), (200, 344, 0.0, 0.6, 0.25)])
    rng = np.random.default_rng(612)
    cx, cy = 178, 300
    patches(p, [(60, 300, 100, 70, SAGE, 0.3), (220, 160, 60, 80, BLUSH, 0.25)])
    ground = p.soften(p.rough(np.clip(ramp_y(150, 260, 0.0, 1.0) + ramp_x(150, 236, 0.0, 0.9) * ramp_y(80, 200, 0.0, 1.0),
                                      0, 1), 6, 40), 6)
    p.wash(ground, BLUSH, 0.35, rim=0.6, rimw=2, flow=0.6, blotch=0.4)
    p.wash(ground * ramp_y(200, 344, 0.0, 1.0), SAGE, 0.25, rim=0, flow=0.6)
    # a second flower, half off the lower left, much paler, so the eye still goes to the first
    for k in range(6):
        a = k * math.pi / 3 + 0.3
        m = p.soften(p.rough(p.poly(lobe(14, 340, a, 6, 54, 20)), 1.6, 12, fine=0.4), 1.0)
        p.wash(m, BLUSH, 0.35, rim=0.9, rimw=1.4, flow=0.6, blotch=0.4)
    # the leaves first, under the flower
    for a, L in ((math.radians(196), 150), (math.radians(292), 120), (math.radians(120), 110)):
        lf = p.soften(p.rough(p.poly(lobe(cx, cy, a, 50, 50 + L, 26)), 1.6, 12, fine=0.4), 0.8)
        p.wash(lf, SAP, 0.75, rim=1.0, rimw=1.2, flow=0.6, blotch=0.4)
        p.wash(lf * p.soften(p.stroke([(cx + 60 * math.cos(a), cy + 60 * math.sin(a)),
                                       (cx + (40 + L) * math.cos(a), cy + (40 + L) * math.sin(a))], 9, True), 4),
               CYPRESS, 0.4, rim=0)                         # the leaf's shade along its middle, broad, not a vein
    # the petals, outer ring first, each ring smaller, deeper and turned
    rings = [(22, 138, 40, BLUSH, 0.55, 8), (16, 112, 34, BLUSH, 0.6, 8), (12, 88, 28, PINK, 0.6, 7),
             (8, 64, 21, PINK, 0.75, 7), (4, 42, 15, ROSE, 0.85, 6), (1, 24, 9, PLUM, 0.8, 5)]
    for j, (r0, r1, w, col, d, n) in enumerate(rings):
        off = rng.uniform(0, 2 * math.pi)
        for k in range(n):
            a = off + k * 2 * math.pi / n + rng.uniform(-0.15, 0.15)
            m = p.soften(p.rough(p.poly(lobe(cx, cy, a, r0, r1 * rng.uniform(0.9, 1.08), w * rng.uniform(0.85, 1.1))),
                                 1.4 + 0.3 * (5 - j), 12, fine=0.4), 0.6)
            m = m * quiet(0.0) ** 0.3
            p.wash(m, col, d, rim=1.0, rimw=1.3, flow=0.6, blotch=0.4)
            p.wash(m * np.clip(1 - np.hypot(Xw - cx, Yw - cy) / (r1 * 0.9), 0, 1), PLUM, 0.25, rim=0)
    deep = p.soften(p.rough(p.ellipse(cx, cy, 30, 26), 3, 14, fine=0.4), 3)
    p.wash(deep, PLUM, 0.5, rim=0.6, flow=0.6, blotch=0.4)
    heart = p.soften(p.rough(p.ellipse(cx, cy, 10, 9), 1.4, 5), 1.0)
    p.lift(heart, 0.6)
    p.wash(heart, GOLDEN, 1.0, rim=0.8, flow=0.6, blotch=0.4)
    p.wash(heart * ramp_x(cx - 6, cx + 6, 0.0, 1.0), MUSTARD, 0.6, rim=0)
    # a bud at the right edge, still closed
    bud = p.soften(p.rough(p.ellipse(226, 150, 12, 14), 1.0, 6), 0.7)
    p.wash(bud, SAP, 0.6, rim=1.0, flow=0.6)
    p.wash(bud * ramp_y(138, 162, 1.0, 0.0), PINK, 0.6, rim=0.6)
    p.finish()
    return p


def crossroads():
    """Choosing a Path: a summer meadow seen from above, the whole cover big wet patches of sage, sap green and
    olive, paler and calmer in the title's corner; two worn sandy paths curving through it cross low on the right,
    where the light is warm; the grass along their edges a few soft darker brushstrokes."""
    p = Paper(seed=621)
    sky(p, [SAGE, SAP, OLIVE], [(0, 344, 0.5, 1.0, 0.6), (0, 344, 0.2, 1.0, 0.45), (160, 344, 0.0, 1.0, 0.4)])
    patches(p, [(60, 300, 90, 60, SAP, 0.4), (200, 130, 70, 90, OLIVE, 0.35), (120, 220, 100, 50, SAGE, 0.35),
                (30, 200, 50, 60, CYPRESS, 0.25)])
    p.lift(1 - quiet(0.0), 0.5)
    a_path = spline([(-10, 336), (60, 318), (130, 300), (184, 288), (226, 262), (250, 236)], 20)
    b_path = spline([(150, 352), (166, 320), (184, 288), (206, 244), (222, 200), (232, 170)], 20)
    paths = np.zeros((H, W), np.float32)
    for pts, w0, w1 in ((a_path, 30, 12), (b_path, 26, 10)):       # wide near us, narrowing past the crossing
        n = len(pts)
        for i in range(n - 1):
            w = w0 + (w1 - w0) * i / (n - 2)
            paths = np.maximum(paths, p.stroke([pts[i], pts[i + 1]], w, taper=False))
    paths = p.soften(p.rough(paths, 3.0, 16, fine=0.6), 2.4)
    p.lift(paths, 0.75)
    p.wash(paths, RAW, 0.6, rim=0.45, rimw=1.6, flow=0.7, blotch=0.5)
    p.wash(paths, UMBER, 0.12, rim=0, flow=0.6)
    # the warm light where they cross
    glow = p.soften(p.ellipse(184, 288, 46, 34), 18)
    p.lift(glow, 0.3)
    p.wash(glow, APRICOT, 0.45, rim=0)
    # the grass leaning over the paths' edges: a soft darker wash just outside them
    edge = np.clip(p.soften(paths, 5) - paths, 0, 1) * 2
    p.wash(np.clip(edge, 0, 1) * quiet(0.0), CYPRESS, 0.55, rim=0, flow=0.6, blotch=0.4)
    rng = np.random.default_rng(622)
    # the grass inside the crossing, one deeper wash for the eye to settle against
    inner = p.soften(p.rough(p.ellipse(206, 300, 20, 14), 2, 10), 3) * (1 - paths)
    p.wash(inner, CYPRESS, 0.6, rim=0.8, flow=0.6, blotch=0.4)
    p.finish()
    return p


def rain():
    """Waiting It Out: a window at dusk in the rain; beyond the glass the street's lights are blurred into big soft
    discs of gold, coral and turquoise on deep blue, overlapping wet blooms, gathered low on the right; on the glass
    raindrops, each a small lifted bead with a dark lower lip, and a few running down in trickles; the title's corner
    deep calm blue."""
    p = Paper(seed=631)
    sky(p, [INDIGO, ULTRA, TEAL], [(0, 344, 1.0, 0.85, 1.0), (0, 344, 0.5, 0.8, 0.45), (200, 344, 0.0, 1.0, 0.4)])
    glow = p.soften(p.ellipse(186, 280, 80, 60), 26)
    p.lift(glow, 0.25)
    p.wash(glow, APRICOT, 0.3, rim=0)
    rng = np.random.default_rng(632)
    # the lights: soft wet discs, biggest and warmest low on the right
    for (x, y, r, col) in ((214, 226, 30, GOLDEN), (226, 290, 24, CORAL)):   # two big discs nearest the glass
        disc = p.soften(p.rough(p.ellipse(x, y, r, r), 1.0, 10, fine=0.3), 1.6)
        p.lift(disc, 0.45)
        p.wash(disc, col, 0.55, rim=1.0, rimw=1.6, flow=0.6, blotch=0.35)
    for _ in range(26):
        x, y = rng.normal(176, 46), rng.normal(268, 48)
        if not (-20 < x < 260 and 150 < y < 370):
            continue
        r = rng.uniform(7, 22)
        q = quiet_at(x, y, 0.0)
        col = [GOLDEN, CORAL, TURQ, APRICOT, GOLDEN, PINK][rng.integers(0, 6)]
        disc = p.soften(p.rough(p.ellipse(x, y, r, r), 0.8, 8, fine=0.3), 1.2) * q
        p.lift(disc, 0.45 + 0.2 * rng.uniform())
        p.wash(disc, col, rng.uniform(0.45, 0.8), rim=1.0, rimw=1.4, flow=0.6, blotch=0.35)
    # raindrops on the glass: a few large flat pale drops, none in the title's corner, two running down
    for x, y, r in ((214, 196, 6), (92, 262, 5), (156, 318, 7), (226, 120, 4.5), (40, 316, 5.5), (128, 214, 4),
                    (200, 330, 5)):
        drop = p.soften(p.rough(p.ellipse(x, y, r * 0.85, r), 0.6, 4), 0.8)
        p.lift(drop, 0.35)
        p.wash(drop, CERUL, 0.3, rim=1.0, rimw=1.0, flow=0.5)
        p.wash(p.soften(p.ellipse(x, y + r * 0.5, r * 0.7, r * 0.4), 1.0) * drop, INDIGO, 0.4, rim=0)
    for x0, y0 in ((214, 202), (92, 268)):
        run = p.soften(p.rough(p.stroke([(x0, y0), (x0 + 1, y0 + 30), (x0 - 1, y0 + 60)], 4.5, taper=True), 0.8, 6),
                       1.4)
        p.lift(run, 0.25)
        p.wash(run, CERUL, 0.2, rim=0.6)
    p.finish()
    return p


SCENES = {"bloom": bloom, "crossroads": crossroads, "rain": rain}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/{name}-xl.png")
        p.save(f"out/{name}-sm.png", (352, 514))
