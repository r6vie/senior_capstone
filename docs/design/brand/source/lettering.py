"""Trove's lettering, the approved brand (2026-12-05): TROVE drawn as manga-title lettering with an open block
extrusion, and the Librarian's burst as vector wedges. Run export.py to regenerate the SVGs in ../assets.
Needs shapely: `uv run --no-project --with shapely python export.py`."""
import functools
import math
import random

import extrude as ex

_n = [0]


def nid(p):
    _n[0] += 1
    return f'{p}{_n[0]}'


def dots(pid, r=1.15, g=5, col='var(--ink)'):
    return (f'<pattern id="{pid}" width="{g}" height="{g}" patternUnits="userSpaceOnUse">'
            f'<circle cx="{g/2}" cy="{g/2}" r="{r}" fill="{col}"/></pattern>')


LET = {  # round 3's letters, which Josef prefers
    'T': ('M0 0H58V24H40V100H18V24H0Z', 58),
    'R': ('M0 0H34C53 0 60 12 60 29C60 43 54 52 43 56L62 100H37L23 59V100H0Z M23 21V39H32C37 39 38 35 38 30C38 25 37 21 32 21Z', 62),
    'O': ('M14 0H42C52 0 58 6 58 16V84C58 94 52 100 42 100H14C4 100 0 94 0 84V16C0 6 4 0 14 0Z M23 22V78H35V22Z', 58),
    'V': ('M0 0H23L30 64L37 0H60L43 100H17Z', 60),
    'E': ('M0 0H52V23H23V39H46V61H23V77H54V100H0Z', 54),
}
GAP = 7




def _letters(word):
    x, out = 0, []
    for ch in word:
        dd, w = LET[ch]
        out.append(f'<path transform="translate({x} 0)" d="{dd}" fill-rule="evenodd"/>')
        x += w + GAP
    return ''.join(out), x - GAP


@functools.lru_cache(None)
def _depth(word, dx, dy):
    """The exact extruded silhouette of the word (letters plus their sweep back), as one path."""
    x, parts = 0, []
    for ch in word:
        dd, w = LET[ch]
        parts.append(ex.shape(dd, x))
        x += w + GAP
    g = ex.sweep(ex.unary_union(parts), dx, dy)
    polys = getattr(g, 'geoms', [g])
    outer = ''.join(ex.to_d(ex.Polygon(p.exterior)) for p in polys)
    inner = ''.join(ex.to_d(ex.Polygon(r)) for p in polys for r in p.interiors)
    return outer, inner




@functools.lru_cache(None)
def _solid(word, dx, dy):
    """Per letter, in reading order: (back face, side faces, front face) paths of the open extrusion."""
    x, out = 0, []
    for ch in word:
        dd, w = LET[ch]
        back, sides = ex.solid(ex.shape(dd, x), dx, dy)
        out.append((back, tuple(sides), f'<path transform="translate({x} 0)" d="{dd}" fill-rule="evenodd"/>'))
        x += w + GAP
    return tuple(out)


DEPTH = (6, 7)   # how far the letters are pushed back, before the lean
DEPTH_FILL = 'open'
LINE = 3.4       # one weight for every edge: face, folds and back


def lettered(word, h, ground='paper', small=False, cls='wcc', box=None, tone=False):
    """The lettering: paper letters drawn as a shallow solid pushed back down-right. Every visible edge, the
    face, the folds where the sides turn and the back, is one ink line of one weight; screentone rises from the
    foot on the face only, and the depth stays open. On ink a paper keyline wraps the whole silhouette.
    Small, the open depth would fill in, so it goes solid ink under the outlined face."""
    ink, paper = 'var(--ink)', 'var(--paper)'
    p, gg, mm = nid('pc'), nid('gc'), nid('mc')
    allp, W = _letters(word)
    on_ink = ground == 'ink'
    Do, Di = _depth(word, *DEPTH)
    key = (f'<path d="{Do}" fill="{paper}" stroke="{paper}" stroke-width="{LINE + 18}" stroke-linejoin="round"/>' if on_ink else '')
    # on ink the keyline reaches past the letters, so the frame grows to hold it
    vb = box or (f'-28 -24 {W + 54} 152' if on_ink else f'-16 -12 {W + 30} 128')
    if small:
        sw = 7
        body = (f'<path d="{Do}{Di}" fill-rule="evenodd" fill="{ink}" stroke="{ink}" stroke-width="{sw}" stroke-linejoin="round"/>'
                # the outline under the faces as its own layer, the same as paint-order="stroke" without relying on it
                f'<g fill="none" stroke="{ink}" stroke-width="{sw}" stroke-linejoin="round">{allp}</g><g fill="{paper}">{allp}</g>')
        # small, the tone uses a coarser screen so its dots stay dots instead of turning to grey; a renderer that
        # can't resolve the pattern draws no dots ("none"), never black faces
        tone_s = f'<g mask="url(#{mm})" fill="url(#{p}) none">{allp}</g>' if tone else ''
        return (f'<svg class="{cls}" height="{h}" viewBox="{vb}" aria-label="Trove"><defs>{dots(p, 2.3, 9, ink)}'
                f'<linearGradient id="{gg}" x1="0" y1="0" x2="0" y2="1"><stop offset=".3" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>'
                f'<mask id="{mm}"><rect x="-14" y="-14" width="{W + 40}" height="140" fill="url(#{gg})"/></mask></defs>'
                f'<g transform="skewX(-7) translate(12 0)">{key}{body}{tone_s}</g></svg>')
    st = f'stroke="{ink}" stroke-width="{LINE}" stroke-linejoin="round"'
    body = ''
    for back, sides, front in _solid(word, *DEPTH):
        # back first, then the sides, then the face: each fill hides what is behind it, each stroke redraws
        # its own edges, so every fold that shows is drawn once at the same weight
        f = {'open': paper, 'solid': ink, 'dots': f'url(#{p}x)'}[DEPTH_FILL]
        body += f'<path d="{back}" fill="{paper}" {st}/><path d="{back}" fill="{f}" stroke="none"/>'
        body += ''.join(f'<path d="{q}" fill="{paper}" {st}/><path d="{q}" fill="{f}" {st}/>' for q, w in sides)
        # the face's outline sits outside the face (a double-width stroke under the fill), so where two edges meet
        # at an acute notch, like the R's crotch, the join is hidden by the face instead of swelling into a ball
        body += (f'<g fill="{paper}" stroke="{ink}" stroke-width="{LINE * 2}" stroke-linejoin="round" paint-order="stroke">{front}</g>'
                 f'<g mask="url(#{mm})" fill="url(#{p})">{front}</g>')
    return (f'<svg class="{cls}" height="{h}" viewBox="{vb}" aria-label="Trove"><defs>{dots(p, 1.5, 6, ink)}{dots(p + "x", 1.1, 3.4, ink)}'
            f'<linearGradient id="{gg}" x1="0" y1="0" x2="0" y2="1"><stop offset=".38" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>'
            f'<mask id="{mm}"><rect x="-14" y="-14" width="{W + 40}" height="140" fill="url(#{gg})"/></mask></defs>'
            f'<g transform="skewX(-7) translate(12 0)">{key}{body}</g></svg>')


def word(h, ground='paper', small=False, tone=False):
    return lettered('TROVE', h, ground, small, tone=tone)


def mark(size, small=False, ground='paper', cls=''):
    """The small mark: the lettered T on its own, extruded the same way. At 16 and 24px the face goes solid ink,
    cut from its depth by a paper gap, so it holds as a shape."""
    if size <= 16:
        fg = 'var(--paper)' if ground == 'ink' else 'var(--ink)'
        return (f'<svg class="mk {cls}" width="{size}" height="{size}" viewBox="-8 -8 100 116" aria-hidden="true">'
                f'<path transform="skewX(-7) translate(10 0)" d="{LET["T"][0]}" fill="{fg}" stroke="{fg}" stroke-width="6" stroke-linejoin="round"/></svg>')
    if size < 0:
        fg = 'var(--paper)' if ground == 'ink' else 'var(--ink)'
        bg = 'var(--ink)' if ground == 'ink' else 'var(--paper)'
        T = LET['T'][0]
        D = ''.join(_depth('T', 11, 12))
        return (f'<svg class="mk {cls}" width="{size}" height="{size}" viewBox="-8 -8 100 116" aria-hidden="true">'
                f'<g transform="skewX(-7) translate(10 0)" stroke-linejoin="round">'
                f'<path d="{D}" fill="{fg}" stroke="{fg}" stroke-width="8"/>'
                f'<path d="{T}" fill="{fg}" stroke="{bg}" stroke-width="20" paint-order="stroke"/>'
                f'<path d="{T}" fill="{fg}" stroke="{fg}" stroke-width="8"/></g></svg>')
    s = lettered('T', size, ground, small, cls=f'mk {cls}', box='-30 -26 118 152' if ground == 'ink' else '-18 -14 94 128')
    return s.replace(f'height="{size}"', f'width="{size}" height="{size}"', 1)


# ---------------------------------------------------------------- the burst, as vector wedges
def burst(w, h, cx, cy, n=56, r_in=(78, 118), r_out=330, fade=(0.55, 1.0), seed=3, col='var(--white)', cls='bst'):
    """Speed lines drawn as tapered wedges, not a conic gradient: each is a polygon, so it stays smooth when the
    canvas is zoomed out instead of breaking into stair-steps and moiré. Each line starts at its own radius, so the
    middle opens as a soft tunnel, and the outer ends fade on a radial mask."""
    rnd = random.Random(seed)
    g, mm = nid('bg'), nid('bm')
    paths = []
    for i in range(n):
        a = (i + rnd.uniform(-.28, .28)) * 2 * math.pi / n
        half = math.radians(rnd.uniform(.3, .75) if i % 3 else rnd.uniform(.8, 1.15))
        r0 = rnd.uniform(*r_in)
        x0, y0 = cx + r0 * math.cos(a), cy + r0 * math.sin(a)
        x1, y1 = cx + r_out * math.cos(a - half), cy + r_out * math.sin(a - half)
        x2, y2 = cx + r_out * math.cos(a + half), cy + r_out * math.sin(a + half)
        paths.append(f'M{x0:.1f} {y0:.1f}L{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}Z')
    f0, f1 = fade
    return (f'<svg class="{cls}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-hidden="true"><defs>'
            f'<radialGradient id="{g}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{r_out}">'
            f'<stop offset="{f0 * .4:.2f}" stop-color="#fff" stop-opacity=".78"/><stop offset="{f0}" stop-color="#fff" stop-opacity=".78"/><stop offset="{f1}" stop-color="#fff" stop-opacity="0"/></radialGradient>'
            f'<mask id="{mm}"><rect width="{w}" height="{h}" fill="url(#{g})"/></mask></defs>'
            f'<path mask="url(#{mm})" fill="{col}" d="{"".join(paths)}"/></svg>')


# ---------------------------------------------------------------- the board
