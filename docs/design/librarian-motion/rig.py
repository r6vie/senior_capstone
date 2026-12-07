"""A spring rig for the Librarian's spectacles.

The mark is three parts: two lenses (a rounded frame with a hole) and a bridge. Every frame is computed:
springs carry each channel toward its target, a lens can squash, close to a bar and bend into an arc, and the
bridge is a thick curve whose middle is its own soft spring, so it bends and wobbles behind the lenses.

The frames are baked into SMIL path morphs (one <animate> per part), so the board needs no script. The app
should run the same rig live (see the board's Build notes)."""
import math

KAP = 0.5523
W, H, R = 47.0, 40.0, 13.0           # a lens
HW, HH, HR = 23.0, 17.0, 4.0         # its hole
LC = (23.5, 20.0)                    # left lens centre in the glyph
RC = (80.5, 20.0)                    # right lens centre
PIV = (52.0, 20.0)                   # what the mark rotates around
FOOT = (52.0, 40.0)                  # what it squashes onto
BR_W = 11.0                          # bridge thickness
FPS = 60
SUB = 4


class Spring:
    """A damped spring: k stiffness, z damping ratio. Mass 1."""
    def __init__(self, v=0.0, k=420.0, z=0.6):
        self.x, self.v, self.k, self.z = v, 0.0, k, z

    def step(self, target, dt):
        c = 2 * self.z * math.sqrt(self.k)
        a = self.k * (target - self.x) - c * self.v
        self.v += a * dt
        self.x += self.v * dt
        return self.x


# channel: (rest value, stiffness, damping). Snappy for lids, softer for the head, softest for the bridge.
CH = {
    'x': (0, 260, .55), 'y': (0, 300, .5), 'rot': (0, 240, .5), 'sq': (0, 520, .42),
    'Lx': (0, 380, .55), 'Ly': (0, 380, .5), 'Lrot': (0, 380, .5), 'Lo': (1, 1400, .62), 'Lb': (0, 900, .55), 'Ld': (0, 900, .9),
    'Rx': (0, 380, .55), 'Ry': (0, 380, .5), 'Rrot': (0, 380, .5), 'Ro': (1, 1400, .62), 'Rb': (0, 900, .55), 'Rd': (0, 900, .9),
    'bb': (0, 520, .5),
}


def track(keys, t):
    keys = [k if len(k) == 3 else (k[0], k[1], 'step') for k in keys]
    """keys: [(time, value, 'step'|'ramp')]: the target at time t. A 'ramp' key is reached linearly from the one before."""
    val = keys[0][1]
    for i, (tk, v, mode) in enumerate(keys):
        if t < tk:
            if mode == 'ramp' and i > 0:
                t0, v0 = keys[i - 1][0], keys[i - 1][1]
                return v0 + (v - v0) * (t - t0) / (tk - t0)
            return val
        val = v
    return val


def simulate(T, tracks, over=None, warm=2):
    """Run every channel for T seconds, after warm-up loops so the loop is in its steady state; tracks maps
    channel -> keys, read modulo T. Returns per-frame dicts at FPS (n+1 frames, the last equal to the first)."""
    over = over or {}
    sp = {}
    for c, (rest, k, z) in CH.items():
        k, z = over.get(c, (k, z))
        sp[c] = Spring(rest, k, z)
    keys = {c: tracks.get(c, [(0, CH[c][0], 'step')]) for c in CH}
    n = int(round(T * FPS))
    dt = 1 / (FPS * SUB)
    frames = []
    for i in range(n * warm + n + 1):
        t = i / FPS
        if i >= n * warm:
            st = {c: sp[c].x for c in CH}
            st['vy'] = sp['y'].v
            frames.append(st)
        for j in range(SUB):
            tt = (t + j * dt) % T
            for c in CH:
                sp[c].step(track(keys[c], tt), dt)
    return frames


def rrect(cx, cy, w, h, r):
    """A rounded rectangle as 10 cubic segments from the top middle, clockwise; top and bottom edges in halves so they bend."""
    r = max(0.0, min(r, w / 2, h / 2))
    x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    k = r * KAP
    P = (cx, y0)
    segs = []

    def line(a, b):
        segs.append((((2 * a[0] + b[0]) / 3, (2 * a[1] + b[1]) / 3), ((a[0] + 2 * b[0]) / 3, (a[1] + 2 * b[1]) / 3), b))

    cur = (cx, y0)
    for b in [(x1 - r, y0)]:
        line(cur, b); cur = b
    segs.append(((x1 - r + k, y0), (x1, y0 + r - k), (x1, y0 + r))); cur = (x1, y0 + r)
    line(cur, (x1, y1 - r)); cur = (x1, y1 - r)
    segs.append(((x1, y1 - r + k), (x1 - r + k, y1), (x1 - r, y1))); cur = (x1 - r, y1)
    line(cur, (cx, y1)); cur = (cx, y1)
    line(cur, (x0 + r, y1)); cur = (x0 + r, y1)
    segs.append(((x0 + r - k, y1), (x0, y1 - r + k), (x0, y1 - r))); cur = (x0, y1 - r)
    line(cur, (x0, y0 + r)); cur = (x0, y0 + r)
    segs.append(((x0, y0 + r - k), (x0 + r - k, y0), (x0 + r, y0))); cur = (x0 + r, y0)
    line(cur, (cx, y0))
    return P, segs


def lens_geo(o, bend, drop):
    """Lens in its own space (centre 0,0). o: 1 open, 0 closed to a bar, above 1 wider. Returns subpaths and the bridge anchor (as a function of side)."""
    grow = max(0.0, o - 1)
    oc = min(1.0, max(0.0, o))
    h = 14 + (H - 14) * oc
    w = W * (.88 + .12 * oc)            # a closed lens is a solid, chunky lid, as heavy as the mark
    # drop 1: the lid comes down from the top and the bottom stays. drop 0: it closes toward the bridge's line,
    # so a closed lens and the bridge meet level
    cy = drop * (H - h) / 2 + (1 - drop) * -5 * (1 - oc)
    hh = HH * max(0.0, (oc - .3) / .7)
    hw = HW * (0.82 + 0.18 * oc) * min(1.0, hh / 3)   # the hole shrinks to a point, so no hairline is left
    hcy = cy + (1.5 if hh > 0 else 0) * 0  # the hole sits centred in the frame
    sx, sy = 1 + grow * .2, 1 + grow     # wide eyes grow mostly taller, so the lenses don't collide
    out = rrect(0, cy, w, h, min(R, h / 2))
    hole = rrect(0, hcy, hw, max(hh, 0.0001), min(HR, hh / 2))

    def deform(p):
        x, y = p
        y += bend * (1 - (x / (w / 2)) ** 2)
        return (x * sx, y * sy)

    def anchor(side):
        # inside the frame, so the bridge's cut end never shows; a blink doesn't move it, a lid lowered from the top does
        return deform((side * w * .36, drop * max(-6.5, cy - h / 2 + 8.5) + (1 - drop) * -6.5))   # 8.5: half the bridge plus the lid's rounded corner
    return out, hole, deform, anchor, h


def mk(st, side, lag=None):
    """The world transform for one lens: its own offset and rotation, then the whole mark's squash, rotation and move."""
    p = 'L' if side < 0 else 'R'
    g = st
    if lag:                              # the lens a beat behind, but only a little: a fast fall must not shear it
        g = dict(lag)
        for k in ('x', 'y'):
            g[k] = st[k] + max(-3, min(3, lag[k] - st[k]))
    c = LC if side < 0 else RC
    lr = math.radians(st[p + 'rot'])
    gr = math.radians(g['rot'])
    sq = g['sq'] - min(.1, abs(g['vy']) * 0.0007)   # stretch along fast vertical moves
    sx, sy = 1 + sq, 1 / (1 + sq)

    def T(pt):
        x, y = pt
        x, y = x * math.cos(lr) - y * math.sin(lr), x * math.sin(lr) + y * math.cos(lr)
        x, y = x + c[0] + st[p + 'x'], y + c[1] + st[p + 'y']
        x, y = FOOT[0] + (x - FOOT[0]) * sx, FOOT[1] + (y - FOOT[1]) * sy
        dx, dy = x - PIV[0], y - PIV[1]
        x, y = PIV[0] + dx * math.cos(gr) - dy * math.sin(gr), PIV[1] + dx * math.sin(gr) + dy * math.cos(gr)
        return (x + g['x'], y + g['y'])
    return T


def f(v):
    s = f'{v:.1f}'
    return '0' if s in ('-0.0', '0.0') else s.rstrip('0').rstrip('.') if '.' in s else s


def path_of(sub, fn):
    start, segs = sub
    a = fn(start)
    d = f'M{f(a[0])} {f(a[1])}'
    for c1, c2, b in segs:
        p1, p2, p3 = fn(c1), fn(c2), fn(b)
        d += f'C{f(p1[0])} {f(p1[1])} {f(p2[0])} {f(p2[1])} {f(p3[0])} {f(p3[1])}'
    return d + 'Z'


def nums(sub, fn):
    start, segs = sub
    o = list(fn(start))
    for s in segs:
        for p in s:
            o += list(fn(p))
    return o


def bake(frames, lag_frames=2):
    """Per frame: left path, right path, bridge path, bridge width, and a flat list of numbers for simplifying."""
    mid = None
    msp = [Spring(0, *CH['bb'][1:]), Spring(0, *CH['bb'][1:])]
    out = []
    m = max(1, len(frames) - 1)
    for ii in range(len(frames) + m):    # one pass to warm the bridge's spring, then the pass we keep
        i = ii - m if ii >= m else ii
        st = frames[i]
        lag = frames[(i - lag_frames) % m]
        parts, anchors, hs = [], [], []
        for side in (-1, 1):
            p = 'L' if side < 0 else 'R'
            o, hole, deform, anchor, h = lens_geo(st[p + 'o'], st[p + 'b'], st[p + 'd'])
            T = mk(st, side, lag if side > 0 else None)
            fn = lambda q, T=T, deform=deform: T(deform(q))
            parts.append((o, hole, fn))
            anchors.append(T(anchor(-side)))
            hs.append(h)
        (ax, ay), (bx, by) = anchors
        tx, ty = (ax + bx) / 2, (ay + by) / 2 + st['bb']
        if mid is None:
            msp[0].x, msp[1].x = tx, ty
        for _ in range(SUB):
            msp[0].step(tx, 1 / (FPS * SUB)); msp[1].step(ty, 1 / (FPS * SUB))
        # the bridge's middle lags on its own spring, but it may only sag a little: a bulge pokes over a lowered lid
        cy_ = (ay + by) / 2
        mid = (msp[0].x, max(cy_ - .5, min(cy_ + 3.5, msp[1].x)))   # a little sag, never a bulge, never a kink
        qx, qy = 2 * mid[0] - (ax + bx) / 2, 2 * mid[1] - (ay + by) / 2
        bw = BR_W * max(.82, min(1, min(hs) / 18))
        dL = path_of(parts[0][0], parts[0][2]) + path_of(parts[0][1], parts[0][2])
        dR = path_of(parts[1][0], parts[1][2]) + path_of(parts[1][1], parts[1][2])
        dB = f'M{f(ax)} {f(ay)}Q{f(qx)} {f(qy)} {f(bx)} {f(by)}'
        vec = (nums(parts[0][0], parts[0][2]) + nums(parts[0][1], parts[0][2]) + nums(parts[1][0], parts[1][2])
               + nums(parts[1][1], parts[1][2]) + [ax, ay, qx, qy, bx, by, bw])
        if ii >= m or len(frames) == 1:
            out.append((dL, dR, dB, bw, vec))
    return out[-len(frames):]


def simplify(vecs, tol=0.14):
    """Keep only the frames that linear interpolation can't stand in for (Douglas-Peucker in time)."""
    n = len(vecs)
    keep = {0, n - 1}
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        worst, wi = 0, None
        for i in range(a + 1, b):
            u = (i - a) / (b - a)
            e = max(abs(vecs[i][j] - (vecs[a][j] + (vecs[b][j] - vecs[a][j]) * u)) for j in range(len(vecs[i])))
            if e > worst:
                worst, wi = e, i
        if worst > tol:
            keep.add(wi)
            stack += [(a, wi), (wi, b)]
    return sorted(keep)


def svg(gid, T, tracks, over=None, cls='lsr', pad=10, op=None):
    """An animated glyph, looping every T seconds, with an id so other copies can <use> it. op: optional opacity keys
    [(t, v)], for an entrance that has to hide while the loop resets."""
    frames = simulate(T, tracks, over)
    bk = bake(frames)
    bk[-1] = bk[0]                       # the loop closes exactly on its first frame
    ks = simplify([b[4] for b in bk])
    kt = ';'.join(('%.4f' % (i / (len(bk) - 1))) for i in ks)
    def an(attr, vals):
        return f'<animate attributeName="{attr}" dur="{T}s" repeatCount="indefinite" values="{";".join(vals)}" keyTimes="{kt}"/>'
    L = [bk[i][0] for i in ks]
    Rr = [bk[i][1] for i in ks]
    B = [bk[i][2] for i in ks]
    BW = [f(bk[i][3]) for i in ks]
    oa = ''
    if op:
        oa = (f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" '
              f'values="{";".join(str(v) for _, v in op)}" keyTimes="{";".join("%.4f" % (t / T) for t, _ in op)}"/>')
    body = (f'<g id="{gid}">{oa}'
            f'<path fill-rule="evenodd" d="{L[0]}">{an("d", L)}</path>'
            f'<path fill-rule="evenodd" d="{Rr[0]}">{an("d", Rr)}</path>'
            f'<path fill="none" stroke="currentColor" stroke-width="{BW[0]}" d="{B[0]}">{an("d", B)}{an("stroke-width", BW)}</path>'
            '</g>')
    return wrap(body, cls, pad), len(ks)


def wrap(body, cls='lsr', pad=10, vb=None):
    vb = vb or f'{-pad - 6} {-pad - 4} {104 + 2 * pad + 12} {40 + 2 * pad + 8}'
    return (f'<svg class="{cls}" viewBox="{vb}" aria-hidden="true" fill="currentColor">'
            f'<g transform="skewX(-7) translate(2.5 0)">{body}</g></svg>')


def use(gid, cls='lsr', pad=10):
    return wrap(f'<use href="#{gid}"/>', cls, pad)


def still(o=(1, 1), cls='lsr', pad=10, vb=None):
    """A static frame of the rig: for checking that the rest pose matches the approved glyph."""
    st = {c: v[0] for c, v in CH.items()}
    st['vy'] = 0
    st['Lo'], st['Ro'] = o
    dL, dR, dB, bw, _ = bake([st])[0]
    return wrap(f'<path fill-rule="evenodd" d="{dL}"/><path fill-rule="evenodd" d="{dR}"/>'
                f'<path fill="none" stroke="currentColor" stroke-width="{f(bw)}" d="{dB}"/>', cls, pad, vb)


def frame_svg(T, tracks, t, over=None, cls='lsr', pad=10):
    """One still frame of a timeline, at t seconds: for drawing a move frame by frame."""
    frames = simulate(T, tracks, over)
    bk = bake(frames)
    dL, dR, dB, bw, _ = bk[int(round(t * FPS)) % len(bk)]
    body = (f'<path fill-rule="evenodd" d="{dL}"/><path fill-rule="evenodd" d="{dR}"/>'
            f'<path fill="none" stroke="currentColor" stroke-width="{f(bw)}" d="{dB}"/>')
    return wrap(body, cls, pad)
