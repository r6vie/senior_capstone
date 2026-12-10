"""Draft seed files from research notes:

    uv run python -m trove.talks NOTES.md [NOTES.md ...] --out FOLDER

Each book is written, checked and either saved as FOLDER/<key>.json or refused with its reason. Costs money.
"""

import asyncio
import json
import sys
from pathlib import Path

from trove.ai.client import get_claude
from trove.talks.seed import seed_file
from trove.talks.sources import Material, parse_notes
from trove.talks.writer import Written, write_book


async def write_all(materials: list[Material]) -> list[Written]:
    claude = get_claude()
    return [await write_book(claude, material) for material in materials]


def main(paths: list[Path], out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    materials = [parse_notes(path) for path in paths]
    total = 0.0
    for material, written in zip(materials, asyncio.run(write_all(materials)), strict=True):
        total += written.spend.dollars
        cost = f"${written.spend.dollars:.3f}, {written.spend.calls} calls"
        if written.book is None:
            print(f"refused {material.key} ({cost}): {written.refused}")
            continue
        (out / f"{material.key}.json").write_text(
            json.dumps(seed_file(material, written.book), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        dropped = f", dropped {len(written.dropped)}" if written.dropped else ""
        dropped += f", cut {len(written.cut)} sentences" if written.cut else ""
        dropped += f", left off {' and '.join(written.left_off)}" if written.left_off else ""
        print(f"wrote   {material.key} ({cost}{dropped}): {written.book.title}")
    print(f"Total ${total:.2f}")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--out" not in args or args.index("--out") == len(args) - 1:
        print(__doc__, file=sys.stderr)
        raise SystemExit(2)
    at = args.index("--out")
    folder = Path(args[at + 1])
    raise SystemExit(main([Path(a) for a in args[:at] + args[at + 2 :]], folder))
