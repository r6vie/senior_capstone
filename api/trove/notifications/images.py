"""The pictures in emails, as PNG at 2x on stable public URLs (mail apps don't load webp everywhere, nor CSS
gradients): the wordmark and icons, kept as files beside this one, and the dot bands, drawn here on request. Book
covers and the welcome's shelf are the books feature's (books/covers.py).

A dot band is the app's dot tone as a tile: dots 6px apart (12px at 2x) in one colour, fading over the tile's height
toward one edge. It is drawn with the standard library (zlib), so the API needs no image package for it.
"""

import re
import struct
import zlib
from functools import lru_cache
from pathlib import Path
from typing import Literal

from trove.core.config import get_settings

ASSETS = Path(__file__).parent / "assets"
# The files served as they are, by name.
STATIC = {"wordmark.png", "camera.png", "pin.png", "camera-muted.png", "pin-muted.png"}

Fade = Literal["up", "down", "none"]
# The tallest band drawn (CSS px): a moment's hero fades over 220px.
MAX_HEIGHT = 240


def _base() -> str:
    return f"{get_settings().api_url.rstrip('/')}/notifications/art"


def asset_url(name: str) -> str:
    return f"{_base()}/{name}"


def dots_url(colour: str, height: int, fade: Fade, radius: float = 1.1) -> str:
    """A band of dots `height` CSS px tall in `colour` ("#779cc3"), fading toward its top ("up"), its foot
    ("down") or not at all. `radius` is each dot's in CSS px."""
    hexa = colour.lstrip("#").lower()
    return f"{_base()}/dots-{hexa}-{height}-{fade}-{round(radius * 10)}.png"


def _png(width: int, height: int, rows: list[bytes]) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + row for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


@lru_cache(maxsize=256)
def draw_dots(hexa: str, height: int, fade: Fade, radius_tenths: int) -> bytes:
    """The band's tile at 2x: 12px wide, `height` x 2 tall, each dot antialiased and faded."""
    red, green, blue = (int(hexa[index : index + 2], 16) for index in (0, 2, 4))
    scale = 2
    width, tall = 6 * scale, height * scale
    radius = radius_tenths / 10 * scale
    soft = 0.4 * scale  # the dot's soft edge, as the app's `radial-gradient(… 1.1px, transparent 1.5px)`
    rows = []
    for y in range(tall):
        cell_y = (y % (6 * scale)) + 0.5 - 3 * scale
        # The mask's straight fade, opaque at one edge and clear at the other. A moment's band holds full strength
        # over its first fifth, as on the board (`#000 20%`).
        at = (y + 0.5) / tall
        if fade == "up":
            strength = at
        elif fade == "down":
            strength = 1.0 if at < 0.2 else max(0.0, 1 - (at - 0.2) / 0.8)
        else:
            strength = 1.0
        row = bytearray()
        for x in range(width):
            cell_x = x + 0.5 - 3 * scale
            distance = (cell_x * cell_x + cell_y * cell_y) ** 0.5
            cover = 1.0 if distance <= radius else max(0.0, 1 - (distance - radius) / soft)
            row += bytes((red, green, blue, round(255 * cover * strength)))
        rows.append(bytes(row))
    return _png(width, tall, rows)


def art(name: str) -> bytes | None:
    """The PNG an art URL names, or None if there is no such picture."""
    if name in STATIC:
        return (ASSETS / name).read_bytes()
    found = re.fullmatch(r"dots-([0-9a-f]{6})-(\d{1,3})-(up|down|none)-(\d{1,2})\.png", name)
    if not found:
        return None
    hexa, height, fade, radius = found.group(1), int(found.group(2)), found.group(3), int(found.group(4))
    if not 1 <= height <= MAX_HEIGHT or not 5 <= radius <= 20:
        return None
    return draw_dots(hexa, height, fade, radius)  # type: ignore[arg-type]


def welcome_shelf_url(user_id: str, book_ids: list[str]) -> str:
    """The welcome's shelf (M3) for this member: these books either side of the slot kept for them."""
    books = ",".join(book_ids)
    return f"{get_settings().api_url.rstrip('/')}/notifications/welcome/{user_id}.png?books={books}"
