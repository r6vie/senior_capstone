# Watercolor set 3: the 40 approved covers

Josef approved all 40 designs on the canvas page "Covers: Watercolor" on 2026-12-07. They ship with the next push,
together with their book screens and animations.

Set 3 is set 2 (covers 1–35, `set-2/` on `refs/heads/josefbroz/art-covers-5f2510`, already built into the app on
`josef/next`) **plus five new story covers, 36–40**. Covers 1–35 have not changed since the set-2 handoff, so only
the five new ones need new files.

| # | key | name | sample title | sample author |
|---|---|---|---|---|
| 36 | `cappadocia` | Cappadocia at first light, balloons rising | Up and Away | Noor Haddad |
| 37 | `drift` | A great jellyfish drifting in a teal sea | Going With the Current | Talia Moreno |
| 38 | `beneath` | A rowboat over a whale and her calf | What Lies Beneath | Elias Varga |
| 39 | `sunflowers` | Sunflowers facing the light, one turned away | Facing Another Way | Jonah Whitfield |
| 40 | `koi` | Two koi circling each other | Circling Back | Hana Okoye |

## Files

- `covers/<key>.webp`: 472 × 688, the same format as set 2.
- `pages/<key>.webp`: 1140 × 1368, the same format as set 2.
- `anim/<key>-{quick,loop}.{webm,mp4}` and `anim/<key>-poster.webp`: the same format as set 2.
- `manifest.json`: the full set of 40. It is a drop-in for `web/src/ui/art/watercolor/manifest.json`. The first 35
  entries are set 2's, unchanged; the last five are new.

The `koi` cover is dark water at the top, so its title is cream (`#f6efe0`, 4.99:1). Every other new cover takes its
own dark ink. Every page ink is dark, because the page text sits on paper.

## Build

1. Copy `covers/`, `pages/` and `anim/` into `web/src/ui/art/watercolor/`, next to set 2's files.
2. Replace `web/src/ui/art/watercolor/manifest.json` with this `manifest.json`.
3. In the API, add the five `watercolor/<key>` values to `Design` in `api/trove/books/models.py`, then run
   `python3 scripts/generate_api_client.py`.
4. Books with no chosen design re-hash over 40 arts instead of 35, so some covers change. That is expected; note it
   for QC.
5. If the sample-book seeding names its keys, it may use the five new ones.

The paint code is `metaphor5.py` (covers) and `pages6.py` (book screens). The clips come from
`paint_anim.py <key> metaphor5.<key>` and `encode_anim.sh`.
