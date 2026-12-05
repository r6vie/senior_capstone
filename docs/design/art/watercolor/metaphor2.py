"""Story covers, second five (Josef, 2026-12-05: "do the rest, the 5 other designs ... experiment with some subtle
full screen stuff like patterns"; he liked the ripple and the paper boat, not the thread as "just an item on the
page" nor the stair's sharpness). So each of these fills the cover as a field or a pattern, painted soft, with one
warm or bright note where the eye lands, and the title's corner kept pale and quiet:

  stones   building: a whole dry-stone wall, one gold stone just set low on the right
  lamp     the late hours: a night desk, a big soft pool of lamplight round an open notebook and a pencil
  stars    connections: a dusk-to-night sky of faint stars, a few joined into an open shape low on the right
  sprouts  growing others: soil from above in curving rows, seeds in the title's corner, leafy at the lower right
  contour  direction: a pale map of contour lines, a big cropped compass rose, its one dark needle off true north

python3 metaphor2.py [stones|lamp|stars|sprouts|contour ...] -> out/<name>-xl.png and out/<name>-sm.png"""
import math
import sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, ".")
from paint import Paper, ramp_y, ramp_x, blur, S, W, H
from abstract import (ULTRA, CERUL, PAYNE, SIENNA, RAW, ROSE, SAP, UMBER, VIOLET, APRICOT, SAGE, TEAL,
                      CYPRESS, MAUVE, LEMON, OLIVE, Xw, Yw, sky)
from abstract2 import INDIGO, SLATE, GOLDEN
from still import slide, MUSTARD, CREAMW
from metaphor import NIGHTW, patches


def quiet(lo=0.0):
    """1 across most of the cover, falling toward lo in the title's corner (upper left)."""
    return np.clip(ramp_y(90, 240, lo, 1.0) + ramp_x(150, 236, 0.0, 0.8), 0, 1).astype(np.float32)


def quiet_at(x, y, lo=0.0):
    return float(np.clip(lo + (1 - lo) * np.clip((y - 90) / 150, 0, 1) + 0.8 * np.clip((x - 150) / 86, 0, 1), 0, 1))


def polys(shapes):
    """Many small polygons rasterised into one mask at once (fast, for patterns of hundreds of marks)."""
    im = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(im)
    for pts in shapes:
        d.polygon([(x * S, y * S) for x, y in pts], fill=255)
    return np.asarray(im, np.float32) / 255


def blob(cx, cy, a, b, rot=0.0, n=3.0, k=28):
    """A rounded stone outline (a superellipse), turned by rot."""
    c, s_ = math.cos(rot), math.sin(rot)
    out = []
    for t in np.linspace(0, 2 * math.pi, k, endpoint=False):
        ct, st = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(ct) ** (2 / n), ct)
        y = b * math.copysign(abs(st) ** (2 / n), st)
        out.append((cx + x * c - y * s_, cy + x * s_ + y * c))
    return out


def stones():
    """Stone by Stone: the whole cover a dry-stone wall of rounded stones in uneven courses, warm greys, sage and
    ochre, each lit on its upper left and shaded below, the joints soft shade, never paper; pale and quiet in the
    title's corner; low on the right one stone just set, gold, its warmth on its neighbours."""
    p = Paper(seed=451)
    sky(p, [UMBER, SLATE], [(0, 344, 0.8, 1.0, 0.6), (0, 344, 1.0, 0.6, 0.35)])        # the joints' shade
    p.lift(1 - quiet(0.0), 0.5)
    rng = np.random.default_rng(452)
    cols = [RAW, SLATE, SAGE, RAW, APRICOT, SLATE]
    gold = None
    y = -8.0
    while y < 352:
        h = rng.uniform(12, 30)
        x = -rng.uniform(4, 40)
        while x < 244:
            w = rng.uniform(18, 92) if rng.uniform() > 0.12 else rng.uniform(8, 14)   # slabs, and a little chinking
            cx, cy = x + w / 2, y + h / 2 + rng.uniform(-1, 1)
            sh = h if w > 16 else rng.uniform(6, h)
            m = p.soften(p.rough(p.poly(blob(cx, cy, w / 2 + 1.6, sh / 2 + 1.4, rng.uniform(-0.06, 0.06),
                                             rng.uniform(3.5, 6.0), 12)), 0.6, 6, fine=0.3), 0.5)
            q = quiet_at(cx, cy, 0.05)
            if rng.uniform() < 0.55 + 0.45 * q:          # in the title's corner the wall thins out to paper
                p.lift(m, 0.85)
                p.wash(m, cols[rng.integers(0, len(cols))], 0.12 + 0.5 * q, rim=0.25, flow=0.6, blotch=0.35)
                p.wash(m * np.clip((Xw - cx) / w + (Yw - cy) / h + 0.3, 0, 1), UMBER, 0.12 + 0.5 * q, rim=0, flow=0.5)
                p.lift(m * p.soften(p.ellipse(cx - w * 0.22, cy - h * 0.2, w * 0.25, h * 0.2), 3), 0.25 * q)
            x += w
        y += h
    # the stone just set: gold, a little proud of the wall, its glow on the stones round it
    cx, cy, w, h = 182, 292, 54, 19                   # a flat slab laid over the course, set proud of it
    m = p.soften(p.rough(p.poly(blob(cx, cy, w / 2, h / 2, -0.03, 4.5, 14)), 0.5, 6, fine=0.3), 0.5)
    p.lift(p.soften(m, 1.5), 0.9)
    glow = p.soften(p.ellipse(cx, cy, w * 1.1, h * 1.5), 14) * (1 - m)
    p.wash(glow, GOLDEN, 0.45, rim=0)
    # set proud: its neighbours a shade deeper, the joint above it dark
    p.wash(p.soften(p.ellipse(cx, cy, w * 1.4, h * 2.2), 10) * (1 - glow) * (1 - m), UMBER, 0.35, rim=0)
    p.wash(p.soften(p.stroke([(cx - w / 2, cy - h / 2 - 0.5), (cx + w / 2, cy - h / 2 - 0.5)], 1.6, taper=False), 0.8)
           * (1 - m), NIGHTW, 0.45, rim=0)
    p.lift(m, 0.95)
    p.wash(m, GOLDEN, 1.3, rim=0.4, flow=0.6, blotch=0.4)
    p.wash(m, MUSTARD, 0.5, rim=0.6)
    p.wash(m * np.clip((Xw - cx) / w + (Yw - cy) / h + 0.2, 0, 1), SIENNA, 0.8, rim=0)
    p.lift(m * p.soften(p.ellipse(cx - w * 0.2, cy - h * 0.2, w * 0.22, h * 0.18), 2.5), 0.4)
    p.finish()
    return p


def lamp():
    """Midnight Oil: a desk at night seen from above, deep navy to the edges; one big soft pool of warm lamplight low
    on the right, and in it an open notebook, its pages written in faint lines, a pencil laid across it, the rim of a
    mug cut by the page's edge; everything fading into the dark as it leaves the light."""
    p = Paper(seed=461)
    cx, cy, R = 166, 280, 104
    # the light first: a big flat wet patch of apricot with a hard pooled edge, a deeper gold patch inside it
    pool = p.soften(p.rough(p.ellipse(cx, cy, R, R * 0.84), 6, 40, fine=0.5), 1.5)
    p.wash(pool, APRICOT, 0.6, rim=1.0, flow=0.5, blotch=0.25)
    inner = p.soften(p.rough(p.ellipse(cx + 4, cy + 4, R * 0.58, R * 0.48), 5, 30, fine=0.5), 1.2)
    p.wash(inner, GOLDEN, 0.35, rim=0.9, flow=0.5, blotch=0.2)
    # the night: three big overlapping glazes of navy laid round the light, each with its own wet edge
    dark = 1 - p.soften(p.rough(p.ellipse(cx, cy, R * 0.9, R * 0.75), 6, 40, fine=0.5), 0.4)
    for shape, col, d in ((p.ellipse(60, 90, 220, 200), INDIGO, 1.0),
                          (p.ellipse(220, 60, 170, 160), NIGHTW, 0.8),
                          (p.ellipse(20, 300, 150, 140), PAYNE, 0.7)):
        m = p.soften(p.rough(shape, 8, 50, fine=0.3), 1.5)
        p.wash(m * dark, col, d, rim=0.9, flow=0.4, blotch=0.15)
    p.wash(dark, NIGHTW, 0.5, rim=1.0, flow=0.4, blotch=0.12)
    # the light's warmth bleeding into the dark at its edge
    p.wash(p.soften(pool, 6) * dark, SIENNA, 0.35, rim=0)
    lightv = np.clip(pool * 1.2, 0, 1)

    def rot(pts, ox, oy, a):
        c, s_ = math.cos(a), math.sin(a)
        return [(ox + u * c - v * s_, oy + u * s_ + v * c) for u, v in pts]
    # the notebook, open, turned a little; the gutter shaded; lines of writing as faint soft strokes
    ox, oy, a = 160, 286, -0.22
    left = p.soften(p.rough(p.poly(rot([(-50, -34), (-2, -32), (-2, 34), (-48, 36)], ox, oy, a)), 0.8, 6, fine=0.4), 1.2)
    right = p.soften(p.rough(p.poly(rot([(2, -32), (50, -34), (52, 36), (2, 34)], ox, oy, a)), 0.8, 6, fine=0.4), 1.2)
    book = np.clip(np.maximum(left, right), 0, 1)
    p.wash(p.soften(slide(book, 5, 6), 5) * (1 - book), SIENNA, 0.5, rim=0)
    p.lift(book, 0.9)
    p.wash(book, CREAMW, 0.55, rim=0.3, flow=0.6, blotch=0.3)
    p.wash(book * (1 - lightv * 0.8), UMBER, 0.6, rim=0)
    gutter = p.soften(p.poly(rot([(-6, -33), (6, -33), (6, 35), (-6, 35)], ox, oy, a)), 3) * book
    p.wash(gutter, SIENNA, 0.5, rim=0)
    rng = np.random.default_rng(462)
    lines = np.zeros((H, W), np.float32)
    for side, (u0, u1) in ((left, (-44, -9)), (right, (9, 44))):
        for v in np.arange(-22, 26, 7.5):
            u = u0 + rng.uniform(0, 4)
            while u < u1 - 6:                                   # each line a few broken strokes of writing
                e = min(u1, u + rng.uniform(6, 18))
                pts = rot([(u, v + rng.uniform(-0.5, 0.5)), (e, v + rng.uniform(-0.5, 0.5))], ox, oy, a)
                lines = np.maximum(lines, p.stroke(pts, 0.7, taper=True) * side)
                u = e + rng.uniform(2, 6)
    p.wash(p.soften(lines, 0.35), PAYNE, 0.45, rim=0)
    # the pencil: one ochre stroke across the right page, its point dark
    pa = -0.75
    pen = p.soften(p.rough(p.stroke(rot([(-44, 0), (26, 0)], 186, 288, pa), 3.2, taper=False), 0.2, 3), 0.5)
    tip = p.soften(p.stroke(rot([(26, 0), (35, 0)], 186, 288, pa), 2.6, taper=True), 0.4)
    p.wash(p.soften(slide(pen, 3, 4), 2.5) * (1 - pen), SIENNA, 0.4, rim=0)
    p.lift(np.maximum(pen, tip), 0.9)
    p.wash(pen, MUSTARD, 1.15, rim=0.4, flow=0.5)
    p.wash(pen * p.soften(p.stroke(rot([(-44, 1), (26, 1)], 186, 288, pa), 1.4, taper=False), 0.5), SIENNA, 0.5, rim=0)
    p.wash(tip, UMBER, 1.0, rim=0.3)
    p.wash(p.soften(p.stroke(rot([(32, 0), (35, 0)], 186, 288, pa), 1.2, taper=True), 0.3), PAYNE, 1.2, rim=0)
    # where the mug stood: a coffee ring left on the desk, in the light
    ring_ = p.soften(p.rough(p.ellipse(130, 228, 15, 14), 0.4, 4), 0.6) - p.soften(p.ellipse(130, 228, 13.4, 12.4), 1.0)
    p.wash(np.clip(ring_, 0, 1), UMBER, 0.75, rim=0.6, flow=0.5)
    p.wash(p.soften(p.ellipse(130, 228, 14, 13), 3), SIENNA, 0.12, rim=0)
    p.finish()
    return p


def stars():
    """Connecting the Dots: a whole sky from deep indigo at the top through violet to a low band of rose and apricot
    afterglow; faint stars everywhere, fewer and smaller in the title's corner; low on the right seven brighter
    stars joined by soft pale lines into an open shape with one branch, each with a glow."""
    p = Paper(seed=471)
    sky(p, [INDIGO, ULTRA, MAUVE, ROSE, APRICOT], [(0, 344, 1.0, 0.1, 1.3), (0, 300, 0.7, 0.5, 0.45),
                                                    (150, 344, 0.0, 1.0, 0.75), (220, 344, 0.0, 1.0, 0.75),
                                                    (270, 344, 0.0, 1.0, 0.75)])
    patches(p, [(60, 50, 130, 70, NIGHTW, 0.45), (200, 190, 80, 30, MAUVE, 0.25)])
    for pts in [[(-20, 268), (120, 254), (110, 262), (-20, 280)], [(140, 296), (260, 286), (260, 294), (150, 302)]]:
        p.wash(p.soften(p.rough(p.poly(pts), 3, 20), 4), MAUVE, 0.4, rim=0.2, flow=0.6)   # thin afterglow clouds
    # the Milky Way: a faint diagonal band from the upper right down into the constellation
    bd = np.abs((Xw - 236) * 0.92 + (Yw - 30) * 0.39)    # line through (236, 30) and about (150, 240)
    band = np.clip(1 - bd / 34, 0, 1) ** 1.5 * quiet(0.1) * ramp_y(250, 320, 1.0, 0.0)
    p.lift(p.soften(p.rough(band, 0.2, 30), 6), 0.4)
    p.wash(p.soften(band, 8), MAUVE, 0.2, rim=0)
    rng = np.random.default_rng(472)
    field = np.zeros((H, W), np.float32)
    for _ in range(420):
        x, y = rng.uniform(0, 236), rng.uniform(0, 300)
        q = quiet_at(x, y, 0.15)
        inb = max(0.0, 1 - abs((x - 236) * 0.92 + (y - 30) * 0.39) / 34)
        if rng.uniform() > (0.12 + 0.88 * inb) * (0.3 + 0.7 * q):
            continue
        r = rng.uniform(0.3, 0.5) if rng.uniform() < 0.8 else rng.uniform(0.6, 0.6 + 0.7 * q)
        field = np.maximum(field, p.ellipse(x, y, r, r) * rng.uniform(0.4, 1.0) * ramp_y(240, 320, 1.0, 0.2)[
            int(min(H - 1, y * S)), 0])
    p.lift(p.soften(field, 0.25), 0.7)
    # a few brighter stars along the band, each with a small glow, so the Milky Way reads at shelf size
    for _ in range(60):
        t = rng.uniform(0, 1)
        x, y = 236 - 110 * t + rng.normal(0, 9), 30 + 220 * t + rng.normal(0, 9) * 0.5
        if not (0 < x < 236 and 0 < y < 240) or rng.uniform() > 0.3 + 0.7 * quiet_at(x, y, 0.1):
            continue
        r = rng.uniform(0.6, 1.0)
        p.lift(p.soften(p.ellipse(x, y, r * 3, r * 3), r * 2), 0.18)
        p.lift(p.soften(p.ellipse(x, y, r, r), 0.25), 0.9)
    pts = [(108, 270), (134, 246), (162, 254), (190, 228), (214, 250), (200, 282), (166, 290)]
    edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (2, 6)]
    for i, j in edges:
        (x0, y0), (x1, y1) = pts[i], pts[j]
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        u = 5.0                                         # stop short of each star; break the line once or twice
        while u < L - 5:
            e = min(L - 5, u + rng.uniform(5, 11))
            ln = p.soften(p.stroke([(x0 + ux * u, y0 + uy * u), (x0 + ux * e, y0 + uy * e)], 0.8, taper=False), 0.5)
            p.lift(ln, 0.35)
            p.wash(ln, GOLDEN, 0.7, rim=0)
            u = e + rng.uniform(1.5, 3.5)
    for k, (x, y) in enumerate(pts):
        r = [1.3, 1.1, 2.1, 1.4, 1.1, 1.2, 1.0][k]
        p.lift(p.soften(p.ellipse(x, y, r * 4, r * 4), r * 2.5), 0.25 + (0.2 if k == 2 else 0))
        p.lift(p.soften(p.ellipse(x, y, r, r), 0.3), 0.95)
        p.wash(p.soften(p.ellipse(x, y, r * 2.5, r * 2.5), r), LEMON, 0.3 + (0.3 if k == 2 else 0), rim=0)
    p.finish()
    return p


def sprouts():
    """What Grows: soil seen from above, warm sienna and umber, in gently curving rows; in the title's corner only
    seeds; growing toward the lower right into two-leafed seedlings, then leafy ones, a few in flower; each row a
    soft darker furrow, each plant a small shadow."""
    p = Paper(seed=481)
    sky(p, [SIENNA, UMBER, RAW], [(0, 344, 0.6, 1.0, 0.6), (0, 344, 0.3, 1.0, 0.45), (0, 344, 1.0, 0.3, 0.3)])
    p.wash(np.ones((H, W), np.float32), UMBER, 0.25, rim=0, flow=0.5, gran=0.8)
    p.lift(1 - quiet(0.0), 0.45)                            # the title's corner: dry, pale soil
    rng = np.random.default_rng(482)
    seeds, sap, sage, cyp, furrows = [], [], [], [], []
    base = -40.0
    xs = np.linspace(-20, 256, 60)

    def leaf(x, y, a, L, Wd):
        c, s_ = math.cos(a), math.sin(a)
        return [(x + u * c - v * s_, y + u * s_ + v * c) for u, v in
                [(0, 0), (L * 0.3, Wd * 0.9), (L * 0.7, Wd * 0.8), (L, 0), (L * 0.7, -Wd * 0.8), (L * 0.3, -Wd * 0.9)]]
    while base < 380:
        ph = rng.uniform(0, 2 * math.pi)
        ys = base + 0.32 * xs + 7 * np.sin(xs / 70 + ph)
        furrows.append(list(zip(xs, ys)))
        x = rng.uniform(-10, 10)
        while x < 246:
            y = base + 0.32 * x + 7 * math.sin(x / 70 + ph)     # each plant sits in its furrow
            g = float(np.clip((x - 30) / 206 * 0.55 + (y - 110) / 234 * 0.75, 0, 1))
            if abs(x - 194) < 34 and abs(y - 300) < 30:
                pass                                            # room for the one big plant
            elif g < 0.2:
                if rng.uniform() < 0.4:
                    seeds.append(blob(x, y, 1.0, 0.75, rng.uniform(0, 3), 2, 10))
            elif g < 0.5:                                       # a pair of seed leaves
                L, Wd, a0 = 3 + 6 * g, 1.4 + 2 * g, rng.uniform(-0.4, 0.4) - 0.3
                for k in range(2):
                    [sap, sage][rng.integers(0, 2)].append(leaf(x, y, a0 + k * math.pi, L, Wd))
            elif rng.uniform() < 0.75:                         # a young plant, three or four leaves
                n = 3 if g < 0.8 else 4
                L, Wd, a0 = 5 + 9 * g, 2.4 + 3 * g, rng.uniform(0, 2 * math.pi)
                for k in range(n):
                    [sap, sage, cyp][rng.integers(0, 3)].append(
                        leaf(x, y, a0 + k * 2 * math.pi / n + rng.uniform(-0.3, 0.3), L * rng.uniform(0.8, 1.1), Wd))
            x += rng.uniform(19, 30)
        base += rng.uniform(21, 28)
    fm = np.zeros((H, W), np.float32)
    for f in furrows:
        fm = np.maximum(fm, p.stroke(f, 5.0, taper=False))
    p.wash(p.soften(fm, 2.0) * quiet(0.3), UMBER, 0.45, rim=0.15, flow=0.6)
    p.wash(p.soften(polys(seeds), 0.6), UMBER, 0.8, rim=0.2)
    allm = p.soften(polys(sap + sage + cyp), 0.6)
    p.wash(p.soften(slide(allm, 1.2, 1.6), 1.6) * (1 - allm), UMBER, 0.35, rim=0)
    p.lift(allm, 0.75)
    for group, col, d in ((sap, SAP, 1.2), (sage, SAGE, 1.3), (cyp, CYPRESS, 1.0)):
        p.wash(p.soften(p.rough(polys(group), 0.5, 3, fine=0.4), 0.7), col, d, rim=0.2, flow=0.7, blotch=0.4)
    # the one plant grown furthest: bigger, darker, its leaves overlapping wet, its stem's shadow on the soil
    fx, fy = 196, 300
    big = [leaf(fx, fy, a, L, Wd) for a, L, Wd in ((-0.5, 30, 10), (0.8, 26, 9), (2.1, 29, 10), (3.4, 25, 9),
                                                   (4.8, 27, 9))]
    bm = p.soften(p.rough(polys(big), 0.6, 4, fine=0.4), 0.8)
    p.wash(p.soften(slide(bm, 3, 4), 3) * (1 - bm), UMBER, 0.6, rim=0)
    p.lift(bm, 0.85)
    for k, lf in enumerate(big):
        lm = p.soften(p.rough(polys([lf]), 0.6, 4, fine=0.4), 0.8)
        p.wash(lm, [CYPRESS, SAP, CYPRESS, SAGE, SAP][k], 1.15, rim=0.3, flow=0.7, blotch=0.4)
        p.wash(lm * ramp_x(fx - 20, fx + 20, 0.0, 1.0), CYPRESS, 0.3, rim=0)
    bud = p.soften(p.ellipse(fx, fy, 2.4, 2.4), 0.6)
    p.lift(bud, 0.9)
    p.wash(bud, GOLDEN, 1.1, rim=0.4)
    p.finish()
    return p


def contour():
    """True North: a pale map, cream and sage with a soft blue lake, covered edge to edge in contour lines round two
    hills and a hollow, every fifth line heavier; faint in the title's corner. Low on the right a big compass rose
    cropped by the page's edges, its points lit and shaded, two thin rings round it, and across it one dark needle
    pointing well off true north."""
    p = Paper(seed=491)
    sky(p, [CREAMW, RAW, SAGE], [(0, 344, 1.0, 1.0, 0.35), (0, 344, 0.3, 1.0, 0.25), (150, 344, 0.0, 1.0, 0.3)])
    patches(p, [(30, 320, 60, 40, CERUL, 0.45), (210, 120, 70, 60, SAGE, 0.3)])
    h = (1.0 * np.exp(-(((Xw - 104) / 80) ** 2 + ((Yw - 250) / 66) ** 2))
         + 0.7 * np.exp(-(((Xw - 40) / 60) ** 2 + ((Yw - 120) / 70) ** 2))
         + 0.6 * np.exp(-(((Xw - 220) / 50) ** 2 + ((Yw - 50) / 60) ** 2))
         - 0.5 * np.exp(-(((Xw - 30) / 40) ** 2 + ((Yw - 330) / 35) ** 2)))
    f = (h + 0.63) * 8
    d = np.abs(f - np.round(f))
    q = quiet(0.12)
    lines = p.rough(np.clip(1 - d / 0.11, 0, 1), 0.6, 6, fine=0.3)
    index = np.clip(1 - d / 0.16, 0, 1) * (np.abs(np.round(f) % 5) < 0.5)
    # the land tinted in wet bands between the lines, like a hand-coloured map: each step up a flat glaze with its
    # own pooled edge, sage low, ochre higher; paler in the title's corner
    lvl = np.floor(f)
    for i, col in enumerate([SAGE, SAGE, RAW, RAW, APRICOT, SIENNA]):
        band = (lvl >= np.percentile(lvl, 30) + i).astype(np.float32)
        band = p.soften(p.rough(band, 1.5, 14, fine=0.4), 0.6)
        p.wash(band * (0.35 + 0.65 * q) ** (1 + 0.5 * i), col, 0.16 + 0.03 * i, rim=1.0, flow=0.6, blotch=0.4)
    near = np.clip(1 - np.hypot(Xw - 188, Yw - 294) / 220, 0, 1)   # darkest round the compass
    p.wash(p.soften(lines, 0.5) * q * (0.4 + 0.6 * near), SIENNA, 0.7, rim=0.3, flow=0.5)
    p.wash(p.soften(index, 0.4) * q * (0.3 + 0.7 * near), UMBER, 0.75, rim=0.3)
    # the compass rose
    cx, cy, R, rot0 = 188, 294, 86, math.radians(-6)

    def P(r, a):
        a = a + rot0
        return (cx + r * math.sin(a), cy - r * math.cos(a))
    # one hand-drawn ring, a little uneven, with the N tick above it
    circ = [P(R * 0.92 * (1 + 0.012 * math.sin(3 * a + 1)), a) for a in np.linspace(0, 2 * math.pi, 240)]
    p.wash(p.soften(p.rough(p.stroke(circ, 0.8, taper=False), 0.2, 3), 0.4), UMBER, 0.65, rim=0)
    p.wash(p.soften(p.stroke([P(R * 0.95, 0), P(R * 1.08, 0)], 1.4, taper=False), 0.3), UMBER, 1.0, rim=0)
    # the rose: pale translucent washes, each point lit on one side
    for k in range(8):
        a = k * math.pi / 4
        L = R * 0.85 if k % 2 == 0 else R * 0.5
        wd = R * 0.17 if k % 2 == 0 else R * 0.12
        tipp, l1, r1 = P(L, a), P(wd, a - math.pi / 4), P(wd, a + math.pi / 4)
        lit_half = p.soften(p.rough(p.poly([(cx, cy), l1, tipp]), 0.3, 4), 0.5)
        sh_half = p.soften(p.rough(p.poly([(cx, cy), tipp, r1]), 0.3, 4), 0.5)
        p.wash(lit_half, RAW if k % 2 == 0 else SAGE, 0.35, rim=0.3, flow=0.6)
        p.wash(sh_half, SLATE if k % 2 == 0 else SAGE, 0.5, rim=0.3, flow=0.6)
    # the needle: slim, apart from the rose, its north half dark, its tail pale, turned 35 degrees off the N tick
    na = math.radians(35)
    fwd = p.soften(p.poly([P(R * 0.8, na), P(3.2, na + math.pi / 2), (cx, cy), P(3.2, na - math.pi / 2)]), 0.3)
    back = p.soften(p.poly([P(R * 0.62, na + math.pi), P(3.2, na + math.pi / 2), (cx, cy), P(3.2, na - math.pi / 2)]),
                    0.3)
    p.lift(np.maximum(fwd, back), 0.85)
    p.wash(fwd, INDIGO, 1.4, rim=0.5)
    p.wash(back, CREAMW, 0.6, rim=0.5)
    p.wash(back, SLATE, 0.35, rim=0)
    pivot = p.soften(p.ellipse(cx, cy, 2.8, 2.8), 0.3)
    p.lift(pivot, 0.9)
    p.wash(pivot, NIGHTW, 1.4, rim=0.3)
    p.finish()
    return p


SCENES = {"stones": stones, "lamp": lamp, "stars": stars, "sprouts": sprouts, "contour": contour}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/{name}-xl.png")
        p.save(f"out/{name}-sm.png", (352, 514))
