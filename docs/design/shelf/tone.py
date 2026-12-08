"""Shade drawn in the dots already there (shadow 3, Josef): a patch of whole grid cells that replaces the backdrop's
dots with bigger, darker ones, so the texture itself darkens. Nothing is layered over the old dots (each cell gets
its own paper first), and the patch is whole cells, so no dot is ever cut in half at its edge."""

PAPER, INK = '#fafaf7', '#111111'


def _rgb(h):
    h = h.lstrip('#')
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def _mix(a, b, t):   # t of b into a
    return [round(x + (y - x) * t) for x, y in zip(a, b)]


def _hex(c):
    return '#' + ''.join(f'{v:02x}' for v in c)


class Grid:
    """A backdrop of dots: tile origin (ox, oy), step, the dot's visible radius, its colour, and its opacity at a given
    y (the backdrops fade up the screen with a mask)."""

    def __init__(self, ox, oy, step, r, col, alpha):
        self.ox, self.oy, self.step, self.r, self.col, self.alpha = ox, oy, step, r, _rgb(col), alpha

    def cells(self, x0, y0, x1, y1):
        """The whole cells whose dot centre lies inside the box."""
        s = self.step
        k0 = int((x0 - self.ox) // s)
        j0 = int((y0 - self.oy) // s)
        k = k0
        while self.ox + k * s + s / 2 <= x1:
            cx = self.ox + k * s + s / 2
            if cx >= x0:
                j = j0
                while self.oy + j * s + s / 2 <= y1:
                    cy = self.oy + j * s + s / 2
                    if cy >= y0:
                        yield k, j, cx, cy
                    j += 1
            k += 1

    def dot(self, s, y):
        """The dot at shade s (0 = the backdrop as it is, 1 = darkest): it grows toward the cell and darkens toward
        ink, and the faded upper backdrop gains opacity with it, so the shade reads at any height."""
        a = self.alpha(y)
        a2 = a + (1 - a) * .8 * s
        col = _mix(self.col, _rgb(INK), .38 * s)
        r = self.r + (self.step * .39 - self.r) * s   # grows a little; the darkening does most of the work
        return r, _hex(_mix(_rgb(PAPER), col, a2))


def patch(g, x0, y0, x1, y1, shade, z=19):
    """Drawn under the shelf's ledge (z 20), so nothing of it ever shows on the ledge. An SVG of whole cells over the box: paper, then each cell's dot at shade(cx, cy). Cells where the shade is
    nothing are left out, so the backdrop shows through untouched."""
    s = g.step
    items = []
    for k, j, cx, cy in g.cells(x0, y0, x1, y1):
        v = shade(cx, cy)
        if v <= .01:
            continue
        r, c = g.dot(min(v, 1), cy)
        items.append((cx, cy, r, c))
    if not items:
        return ''
    X0 = min(i[0] for i in items) - s / 2
    Y0 = min(i[1] for i in items) - s / 2
    X1 = max(i[0] for i in items) + s / 2
    Y1 = max(i[1] for i in items) + s / 2
    # each cell's paper overlaps its neighbours by half a pixel, so no hairline seams show between cells
    body = ''.join(f'<rect x="{cx - s / 2 - X0 - .5:.2f}" y="{cy - s / 2 - Y0 - .5:.2f}" width="{s + 1}" height="{s + 1}"/>'
                   for cx, cy, _, _ in items)
    body = f'<g fill="{PAPER}">{body}</g>' + ''.join(
        f'<circle cx="{cx - X0:.2f}" cy="{cy - Y0:.2f}" r="{r:.2f}" fill="{c}"/>' for cx, cy, r, c in items)
    return (f'<svg class="tone" style="left:{X0 - .5:.2f}px;top:{Y0 - .5:.2f}px;z-index:{z}" width="{X1 - X0 + 1:.2f}" '
            f'height="{Y1 - Y0 + 1:.2f}" viewBox="-.5 -.5 {X1 - X0 + 1:.2f} {Y1 - Y0 + 1:.2f}">{body}</svg>')


def _clamp(v):
    return max(0., min(1., v))


def shadow(g, x, top, w, h, reach=34, z=19):
    """A book's shadow in the backdrop: beside its right edge, darkest at the edge and fading out over `reach`, coming
    in over the book's top 40px (the light falls from the upper left). Cells behind the book are drawn too; the book
    hides them."""
    edge = x + w

    def shade(cx, cy):
        d = cx - edge
        sx = _clamp(1 - d / reach) ** .7 if d > 0 else 1.
        sy = _clamp((cy - top - 4) / 40)
        return sx * sy

    return patch(g, edge - 2 * g.step, top, edge + reach, top + h, shade, z)


def slot(g, x, top, w, h, s=.6, z=19):
    """An empty place: every whole cell inside it, darker."""
    return patch(g, x, top, x + w, top + h, lambda cx, cy: s, z)


def floor_grid(col, top=342, height=558, bottom=900):
    """The search floor: dots 1.7/2.1px on 7px from (0, top), its mask opaque over the lowest 14%, fading to nothing
    at its top."""
    def alpha(y):
        f = (bottom - y) / height
        return 1. if f <= .14 else _clamp(1 - (f - .14) / .86)
    return Grid(0, top, 7, 1.9, col, alpha)


def bay_grid(top, bottom, ox=0):
    """The bay's back: ink dots 1/1.4px on 5px at 16%, fading in over its top 22%."""
    H = bottom - top
    return Grid(ox, top, 5, 1.2, INK, lambda y: .16 * _clamp((y - top) / (.22 * H)))


CSS = '.tone{position:absolute;display:block;pointer-events:none}.flt.sw::before{display:none}'
