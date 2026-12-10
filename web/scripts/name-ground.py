"""Write each watercolour's `nameGround` into its manifest: the colour of the flat label a cover's author name sits on
where the name would blend into the paint (ui/art/nameLabel.ts; CoverNames, approved by Josef 2026-12-10).

The colour is the art's own ground where its ink already reads best: in the title's area of the 176 x 257 shelf book
(the art cropped to fill it, as `object-fit: cover` does), the best-contrasting eighth of the pixels against the art's
`coverInk`, and their per-channel median. Run it after adding or changing a cover:

    uv run --no-project --with pillow python web/scripts/name-ground.py

A ground under 4.5:1 with its ink is moved away from the ink in OKLCH lightness alone, hue and chroma kept, in small
steps until it reaches 4.5:1 (Design, 2026-12-10: umbrellas' #7a8da1 at 3.0:1 becomes #5c6e81). The ink never changes.
"""

import json
import math
import re
from pathlib import Path

from PIL import Image

ART = Path(__file__).resolve().parent.parent / "src/ui/art/watercolor"
MANIFEST = ART / "manifest.json"

# The shelf book's frame (ui/styles.css): 176 x 257, the art 2px past each edge, under the type's padding of
# 20 13 14 18. The title sits at the top of the column: up to three lines of 29px at 0.92.
FRAME = (176, 257)
BLEED = 2
TITLE = (18, 20, 176 - 13, 20 + 80)
SCALE = 4


def luminance(colour):
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = colour[:3]
    return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def hex_colour(value):
    return tuple(int(value[i : i + 2], 16) for i in (1, 3, 5))


def channel_linear(value):
    value /= 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def channel_srgb(value):
    value = min(1.0, max(0.0, value))
    value = value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
    return round(value * 255)


def to_oklch(colour):
    red, green, blue = (channel_linear(value) for value in colour[:3])
    l = (0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue) ** (1 / 3)
    m = (0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue) ** (1 / 3)
    s = (0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue) ** (1 / 3)
    lightness = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    b = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return lightness, math.hypot(a, b), math.atan2(b, a)


def from_oklch(lightness, chroma, hue):
    a, b = chroma * math.cos(hue), chroma * math.sin(hue)
    l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    linear = (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )
    return tuple(channel_srgb(value) for value in linear)


def readable(ground, ink):
    """The ground, its OKLCH lightness moved away from the ink in small steps until it reaches 4.5:1 with it."""
    if contrast(ink, ground) >= 4.5:
        return ground
    lightness, chroma, hue = to_oklch(ground)
    away = -1 if luminance(ink) > luminance(ground) else 1
    for step in range(1, 201):
        moved = from_oklch(min(1, max(0, lightness + away * step * 0.0025)), chroma, hue)
        if contrast(ink, moved) >= 4.5:
            return moved
    return ground


def framed(path):
    """The art as the cover shows it: cropped to fill the frame plus its bleed, at SCALE x the shelf book."""
    image = Image.open(path).convert("RGB")
    box_w, box_h = (FRAME[0] + 2 * BLEED) * SCALE, (FRAME[1] + 2 * BLEED) * SCALE
    fill = max(box_w / image.width, box_h / image.height)
    image = image.resize((round(image.width * fill), round(image.height * fill)), Image.LANCZOS)
    left, top = (image.width - box_w) // 2, (image.height - box_h) // 2
    return image.crop((left, top, left + box_w, top + box_h))


def with_ground(text, key, ground):
    """The manifest's text with this art's nameGround set just after its coverInk, its own layout kept."""
    block = re.compile(r'("key": "' + re.escape(key) + r'",\n(?:(?!\s*"key").*\n)*?(\s*)"coverInk": "[^"]+",\n)'
                       r'(?:\s*"nameGround": "[^"]+",\n)?')
    found = block.search(text)
    if not found:
        raise SystemExit(f"No coverInk found for {key}")
    return text[: found.start()] + found.group(1) + f'{found.group(2)}"nameGround": "{ground}",\n' + text[found.end() :]


def main():
    text = MANIFEST.read_text()
    manifest = json.loads(text)
    low = []
    for art in manifest["arts"]:
        ink = hex_colour(art["coverInk"])
        image = framed(ART / art["cover"])
        x0, y0, x1, y1 = ((value + BLEED) * SCALE for value in TITLE)
        pixels = sorted(image.crop((x0, y0, x1, y1)).get_flattened_data(), key=lambda colour: -contrast(ink, colour))
        best = pixels[: len(pixels) // 8]
        median = tuple(sorted(colour[channel] for colour in best)[len(best) // 2] for channel in range(3))
        ground = readable(median, ink)
        art["nameGround"] = "#%02x%02x%02x" % ground
        ratio = contrast(ink, ground)
        if ground != median:
            print(f"{art['key']:16} moved from #%02x%02x%02x ({contrast(ink, median):.1f}:1)" % median)
        if ratio < 4.5:
            low.append(f"{art['key']} {art['nameGround']} {ratio:.1f}:1")
        print(f"{art['key']:16} {art['nameGround']}  {ratio:4.1f}:1")
        text = with_ground(text, art["key"], art["nameGround"])
    MANIFEST.write_text(text)
    if low:
        print("Still under 4.5:1 with the ink (tell Design):", ", ".join(low))


if __name__ == "__main__":
    main()
