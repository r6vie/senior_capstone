#!/bin/sh
# Make the shelf-size copy of every watercolour cover: 352 px wide, the 176 px shelf book at 2x, so a shelf of books
# downloads about half the bytes of the full 472 px covers (which stay for the large book and the reader). Run it
# after adding or changing covers; a cover without a shelf copy simply uses the full one (ui/art/bookArt.ts).
# Needs ImageMagick and cwebp (brew install imagemagick webp).
set -eu
cd "$(dirname "$0")/../src/ui/art/watercolor/covers"
mkdir -p shelf
for cover in *.webp; do
  magick "$cover" -filter Lanczos -resize 352x png:- | cwebp -quiet -q 90 -m 6 -sharp_yuv -o "shelf/$cover" -- -
done
echo "Made $(ls shelf | wc -l | tr -d ' ') shelf covers."
