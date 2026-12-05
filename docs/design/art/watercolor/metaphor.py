"""Watercolour covers that stand for the shape of a member's story rather than their job (Josef, 2026-12-05: "really
think about what the app is about and what covers people really want"; then "do the first 5 ... think about how
each one can stand out among all of our covers"). Each owns one signature no other cover on the shelf has:

  door     the turn: the darkest cover, a dim room, a door swung open on a bright garden, its light on the floor
  thread   untangling: the whole cover a soft pile of wavy thread, pale in the title's corner
  stair    the slow climb: a spiral stair seen from straight above, soft wet treads winding down to a lit floor
  ripple   impact: full-bleed rings spreading from one point across still water
  boat     setting out: one small white paper boat on a huge field of reflected evening sky

Same rules as every cover: the title corner (world x 18-200, y 20-175) stays calm; left of x ~200 nothing rises
above y ~180; light from the left (the door's light, its subject, comes from the right); no colour that could pass
for the UI red. Grounds are a few large shaped wet patches, not an even mottle; nothing is outlined.

python3 metaphor.py [door|thread|stair|ripple|boat ...] -> out/<name>-xl.png and out/<name>-sm.png"""
import math
import sys
import numpy as np
sys.path.insert(0, ".")
from paint import Paper, ramp_y, ramp_x, blur, S, W, H
from abstract import (ULTRA, CERUL, PAYNE, SIENNA, RAW, ROSE, SAP, UMBER, TERRA, VIOLET, APRICOT, SAGE, TEAL,
                      CYPRESS, MAUVE, LEMON, Xw, Yw, sky)
from abstract2 import INDIGO, BLUSH, SLATE, GOLDEN
from still import slide, MUSTARD, CREAMW, PLUM

NIGHTW = "#2E2A3E"


def ring(cx, cy, r, w, squash=1.0):
    """A soft band of width w on the ellipse of radius r (vertical radius r * squash)."""
    e = np.sqrt((Xw - cx) ** 2 + ((Yw - cy) / squash) ** 2)
    return np.clip(1 - np.abs(e - r) / w, 0, 1).astype(np.float32)


def spline(ctrl, n=24):
    """A smooth curve through the control points (Catmull-Rom), as a dense polyline."""
    pts = [ctrl[0]] + list(ctrl) + [ctrl[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
    out.append(ctrl[-1])
    return out


def patches(p, shapes):
    """A ground built from a few large shaped wet patches: (cx, cy, rx, ry, colour, density) each, soft-edged."""
    for cx, cy, rx, ry, col, d in shapes:
        m = p.soften(p.rough(p.ellipse(cx, cy, rx, ry), 6, 30, fine=0.3), max(rx, ry) * 0.18)
        p.wash(m, col, d, rim=0.35, flow=0.6, blotch=0.3)


def door():
    """The Door Left Open: a dim room in indigo; on the right a door stands open, its leaf swung in toward us off the
    page's edge, onto a bright afternoon: sky, a band of trees, a gold lawn. Its light warms the jamb and the wall
    round the frame and falls across the floorboards as a long wedge reaching toward the bottom left."""
    p = Paper(seed=401)
    sky(p, [INDIGO, NIGHTW], [(0, 344, 0.9, 1.0, 0.9), (0, 344, 0.7, 1.0, 0.5)])
    patches(p, [(40, 60, 120, 90, NIGHTW, 0.5), (190, 120, 90, 110, UMBER, 0.35), (60, 230, 110, 70, INDIGO, 0.4)])
    fy = 296                                                    # where the floor meets the wall
    floor = p.rough(p.poly([(-20, fy), (260, fy - 1), (260, 360), (-20, 360)]), 0.3, 14, fine=0.2)
    p.wash(floor, UMBER, 0.8, rim=0.3, flow=0.5)
    p.wash(floor * ramp_y(fy, 344, 0.0, 1.0), NIGHTW, 0.7, rim=0, flow=0.5)
    base = p.soften(p.rough(p.poly([(-20, fy - 4), (260, fy - 5), (260, fy), (-20, fy + 1)]), 0.3, 8), 0.8)
    p.wash(base * ramp_x(0, 170, 0.0, 1.0), NIGHTW, 0.6, rim=0)  # the skirting, fading out to the left
    x0, x1, y0 = 170, 222, 172
    opening = p.rough(p.poly([(x0, y0), (x1, y0), (x1, fy), (x0, fy)]), 0.12, 3)
    frame = p.rough(p.poly([(x0 - 6, y0 - 7), (x1 + 5, y0 - 7), (x1 + 5, fy), (x0 - 6, fy)]), 0.15, 3)
    # light on the wall round the door, warmest close in
    glow = p.soften(opening, 24) * (1 - frame)
    p.lift(glow, 0.5)
    p.wash(glow, APRICOT, 0.6, rim=0, flow=0.5)
    p.wash(p.soften(opening, 8) * (1 - frame), GOLDEN, 0.4, rim=0)
    p.wash(frame * (1 - opening), UMBER, 0.9, rim=0.6)
    jamb = p.rough(p.poly([(x0 - 6, y0 - 7), (x0, y0), (x0, fy), (x0 - 6, fy)]), 0.1, 2)
    p.lift(jamb, 0.6)
    p.wash(jamb, RAW, 0.9, rim=0.5)                             # the left jamb's face, lit from the doorway
    # the view out: sky, trees, lawn, three flat patches
    p.lift(opening, 0.97)
    p.wash(opening * (Yw < 222), CERUL, 0.75, rim=0.5, flow=0.5)
    trees = np.maximum.reduce([p.ellipse(x0 + 4, 236, 14, 18), p.ellipse(x0 + 22, 226, 15, 20),
                               p.ellipse(x0 + 40, 232, 14, 17), p.ellipse(x1 - 2, 238, 10, 14),
                               p.poly([(x0, 238), (x1, 238), (x1, 262), (x0, 262)])])
    trees = p.rough(trees, 0.8, 5) * opening
    p.wash(trees, SAP, 1.0, rim=0.8, flow=0.5)
    p.wash(trees * ramp_x(x0, x1, 0.0, 1.0), CYPRESS, 0.7, rim=0)
    lawn = p.rough(p.poly([(x0, 256), (x1, 252), (x1, fy), (x0, fy)]), 0.4, 6) * opening
    p.wash(lawn, GOLDEN, 0.9, rim=0.6, flow=0.5)
    p.wash(lawn * ramp_y(252, fy, 0.0, 1.0), SAP, 0.35, rim=0)
    # the door's leaf, swung in toward us on its right hinge and cut by the page's edge; its edge catches the light
    leaf = p.rough(p.poly([(x1 + 5, y0 - 7), (252, y0 - 22), (252, fy + 14), (x1 + 5, fy)]), 0.15, 3)
    p.lift(leaf, 0.6)
    p.wash(leaf, INDIGO, 1.1, rim=0.6, flow=0.5)
    p.wash(leaf * ramp_x(x1, 252, 0.0, 1.0), NIGHTW, 0.8, rim=0)
    edge_ = p.rough(p.poly([(x1 + 5, y0 - 7), (x1 + 9, y0 - 8), (x1 + 9, fy + 1), (x1 + 5, fy)]), 0.05, 2)
    p.lift(edge_, 0.8)
    p.wash(edge_, APRICOT, 0.6, rim=0.3)
    # the wedge of light on the floor, fanning out from the threshold toward us and to the left
    wedge = p.soften(p.rough(p.poly([(x0, fy), (x1, fy), (156, 362), (-60, 362)]), 0.4, 6, fine=0.2), 1.2)
    p.lift(wedge * ramp_y(fy, 360, 1.0, 0.6), 0.82)
    p.wash(wedge, APRICOT, 0.75, rim=0.3, flow=0.5)
    p.wash(wedge * ramp_y(fy, 350, 0.0, 1.0), ROSE, 0.35, rim=0)
    p.wash(wedge * ramp_y(fy, 322, 1.0, 0.0), LEMON, 0.45, rim=0)
    # broad floorboards toward the door: every other board one value step darker
    vx = (x0 + x1) / 2
    edges = [-150, -70, 0, 64, 124, 184, 250, 320]
    for k in range(0, len(edges) - 1, 2):
        a, b = edges[k], edges[k + 1]
        board = p.rough(p.poly([(vx + (a - vx) * 0.12, fy + 1), (vx + (b - vx) * 0.12, fy + 1), (b, 362), (a, 362)]),
                        0.3, 8)
        p.wash(board * floor, UMBER, 0.35, rim=0.4, flow=0.5)
    # the leaf's shadow on the floor, dark and clean on the right of the wedge
    sh = p.soften(p.rough(p.poly([(x1 + 5, fy), (252, fy + 14), (252, 362), (196, 362)]), 0.4, 6), 1.5)
    p.wash(sh * floor * (1 - wedge), NIGHTW, 0.9, rim=0.4, flow=0.5)
    p.finish()
    return p


def thread():
    """Pulling the Thread: the whole cover a soft pile of thread, long wavy strands lying in loose bundles of blues and
    teal on pale linen, one mustard strand running through them; the strands sparse and pale in the title's corner,
    thick and deep toward the lower right, darker wherever they cross."""
    p = Paper(seed=411)
    sky(p, [RAW, APRICOT, SAGE], [(0, 344, 0.6, 0.9, 0.3), (0, 344, 0.2, 1.0, 0.22), (150, 344, 0.0, 1.0, 0.2)])
    rng = np.random.default_rng(412)
    calm = np.clip(ramp_y(90, 250, 0.0, 1.0) + ramp_x(150, 236, 0.0, 0.7), 0, 1) ** 1.4
    xs = np.linspace(-40, 276, 140)
    cols = [ULTRA, INDIGO, TEAL, CERUL, ULTRA, INDIGO]
    free = p.soften(p.ellipse(204, 300, 34, 26), 10)
    base = -30.0
    k = 0
    while base < 380:
        slope, amp, lam = rng.uniform(0.1, 0.3), rng.uniform(10, 20), rng.uniform(150, 240)
        ph, amp2, ph2 = rng.uniform(0, 2 * math.pi), rng.uniform(1, 3), rng.uniform(0, 2 * math.pi)
        n = rng.integers(3, 10)
        col = cols[k % len(cols)]
        for j in range(n):
            off = j * rng.uniform(2.6, 3.6)
            ys = (base + off + slope * (xs + 40) + amp * np.sin(2 * math.pi * xs / lam + ph + j * 0.06)
                  + amp2 * np.sin(2 * math.pi * xs / (lam * 0.5) + ph2 + j * 0.2))
            m = p.rough(p.stroke(list(zip(xs, ys)), rng.uniform(1.5, 2.2), taper=False), 0.1, 4, fine=0.2)
            m = m * (1 - free)
            p.wash(p.soften(slide(m, 1.6, 2.0), 1.2) * (1 - m) * calm, VIOLET, 0.3, rim=0)
            p.wash(m * (0.06 + 0.94 * calm), col, 0.75, rim=0.8, flow=0.5, blotch=0.3)
        base += rng.uniform(16, 44) + (26 if k == 5 else 0)
        k += 1
    # two bundles crossing steeply
    for x0, x1, col in ((40, 236, INDIGO), (236, 120, TEAL)):
        for j in range(5):
            ys = np.linspace(120, 380, 140)
            xx = x0 + (x1 - x0) * (ys - 120) / 260 + 9 * np.sin(ys / 40 + j * 0.15) + j * 3.0
            m = p.rough(p.stroke(list(zip(xx, ys)), 1.8, taper=False), 0.1, 4, fine=0.2)
            p.wash(m * (0.06 + 0.94 * calm) * (1 - free), col, 0.7, rim=0.7, flow=0.5, blotch=0.3)
    # the gold thread: through the weave, then pulled out free into open paper at the lower right, a loose curl
    gold = spline([(-20, 170), (40, 196), (90, 222), (130, 246), (160, 268), (184, 290), (204, 304), (218, 298),
                   (214, 286), (202, 290), (206, 300)], 16)
    m = p.rough(p.stroke(gold, 3.2, taper=False), 0.1, 4, fine=0.2)
    p.wash(p.soften(slide(m, 2, 2.5), 1.2) * (1 - m) * calm, UMBER, 0.45, rim=0)
    p.lift(m * (0.1 + 0.9 * calm), 0.8)
    p.wash(m * (0.1 + 0.9 * calm), MUSTARD, 1.15, rim=0.6, flow=0.5)
    p.wash(m * (0.1 + 0.9 * calm), SIENNA, 0.3, rim=0)
    p.finish()
    return p


def stair():
    """The Long Climb: flights of steps seen side-on, layered like hills, the nearest warm and dark at the bottom,
    each flight behind it paler and higher, climbing off the right edge into a warm light. Every step is a soft
    wet block with rounded corners, no hard edges; the title's corner is open sky."""
    p = Paper(seed=421)
    sky(p, [APRICOT, CERUL, SLATE], [(0, 344, 0.2, 0.7, 0.6), (0, 344, 0.9, 0.2, 0.55), (0, 200, 0.6, 0.0, 0.35)])
    glow = p.soften(p.ellipse(250, 150, 90, 70), 40)
    p.lift(glow, 0.5)
    p.wash(glow, APRICOT, 0.6, rim=0)

    def flight(x0, y0, tread, riser, round_):
        # the profile: flat treads and upright risers from (x0, y0) up to the right edge, ground below
        pts = [(-20, y0), (x0, y0)]
        x, y = x0, y0
        while x < 260:
            pts += [(x, y - riser), (x + tread, y - riser)]
            x, y = x + tread, y - riser
        pts += [(260, y), (260, 380), (-20, 380)]
        return p.soften(p.rough(p.poly(pts), 0.3, 8, fine=0.15), round_)

    # back to front: (x0, y0, tread, riser, colour, density, shade)
    layers = [(70, 262, 30, 16, SLATE, 0.65, VIOLET),
              (0, 310, 38, 22, ROSE, 0.55, VIOLET),
              (20, 350, 46, 30, SIENNA, 0.8, UMBER)]
    for x0, y0, tread, riser, col, d, shade in layers:
        m = flight(x0, y0, tread, riser, 3.2)
        p.lift(m, 0.6)
        p.wash(m, col, d, rim=0.6, flow=0.5, blotch=0.15)
        # each riser a soft shade just under its tread edge: the light is from the upper right
        x, y = x0, y0
        while x < 260:
            face = p.soften(p.poly([(x - 2, y + 2), (x - 2, y - riser + 1), (x + tread * 0.3, y - riser + 1),
                                    (x + tread * 0.12, y + 2)]), 3.0) * m
            p.wash(face, shade, d * 0.5, rim=0.15, flow=0.4)
            x, y = x + tread, y - riser
        # the flight darkens toward its foot, where it meets the one in front
        p.wash(m * ramp_y(y0 - 60, y0 + 30, 0.0, 1.0), shade, d * 0.35, rim=0)
    p.finish()
    return p


def ripple():
    """Small Stones: still water seen from just above, teal deepening to indigo, a large pale patch of reflected sky
    and a darker one; broad rings spread from one bright point low on the left, widening and fading as they go,
    stilled in the title's corner; a single ginkgo leaf riding a crest at the lower right."""
    p = Paper(seed=431)
    sky(p, [TEAL, ULTRA, INDIGO], [(0, 344, 0.8, 1.0, 0.8), (0, 344, 0.3, 1.0, 0.6), (200, 344, 0.0, 1.0, 0.5)])
    sky_ = p.soften(p.rough(p.ellipse(70, 70, 120, 80), 8, 40), 24)
    p.lift(sky_, 0.4)
    p.wash(sky_, APRICOT, 0.25, rim=0, flow=0.5)
    patches(p, [(150, 210, 120, 50, TEAL, 0.3), (230, 130, 50, 70, ULTRA, 0.25)])
    cx, cy, sq = 64, 292, 0.82
    ang = np.arctan2((Yw - cy) / sq, Xw - cx)
    rng = np.random.default_rng(432)
    calm = np.clip(ramp_y(110, 230, 0.15, 1.0) + ramp_x(150, 236, 0.0, 0.85), 0, 1)   # the title's corner stays still
    rad = 9.0
    radii = []
    while rad < 340:
        radii.append(rad)
        w = 1.8 + rad * 0.09
        amp = math.exp(-rad / 150)
        k1, k2 = rng.integers(2, 5), rng.uniform(0, 2 * math.pi)
        brk = np.clip(0.75 + 0.45 * np.sin(k1 * ang + k2), 0, 1) if rad > 40 else 1.0
        crest = p.soften(p.rough(np.clip(ring(cx, cy, rad, w, sq) * 2, 0, 1), 0.8, 14, fine=0.2), 0.6) * brk * calm
        trough = p.soften(p.rough(np.clip(ring(cx, cy, rad - w * 1.5, w * 0.9, sq) * 2, 0, 1), 0.8, 14, fine=0.2),
                          0.6) * brk * calm
        p.wash(trough, INDIGO, 0.85 * amp + 0.1, rim=1.0, flow=0.5)
        p.lift(crest, 0.5 * amp + 0.08)
        p.wash(crest, TEAL, 0.35 * amp, rim=0.8, flow=0.5)
        rad = rad * 1.42 + 3
    # where the stone went in: the brightest note, a small lifted ring and a few droplets still falling back
    p.lift(p.soften(p.ellipse(cx, cy, 3.2, 2.6), 0.6), 0.85)
    p.lift(ring(cx, cy, 5.5, 1.4, sq), 0.6)
    for dx, dy, rr in [(-7, -12, 1.4), (6, -16, 1.1), (11, -8, 0.9)]:
        p.lift(p.soften(p.ellipse(cx + dx, cy + dy, rr, rr), 0.3), 0.85)
    # the ginkgo leaf on a crest, turned along the ring, a soft shade under it
    rc = radii[6]
    phi = math.radians(14)
    lx, ly = cx + rc * math.cos(phi), cy + rc * math.sin(phi) * sq
    rot = phi + math.pi / 2 - 0.2
    cr, sr = math.cos(rot), math.sin(rot)

    def R(u, v):
        return (lx + u * cr - v * sr, ly + u * sr + v * cr)
    fan = [R(0, 0)] + [R(20 * math.cos(a), -17 * math.sin(a)) for a in np.linspace(math.radians(20), math.radians(160),
                                                                                   14)]
    notch = p.rough(p.poly([R(0, -6), R(-3, -17), R(3, -17)]), 0.2, 2)
    leaf = p.rough(p.poly(fan), 0.6, 4, fine=0.4) * (1 - notch)
    stem = p.rough(p.stroke([R(0, 0), R(3, 9), R(8, 13)], 1.1, taper=False), 0.1, 2)
    lm = np.clip(np.maximum(leaf, stem), 0, 1)
    p.wash(p.soften(slide(lm, 3, 4), 2) * (1 - lm), NIGHTW, 0.7, rim=0)
    p.lift(lm, 0.95)
    p.wash(lm, MUSTARD, 1.15, rim=0.9, flow=0.5)
    p.wash(lm * ramp_x(lx - 18, lx + 18, 0.0, 1.0), SIENNA, 0.5, rim=0)
    for a in np.linspace(math.radians(35), math.radians(145), 6):              # its fanned veins
        p.wash(p.soften(p.stroke([R(0, -1), R(17 * math.cos(a), -14 * math.sin(a))], 0.5, taper=False), 0.2) * leaf,
               SIENNA, 0.5, rim=0)
    p.finish()
    return p


def boat():
    """Setting Out: a puddle holds the whole evening sky upside down: warm peach far off at the top
    deepening to violet near us, reflected clouds lit rose; one small white paper boat low on the right, its
    reflection a darker broken copy beneath it, a soft wake opening behind it."""
    p = Paper(seed=441)
    sky(p, [APRICOT, ROSE, MAUVE, ULTRA], [(0, 220, 1.0, 0.2, 0.8), (40, 260, 0.0, 1.0, 0.5),
                                           (150, 344, 0.0, 1.0, 0.8), (220, 344, 0.0, 1.0, 0.9)])
    for pts in [[(-30, 104), (190, 92), (176, 106), (-30, 122)],                   # one long band
                [(120, 188), (176, 182), (170, 192), (118, 197)],                  # a short broken one
                [(186, 180), (260, 172), (260, 184), (182, 189)],
                [(-30, 236), (80, 222), (70, 234), (-30, 250)]]:                   # one lower, angled
        c = p.soften(p.rough(p.poly(pts), 4, 22), 5)
        p.wash(c, MAUVE, 0.5, rim=0.4, flow=0.6, blotch=0.4)
        p.wash(p.soften(slide(c, 0, -2.5), 1.5) * c, ROSE, 0.5, rim=0)          # lit rose on the near edge
    # the asphalt: wraps the lower left corner and runs up the left side; a darker wet rim along the puddle
    bx, wl = 176, 282                                               # the boat's centre and waterline
    hull = p.rough(p.poly([(bx - 27, wl - 12), (bx + 27, wl - 12), (bx + 17, wl), (bx - 17, wl)]), 0.15, 2)
    tipl = p.rough(p.poly([(bx - 27, wl - 12), (bx - 31, wl - 17), (bx - 20, wl - 12)]), 0.1, 2)
    tipr = p.rough(p.poly([(bx + 27, wl - 12), (bx + 31, wl - 17), (bx + 20, wl - 12)]), 0.1, 2)
    sail_l = p.rough(p.poly([(bx - 17, wl - 12), (bx - 1, wl - 44), (bx, wl - 12)]), 0.1, 2)
    sail_r = p.rough(p.poly([(bx, wl - 12), (bx - 1, wl - 44), (bx + 17, wl - 12)]), 0.1, 2)
    bm = np.clip(np.maximum.reduce([hull, tipl, tipr, sail_l, sail_r]), 0, 1)
    # its reflection: the boat flipped below the waterline, solid, a step darker than the boat, two wavy breaks
    flip = np.zeros_like(bm)
    wy = int(wl * S)
    span = min(wy, H - wy)
    flip[wy:wy + span] = bm[wy - span:wy][::-1]
    gaps = np.zeros_like(bm)
    for gy, gw in [(wl + 9, 1.3), (wl + 19, 1.8), (wl + 31, 2.4)]:
        gaps = np.maximum(gaps, p.rough(p.stroke([(bx - 40, gy), (bx - 10, gy + 1.2), (bx + 12, gy - 0.8),
                                                  (bx + 40, gy + 0.6)], gw, taper=False), 0.4, 4))
    refl = p.soften(flip, 0.6) * (1 - gaps) * ramp_y(wl, wl + 46, 1.0, 0.45)
    p.lift(refl, 0.6)
    p.wash(refl, VIOLET, 0.55, rim=0.5)
    p.wash(refl * (Xw > bx), SLATE, 0.35, rim=0)
    # the wake: two soft wash strokes opening behind the boat to the left
    for dy in (-1, 1):
        wk = p.soften(p.rough(p.stroke([(bx - 18, wl + dy), (bx - 44, wl + 6 * dy + 3), (bx - 72, wl + 11 * dy + 6)],
                                       3.0), 0.4, 4), 1.4)
        p.lift(wk * ramp_x(bx - 80, bx - 18, 0.0, 1.0), 0.3)
    # the boat: paper white, the lit facets on the left barely tinted, the shaded ones violet and slate
    p.lift(bm, 0.97)
    p.wash(bm, CREAMW, 0.35, rim=0.8)
    p.wash(sail_r, VIOLET, 0.75, rim=0.6)
    p.wash(sail_r * ramp_x(bx, bx + 17, 0.0, 1.0), SLATE, 0.35, rim=0)
    p.wash(hull * ramp_y(wl - 12, wl, 0.0, 1.0), VIOLET, 0.45, rim=0)
    p.wash(tipr, VIOLET, 0.6, rim=0.5)
    p.wash(hull * ramp_x(bx - 10, bx + 27, 0.0, 1.0) * ramp_y(wl - 12, wl, 0.3, 1.0), SLATE, 0.3, rim=0)
    p.wash(p.soften(p.stroke([(bx - 1, wl - 44), (bx, wl - 12)], 0.6, taper=False), 0.2), SLATE, 0.6, rim=0)
    p.wash(p.soften(p.stroke([(bx - 26, wl - 12), (bx + 26, wl - 12)], 0.6, taper=False), 0.2), SLATE, 0.5,
           rim=0)                                                               # the fold along the hull's top
    p.finish()
    return p


SCENES = {"door": door, "thread": thread, "stair": stair, "ripple": ripple, "boat": boat}

if __name__ == "__main__":
    for name in sys.argv[1:] or SCENES:
        p = SCENES[name]()
        p.save(f"out/{name}-xl.png")
        p.save(f"out/{name}-sm.png", (352, 514))
