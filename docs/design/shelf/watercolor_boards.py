"""Covers: Watercolor page: one cover board per watercolour book (art/watercolor/covers.py), built from the strata
cover board (FinalCoverForest: the 176 x 257 shelf book, the narrow hinge and the approved cover type, under a large
cover that is the same book scaled) with the label, title, name, ink and art swapped. The covers are painted edge to
edge (Josef, 2026-11-21), so the ink is chosen from the paint behind the title (art/watercolor/ink.py): cream on a
dark top, the book's own dark ink on a light one.

python3 watercolor_boards.py <root> lighthouse=<blob> lighthouse3=<blob> autumn3=<blob> mesa=<blob> hills=<blob> lake=<blob> winter=<blob> city=<blob> blossom=<blob> prairie=<blob> beach=<blob>
  umbrellas=<blob> books=<blob> window=<blob>
  door=<blob> thread=<blob> stair=<blob> ripple=<blob> boat=<blob>
  stones=<blob> lamp=<blob> stars=<blob> sprouts=<blob> contour=<blob> cello=<blob> cranes=<blob>
-> <root>/project/WCCover{Lighthouse,Harbor,Autumn}2.dc.html (round 2, painted to the top). Round 1's boards
(WCCover{Lighthouse,Harbor,Autumn}, white tops) stay on the canvas as Josef asked; their art is no longer rendered by
covers.py, which now paints the round 2 skies."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "art", "watercolor"))
from ink import ink_for                                          # the title adjusts to the paint behind it
ART = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "art", "watercolor", "out")

ROOT, IDS = sys.argv[1], dict(a.split("=") for a in sys.argv[2:])
P = f"{ROOT}/project"
src = open(f"{P}/FinalCoverForest.dc.html").read()
blob = re.findall(r'class="cover-art" src="/_blob/([0-9a-f]{32})"', src)[0]
OLD = dict(label="Strata · fir forest in morning light", title="Room to Grow", author="Noah Bergstrom", ink="#283d2e")

BOOKS = [
    dict(key="lighthouse", file="WCCoverLighthouse2", label="Watercolor · lighthouse at dusk, painted to the top",
         title="Keeping the Light", author="Maren Holt", ink="#2c3e5c"),
    # the daytime lighthouse with the harbor's two boats, beside the others (Josef, 2026-11-23: "a new version of the
    # day lighthouse that takes the boats from harbor ... next to the existing ones (not replace)")
    dict(key="lighthouse3", art="lighthouse-boats", file="WCCoverLighthouse3",
         label="Watercolor · lighthouse by day with the harbor boats", title="Keeping the Light", author="Maren Holt",
         ink="#2c3e5c"),
    # the harbor painted to the top is removed (Josef, 2026-11-23); round 1's harbor board stays
    # the autumn rework (Josef: the bridge was half there and cut off, the trees lazy); the round 1 and 2 autumn
    # boards are removed (Josef, 2026-11-23)
    dict(key="autumn3", art="autumn", file="WCCoverAutumn3",
         label="Watercolor · autumn river, the bridge and trees reworked", title="The Long Way Home",
         author="Emmett Clarke", ink="#5a3420"),
    # the abstract set (Josef, 2026-11-23: abstraction like the round 1 headland; art/watercolor/abstract.py)
    dict(key="mesa", file="WCCoverMesa", label="Watercolor, abstract · desert butte at dusk",
         title="The High Desert", author="Lucia Navarro", ink="#3a2c3a"),
    dict(key="hills", file="WCCoverHills", label="Watercolor, abstract · patchwork hills with cypresses",
         title="Slow Harvest", author="Tomas Rinaldi", ink="#4a4a2e"),
    dict(key="lake", file="WCCoverLake", label="Watercolor, abstract · alpine lake",
         title="Above the Tree Line", author="Ingrid Solberg", ink="#182e44"),
    dict(key="winter", file="WCCoverWinter", label="Watercolor, abstract · winter dusk with firs",
         title="First Snow", author="Hannah Lindqvist", ink="#2e1f35"),
    # the abstract set, second four (art/watercolor/abstract2.py)
    dict(key="city", file="WCCoverCity", label="Watercolor, abstract · city at night on the river",
         title="After Hours", author="Marcus Bell", ink="#2c2d52"),
    dict(key="blossom", file="WCCoverBlossom", label="Watercolor, abstract · blossom tree by a pond",
         title="Second Spring", author="Aiko Tanaka", ink="#5a3048"),
    dict(key="prairie", file="WCCoverPrairie", label="Watercolor, abstract · prairie storm",
         title="Weather the Season", author="Caleb Hart", ink="#33364a"),
    dict(key="beach", file="WCCoverBeach", label="Watercolor, abstract · beach at sunset",
         title="Off the Clock", author="Leilani Cruz", ink="#44201f"),
    # a new theme, still lifes of everyday objects (Josef, 2026-12-05: "5 more new designs, this time in a new theme
    # other than environments"; art/watercolor/still.py)
    # the teapot and the fruit bowl replaced by two concepts off the table (Josef, 2026-12-05: "it gets a little
    # repetitive ... more varied layouts too, not just items on table")
    # inks checked against every cover (Josef, 2026-12-05: "the correct title color ... so that all look the best they
    # can"): cream reads cleaner than a dark ink on the umbrellas' slate rain; lake, winter and beach a step darker
    dict(key="umbrellas", file="WCCoverUmbrellas", label="Watercolor, still life · umbrellas from above in the rain",
         title="Under One Roof", author="Owen Gallagher", ink="#f6efe0"),
    # the kite replaced by light alone (Josef, 2026-12-05: "too empty ... focus less on items and something else")
    dict(key="cranes", file="WCCoverCranes", label="Watercolor, still life · paper cranes in flight",
         title="A Thousand Folds", author="Hana Mori", ink="#4a2e22"),
    # covers for the shape of a member's story, not their job (Josef, 2026-12-05: "really think about what the app
    # is about and what covers people really want"; art/watercolor/metaphor.py)
    dict(key="thread", file="WCCoverThread", label="Watercolor, story · a wavy pile of thread in wet ribbons",
         title="Pulling the Thread", author="Ana Lucía Ortega", ink="#2a3350"),
    dict(key="ripple", file="WCCoverRipple", label="Watercolor, story · ripples spreading on still water",
         title="Small Stones", author="Grace Okafor", ink="#1f3348"),
    dict(key="boat", file="WCCoverBoat", label="Watercolor, story · a paper boat setting out",
         title="Setting Out", author="Theo Lindgren", ink="#4a2e44"),
    # the second five, fields and patterns that fill the cover (Josef, 2026-12-05: "experiment with some subtle full
    # screen stuff like patterns"; art/watercolor/metaphor2.py)
    dict(key="stars", file="WCCoverStars", label="Watercolor, story · a sky of stars, a few joined",
         title="Connecting the Dots", author="Lucas Ferreira", ink="#f6efe0"),
    dict(key="sprouts", file="WCCoverSprouts", label="Watercolor, story · rows of seedlings from above",
         title="What Grows", author="Elena Petrova", ink="#2e2418"),
    dict(key="contour", file="WCCoverContour", label="Watercolor, story · a contour map and a compass rose",
         title="True North", author="Sam Okonkwo", ink="#3a2a1e"),
    # replacements for the door, the stair and the stone wall (Josef, 2026-12-05; art/watercolor/metaphor3.py)
    dict(key="flock", file="WCCoverFlock", label="Watercolor, story · a murmuration turning at dusk",
         title="Changing Course", author="Priya Raman", ink="#2c2a44"),
    dict(key="fold", file="WCCoverFold", label="Watercolor, story · a sheet of paper unfolded, its creases",
         title="Unfolding", author="Mira Kowalski", ink="#3a2a1e"),
    dict(key="ink", file="WCCoverInk", label="Watercolor, story · ink blooming in clear water",
         title="Drop by Drop", author="Tomás Reyes", ink="#1f3348"),
    # three more directions (Josef, 2026-12-05: "come up with 3 new directions"; art/watercolor/metaphor4.py)
    dict(key="bloom", file="WCCoverBloom", label="Watercolor, story · a peony opening, seen from above",
         title="Coming into Bloom", author="Hana Sato", ink="#3a2a33"),
    dict(key="tulip", file="WCCoverTulip", label="Watercolor, story · tulips seen side-on, one close and open",
         title="Late Bloomer", author="Ravi Menon", ink="#3a2a33"),
    dict(key="rain", file="WCCoverRain", label="Watercolor, story · rain on a window, the lights blurred",
         title="Waiting It Out", author="Clara Jensen", ink="#f6efe0"),
]

for b in BOOKS:
    if b["key"] not in IDS:
        continue
    h = src
    ink, lum, contrast = ink_for(os.path.join(ART, f"{b.get('art', b['key'])}-xl.png"), b["ink"])
    print(b["key"], ink, round(lum, 3), round(contrast, 2))
    for k in ("label", "title", "author"):
        assert OLD[k] in h, k
        h = h.replace(OLD[k], b[k])
    h = h.replace(OLD["ink"], ink)
    h = h.replace(blob, IDS[b["key"]])
    h = re.sub(r"<title>.*?</title>", f"<title>{b['label']}</title>", h)
    # painted edge to edge, so the name has no knockout: it sits on the paint like the title
    h = h.replace("</helmet>", "<style>.cov-final .book-author .ko{background:transparent}</style>\n</helmet>", 1)
    open(f"{P}/{b['file']}.dc.html", "w").write(h)
print("ok")
