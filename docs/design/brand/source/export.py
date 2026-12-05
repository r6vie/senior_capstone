"""Write the brand SVGs into ../assets, with the colour tokens resolved (ink #111111, paper #fafaf7, white #ffffff)."""
import re
from pathlib import Path

import lettering as L

OUT = Path(__file__).resolve().parent.parent / 'assets'
COLOURS = {'var(--ink)': '#111111', 'var(--paper)': '#fafaf7', 'var(--white)': '#ffffff'}


def save(name, svg):
    for k, v in COLOURS.items():
        svg = svg.replace(k, v)
    svg = re.sub(r' class="[^"]*"', '', svg).replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    (OUT / name).write_text(svg + '\n')


OUT.mkdir(exist_ok=True)
save('wordmark.svg', L.word(170))                                  # hero, on paper
save('wordmark-on-ink.svg', L.word(170, 'ink'))                    # hero, on black (paper keyline)
save('wordmark-bar.svg', L.word(44, small=True, tone=True))        # the top bar
save('wordmark-small.svg', L.word(34, small=True))                 # small, on paper
save('wordmark-small-on-ink.svg', L.word(34, 'ink', small=True))   # poster and post footers
save('mark.svg', L.mark(96))                                       # 60px and up, app icon
save('mark-on-ink.svg', L.mark(96, ground='ink'))
save('mark-small.svg', L.mark(32, True))                           # 20 to 59px
save('favicon.svg', L.mark(16))                                    # 16px and the browser tab
save('burst-poster.svg', L.burst(420, 594, 210, 168, n=56, r_in=(84, 120), r_out=180, fade=(.62, 1)))
print('wrote', len(list(OUT.glob('*.svg'))), 'files to', OUT)
