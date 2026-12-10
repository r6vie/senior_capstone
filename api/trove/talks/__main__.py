"""Draft seed files from research notes:

    uv run python -m trove.talks NOTES.md [NOTES.md ...] --out FOLDER [--since YEAR]

--since leaves out sources older than YEAR (undated ones stay).

Each book is written, checked and either saved as FOLDER/<key>.json or refused with its reason. Costs money.
"""

import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

import anthropic

from trove.ai.client import get_claude
from trove.talks.seed import seed_file
from trove.talks.sources import Material, parse_notes, since
from trove.talks.writer import Written, write_book

AT_ONCE = 5


async def write_all(materials: list[Material]) -> list[Written | Exception]:
    """A few books at a time: they share the organization's limit on concurrent requests."""
    claude = get_claude()
    gate = asyncio.Semaphore(AT_ONCE)

    async def one(material: Material) -> Written | Exception:
        async with gate:
            for attempt in range(4):
                try:
                    return await write_book(claude, material)
                except anthropic.RateLimitError:
                    await asyncio.sleep(10 * 2**attempt)
                except Exception as error:  # one person failing shouldn't lose the others
                    return error
            return RuntimeError("rate limited four times")

    return await asyncio.gather(*(one(material) for material in materials))


def main(paths: list[Path], out: Path, since_year: int | None = None) -> int:
    out.mkdir(parents=True, exist_ok=True)
    materials = [parse_notes(path) for path in paths]
    if since_year:
        materials = [since(material, since_year) for material in materials]
    total, report = 0.0, []
    for material, written in zip(materials, asyncio.run(write_all(materials)), strict=True):
        if isinstance(written, Exception):
            report.append(f"- failed {material.key}: {type(written).__name__}: {written}")
            continue
        total += written.spend.dollars
        cost = f"${written.spend.dollars:.3f}, {written.spend.calls} calls"
        if written.book is None:
            report.append(f"- refused {material.key} ({cost}): {written.refused}")
            continue
        try:
            seeded = seed_file(material, written.book)
        except ValueError as error:  # one bad file shouldn't lose the books after it
            report.append(f"- unseedable {material.key} ({cost}): {error}")
            # Kept as written, so a person can fix the one line rather than paying for the book again.
            (out / f"{material.key}.unseedable.json").write_text(
                json.dumps(
                    asdict(written.book), indent=2, ensure_ascii=False, default=lambda o: o.model_dump()
                ),
                encoding="utf-8",
            )
            continue
        (out / f"{material.key}.json").write_text(
            json.dumps(seeded, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        notes = [f"dropped {', '.join(written.dropped)}"] if written.dropped else []
        notes += [f"cut: {' | '.join(written.cut)}"] if written.cut else []
        notes += [f"left off {' and '.join(written.left_off)}"] if written.left_off else []
        report.append(
            f"- wrote {material.key} ({cost}): {written.book.title}" + "".join(f"; {n}" for n in notes)
        )
    report.append(f"\nTotal ${total:.2f}")
    print("\n".join(report))
    (out / "_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    year = None
    if "--since" in args:
        at = args.index("--since")
        year = int(args[at + 1])
        args = args[:at] + args[at + 2 :]
    if "--out" not in args or args.index("--out") == len(args) - 1:
        print(__doc__, file=sys.stderr)
        raise SystemExit(2)
    at = args.index("--out")
    folder = Path(args[at + 1])
    raise SystemExit(main([Path(a) for a in args[:at] + args[at + 2 :]], folder, year))
