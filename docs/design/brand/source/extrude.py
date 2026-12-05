"""True extrusion for the lettering: the exact shape a letter sweeps when pushed back along one direction.

The sweep is the Minkowski sum of the letter and a segment: the letter, its shifted copy, and a strip joining every
edge to its shifted twin. Every corner therefore runs back in one straight diagonal, holes included, with no steps."""
import re

from shapely.affinity import translate
from shapely.geometry import Polygon
from shapely.ops import unary_union

_TOK = re.compile(r'[MHVLCZ]|-?\d*\.?\d+')


def _rings(d, seg=16):
    toks = _TOK.findall(d)
    rings, cur, x, y, i, cmd = [], [], 0.0, 0.0, 0, None
    def num():
        nonlocal i
        v = float(toks[i]); i += 1
        return v
    while i < len(toks):
        t = toks[i]
        if t in 'MHVLCZ':
            cmd = t; i += 1
            if cmd == 'Z':
                if cur: rings.append(cur)
                cur = []
                continue
        if cmd == 'M':
            if cur: rings.append(cur)
            x, y = num(), num(); cur = [(x, y)]; cmd = 'L'
        elif cmd == 'H':
            x = num(); cur.append((x, y))
        elif cmd == 'V':
            y = num(); cur.append((x, y))
        elif cmd == 'L':
            x, y = num(), num(); cur.append((x, y))
        elif cmd == 'C':
            x1, y1, x2, y2, x3, y3 = (num() for _ in range(6))
            for k in range(1, seg + 1):
                t_ = k / seg; u = 1 - t_
                cur.append((u**3 * x + 3 * u * u * t_ * x1 + 3 * u * t_ * t_ * x2 + t_**3 * x3,
                            u**3 * y + 3 * u * u * t_ * y1 + 3 * u * t_ * t_ * y2 + t_**3 * y3))
            x, y = x3, y3
    if cur: rings.append(cur)
    return rings


def shape(d, ox=0.0):
    """An even-odd SVG path as a shapely geometry."""
    g = None
    for r in _rings(d):
        p = Polygon([(a + ox, b) for a, b in r]).buffer(0)
        g = p if g is None else g.symmetric_difference(p)
    return g


def sweep(g, dx, dy):
    parts = [g, translate(g, dx, dy)]
    polys = getattr(g, 'geoms', [g])
    for p in polys:
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)
            for (ax, ay), (bx, by) in zip(c, c[1:]):
                q = Polygon([(ax, ay), (bx, by), (bx + dx, by + dy), (ax + dx, ay + dy)])
                if q.area > 1e-6: parts.append(q)
    return unary_union(parts).buffer(0)


def to_d(g, nd=2):
    out = []
    for p in getattr(g, 'geoms', [g]):
        for ring in [p.exterior, *p.interiors]:
            c = list(ring.coords)[:-1]
            out.append('M' + 'L'.join(f'{a:.{nd}f} {b:.{nd}f}' for a, b in c) + 'Z')
    return ''.join(out)


def solid(g, dx, dy, turn=28):
    """The extrusion drawn as a real solid, for an open (outlined) depth: the back face, then every side face that
    turns toward the viewer, split only at sharp corners so curves stay one smooth surface with no facet lines.
    Painted back face, sides, front face in that order, each with the same stroke, every visible edge and fold
    comes out at one weight."""
    import math
    from shapely.geometry.polygon import orient
    sides = []
    for p in getattr(g, 'geoms', [g]):
        p = orient(p, 1.0)
        for ring, hole in [(p.exterior, False), *[(r, True) for r in p.interiors]]:
            c = list(ring.coords)[:-1]
            n = len(c)
            def vis(i):
                (ax, ay), (bx, by) = c[i], c[(i + 1) % n]
                ex_, ey_ = bx - ax, by - ay
                nx, ny = ey_, -ex_  # shapely orients holes the other way, so one rule fits both
                return nx * dx + ny * dy > 1e-9
            def ang(i):
                (ax, ay), (bx, by) = c[i], c[(i + 1) % n]
                return math.atan2(by - ay, bx - ax)
            def sharp(i):  # a corner at the start of edge i
                a = ang(i) - ang(i - 1)
                a = (a + math.pi) % (2 * math.pi) - math.pi
                return abs(math.degrees(a)) > turn
            # start at an edge that begins a run, so runs never wrap mid-way
            starts = [i for i in range(n) if vis(i) and (not vis(i - 1) or sharp(i))]
            for s in starts:
                run, i = [c[s]], s
                while True:
                    run.append(c[(i + 1) % n])
                    i = (i + 1) % n
                    if not vis(i) or sharp(i) or i == s: break
                quad = run + [(x + dx, y + dy) for x, y in reversed(run)]
                # how wide the face shows: an edge running nearly along the push is seen edge-on
                (ax, ay), (bx, by) = run[0], run[-1]
                L = math.hypot(bx - ax, by - ay) or 1
                width = abs((bx - ax) * dy - (by - ay) * dx) / L
                sides.append(('M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in quad) + 'Z', width))
    back = to_d(translate(g, dx, dy))
    return back, sides
