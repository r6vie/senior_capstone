"""Package watercolor set 2 (Josef, 2026-12-05: every watercolour book approved; strata leaves the app): the 35 arts
exactly as they are on the canvas page "Covers: Watercolor", each a cover (WCCover*) and its title page (WCBook*).

python3 package_set2.py <boards.json> <blob dir>
  boards.json: per board, the cover/page blob id and the cover ink, read from the live board files
  blob dir:    the canvas images, <blob id>.webp (covers 944 x 1376, pages 1140 x 1368)
-> covers/<key>.webp (472 x 688), pages/<key>.webp (1140 x 1368, the approved bytes), manifest.json"""
import json
import os
import subprocess
import sys
import tempfile
import numpy as np
from PIL import Image
from arts import ARTS, STRATA_TO_WATERCOLOR

HERE = os.path.dirname(os.path.abspath(__file__))
boards, blobs = json.load(open(sys.argv[1])), sys.argv[2]
CREAM = "#f6efe0"


def lum(rgb):
    c = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def contrast(a, b):
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


arts = []
for board, key, name, page_ink in ARTS:
    cover_board, book_board = (board.split(":") + [board])[:2]
    cov, book = boards[f"WCCover{cover_board}"], boards[f"WCBook{book_board}"]
    title, author = cov["aria"].split(", by ")
    im = Image.open(f"{blobs}/{cov['cover']}.webp").convert("RGB").resize((472, 688), Image.LANCZOS)
    with tempfile.NamedTemporaryFile(suffix=".png") as t:
        im.save(t.name)
        subprocess.run(["cwebp", "-quiet", "-q", "88", "-m", "6", t.name, "-o", f"{HERE}/covers/{key}.webp"], check=True)
    with open(f"{blobs}/{book['page'][0]}.webp", "rb") as src, open(f"{HERE}/pages/{key}.webp", "wb") as dst:
        dst.write(src.read())
    a = np.asarray(im, float) / 255
    L = float(lum(a[40:350, 36:400]).mean())                 # the title's area, x 18-200 y 20-175 of the 236 x 344 cover
    ink = cov["ink"]
    inkL = float(lum(np.array([int(ink[i:i + 2], 16) for i in (1, 3, 5)], float) / 255))
    arts.append(dict(key=key, name=name, coverInk=ink, pageInk=page_ink or ink,
                     coverInkContrast=round(contrast(L, inkL), 2), cover=f"covers/{key}.webp", page=f"pages/{key}.webp",
                     canvas=dict(cover=f"WCCover{cover_board}", book=f"WCBook{book_board}", sampleTitle=title,
                                 sampleAuthor=author),
                     anim=dict(quick=f"anim/{key}-quick", loop=f"anim/{key}-loop", poster=f"anim/{key}-poster.webp")))
manifest = dict(set="watercolor-2", category="watercolor", approved="2026-12-05", approvedBy="Josef",
                replaces=["watercolor-1", "strata-1"],
                cover=dict(file="472x688 webp, the 236x344 cover world at 2x, painted edge to edge",
                           shelfBook="176x257 CSS px", largeBook="236x344 CSS px"),
                page=dict(file="1140x1368 webp, the 570x684 title page at 2x",
                          fills="the left (title) page of the opened book, behind the text"),
                strataToWatercolor={f"strata/{k}": f"watercolor/{v}" for k, v in STRATA_TO_WATERCOLOR.items()},
                arts=arts)
json.dump(manifest, open(f"{HERE}/manifest.json", "w"), indent=2, ensure_ascii=False)
for a in arts:
    print(f"{a['key']:16} {a['coverInk']} {a['pageInk']} {a['coverInkContrast']}")
