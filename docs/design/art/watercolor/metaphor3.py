"""Story covers, replacements (Josef, 2026-12-05: he didn't like the door, the stair or the stone wall; "come up
with two replacements for door and stairs" and "a new idea to replace stones"). Each fills the cover with big wet
patches, keeps the title's corner pale and quiet, and has one place where the eye lands:

  flock  changing course: a murmuration at dusk, thousands of birds in one sweeping fold of a flock
  fold   unfolding: a sheet of paper opened flat, its creases dividing it into facets of soft glaze
  ink    drop by drop: ink dropped into clear water, blooming into clouds of colour low on the right

python3 metaphor3.py [flock|fold|ink ...] -> out/<name>-xl.png and out/<name>-sm.png"""
import math
import sys
import numpy as np
sys.path.insert(0, ".")
from paint import Paper, ramp_y, ramp_x, warped, S, W, H
from abstract import (ULTRA, CERUL, PAYNE, SIENNA, RAW, ROSE, UMBER, TERRA, VIOLET, APRICOT, SAGE, TEAL, MAUVE,
                      LEMON, Xw, Yw, sky)
from abstract2 import INDIGO, GOLDEN
from still import PLUM, MUSTARD
from metaphor import NIGHTW, spline, patches
from metaphor2 import quiet, quiet_at, polys


def flock():
    """Changing Course: dusk over a marsh. Big wet bands of lavender, rose and apricot, a pale low sun, and across the
    sky a murmuration: one great flowing shape of birds, painted as layered glazes, pale at its thin edges, deep where
    the flock folds over itself, a few single birds loose at its rim. Below, a dark band of reeds and a strip of water
    holding the sky. The title's corner is clear sky."""
    p = Paper(seed=511)
    sky(p, [VIOLET, ROSE, APRICOT], [(0, 344, 0.9, 0.2, 0.5), (0, 344, 0.2, 0.8, 0.45), (120, 344, 0.0, 1.0, 0.55)])
    # subtle clouds: long soft wet streaks lying across the dusk, faint in the title's corner
    for cx, cy, rx, ry, col, d in ((60, 70, 110, 9, VIOLET, 0.22), (190, 118, 90, 7, ROSE, 0.25),
                                   (40, 214, 120, 10, ROSE, 0.3), (170, 318, 110, 11, VIOLET, 0.3),
                                   (230, 196, 60, 6, MAUVE, 0.25)):
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), 3, 26, fine=0.4), 2.2)
        p.wash(m * (0.4 + 0.6 * quiet(0.0)), col, d, rim=0.7, rimw=1.4, flow=0.6, blotch=0.3)
    sun = p.soften(p.ellipse(186, 318, 14, 14), 1.5)
    p.lift(p.soften(p.ellipse(186, 318, 40, 30), 18), 0.3)
    p.lift(sun, 0.65)
    p.wash(sun, LEMON, 0.55, rim=0.6)
    # the flock: a ribbon sweeping down from the upper right and curling back; D is how thick it is
    # an uneven mass, not a clean letter: a thin tail trailing in from the left, swelling into a lopsided body that
    # bulges low and leans up to the right, with a loose lobe breaking off its top
    path = np.array(spline([(58, 282), (92, 266), (124, 246), (156, 238), (186, 246), (208, 236), (232, 214),
                            (250, 204)], 40))
    D = np.zeros((H, W), np.float32)
    n = len(path)
    for i, (x, y) in enumerate(path):
        u = i / (n - 1)
        w = 3 + 15 * math.sin(math.pi * u ** 0.75) ** 0.9 * (1 + 0.3 * math.sin(u * 7.3 + 0.4))
        D = np.maximum(D, np.exp(-((Xw - x) ** 2 + (Yw - y) ** 2) / (2 * w * w)).astype(np.float32)
                       * (0.5 + 0.5 * math.sin(math.pi * u ** 0.75)))
    for bx, by, rx, ry, k in ((176, 262, 26, 14, 0.75), (200, 214, 14, 10, 0.55), (140, 252, 18, 9, 0.6)):
        D = np.maximum(D, (k * np.exp(-((Xw - bx) ** 2 / (2 * rx * rx) + (Yw - by) ** 2 / (2 * ry * ry))))
                       .astype(np.float32))
    D = np.clip(D * (0.85 + 0.3 * warped(18 * S, 77)), 0, 1) * quiet(0.0)
    # no wash behind the birds (Josef, 2026-12-05): the flock is the birds alone, against the dusk
    # the birds themselves: small winged marks, thick in the body, thinning to strays at its edges
    rng = np.random.default_rng(512)
    birds = []
    for _ in range(26000):
        x, y = rng.uniform(30, 240), rng.uniform(150, 310)
        dv = D[min(H - 1, int(y * S)), min(W - 1, int(x * S))]
        if rng.uniform() > 0.02 + 0.5 * dv ** 1.5 or dv < 0.04:
            continue
        r = rng.uniform(0.55, 0.95)
        t = rng.uniform(-0.35, 0.35)
        c, s_ = math.cos(t), math.sin(t)

        def P(u, v):
            return (x + (u * c - v * s_) * r, y + (u * s_ + v * c) * r)
        lift_ = rng.uniform(-0.6, 0.4)                       # wings up or down a little: birds in flight
        birds.append([P(-2.0, lift_), P(-0.9, -0.1), P(0, 0.35), P(0.9, -0.1), P(2.0, lift_), P(0.8, 0.35),
                      P(0, 0.75), P(-0.8, 0.35)])
    bm = polys(birds)
    p.wash(p.soften(bm, 0.3), PAYNE, 0.85, rim=0.2, flow=0.4)
    p.wash(p.soften(bm, 0.3) * np.clip(D * 1.5, 0, 1), NIGHTW, 0.35, rim=0)
    p.finish()
    return p


def fold():
    """Unfolding: a sheet of paper opened out flat, filling the cover, its creases running out from one point low on
    the right and across it, each facet between the creases a flat glaze of its own (rose, apricot, lavender, sage,
    cream) with a pooled wet edge; every crease lit on one side and shaded on the other; palest in the title's
    corner."""
    p = Paper(seed=521)
    sky(p, [APRICOT, ROSE], [(0, 344, 0.3, 0.8, 0.25), (0, 344, 0.0, 0.6, 0.15)])
    px, py = 175, 250
    # five uneven creases running out from where the sheet was folded smallest; none runs up into the title's
    # corner, which stays one big pale facet
    rays = [math.radians(a) for a in (-72, -14, 38, 104, 172)]
    ang = np.degrees(np.arctan2(Yw - py, Xw - px))
    edges = sorted(math.degrees(r) for r in rays)
    cols = {0: (ROSE, 0.42), 1: (APRICOT, 0.5), 2: (VIOLET, 0.55), 3: (SAGE, 0.4), 4: (RAW, 0.14)}
    for k in range(len(edges)):
        a0, a1 = edges[k], edges[(k + 1) % len(edges)]
        if a1 < a0:
            m = ((ang >= a0) | (ang < a1)).astype(np.float32)
        else:
            m = ((ang >= a0) & (ang < a1)).astype(np.float32)
        m = p.soften(p.rough(m, 0.8, 16, fine=0.3), 0.6)
        col, d = cols[k]
        # a facet is two glazes: the colour, then a second wash a step deeper that stops short of the far crease,
        # so where facets meet the paint overlaps into a darker wet edge, never a white line
        p.wash(m, col, d, rim=1.0, rimw=1.2, flow=0.4, blotch=0.08)
        if k == 2:                                          # the facet turned away from the light: grey-indigo
            p.wash(m * ramp_y(200, 344, 0.3, 1.0), INDIGO, 0.4, rim=0.8, flow=0.5)
    for r in rays:
        pts = [(px, py), (px + 600 * math.cos(r), py + 600 * math.sin(r))]
        shade = p.soften(p.rough(p.stroke(pts, 2.4, taper=False), 0.6, 10), 1.6)
        p.wash(shade, UMBER, 0.28, rim=0.3, flow=0.5)
    glow = p.soften(p.ellipse(px, py, 12, 10), 6)
    p.wash(glow, GOLDEN, 0.5, rim=0)
    p.finish()
    return p


def ink():
    """Drop by Drop: clear water on pale paper; ink dropped in low on the right blooms down and out in big soft
    clouds, indigo, plum and teal, each with branching tendrils and a pooled edge, the colours running into each
    other where they meet; a last drop of gold just falling in. The title's corner is clear water."""
    p = Paper(seed=531)
    sky(p, [CERUL, APRICOT], [(0, 344, 0.25, 0.5, 0.3), (0, 344, 0.6, 0.3, 0.3)])
    rng = np.random.default_rng(532)

    def bloom(cx, cy, R, col, d, n=26, drift=(0.0, 1.0)):
        m = np.zeros((H, W), np.float32)
        for _ in range(n):                                  # a cloud of overlapping soft lobes
            a = rng.uniform(0, 2 * math.pi)
            r = R * rng.uniform(0.0, 0.8)
            x, y = cx + r * math.cos(a) + drift[0] * r * 0.6, cy + r * math.sin(a) * 0.8 + drift[1] * r * 0.6
            m = np.maximum(m, p.ellipse(x, y, R * rng.uniform(0.25, 0.5), R * rng.uniform(0.2, 0.42)))
        for _ in range(7):                                  # tendrils curling out of it
            a = rng.uniform(0, 2 * math.pi)
            ctrl = [(cx, cy)]
            for k in range(1, 5):
                a += rng.uniform(-0.7, 0.7)
                ctrl.append((ctrl[-1][0] + R * 0.35 * math.cos(a), ctrl[-1][1] + R * 0.35 * math.sin(a)))
            m = np.maximum(m, p.soften(p.stroke(spline(ctrl, 10), R * 0.09, taper=True), R * 0.04))
        m = p.soften(p.rough(m, R * 0.08, R * 0.4, fine=0.6), R * 0.03)
        m = m * quiet(0.0)
        p.wash(p.soften(m, R * 0.12), col, d * 0.4, rim=0, flow=0.7, blotch=0.5)    # the haze round it
        p.wash(m, col, d, rim=1.0, rimw=1.5, flow=0.8, blotch=0.6)
        return m
    bloom(150, 236, 70, TEAL, 0.55, drift=(-0.4, 0.8))
    bloom(196, 274, 64, PLUM, 0.75, drift=(0.2, 0.9))
    bloom(168, 300, 58, INDIGO, 0.85, drift=(-0.3, 0.6))
    bloom(80, 322, 40, TEAL, 0.22, n=14, drift=(-0.6, 0.4))
    # the last drop, gold, just going in: a bright bead and a small fresh bloom under it
    bloom(212, 214, 16, MUSTARD, 0.9, n=10, drift=(0.0, 1.0))
    halo = p.soften(p.ellipse(212, 206, 9, 9), 4)
    p.lift(halo, 0.45)
    bead = p.soften(p.ellipse(212, 206, 2.6, 2.6), 0.4)
    p.lift(bead, 0.6)
    p.wash(bead, GOLDEN, 1.3, rim=0.5)
    p.finish()
    return p


SCENES = {"flock": flock, "fold": fold, "ink": ink}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/{name}-xl.png")
        p.save(f"out/{name}-sm.png", (352, 514))
