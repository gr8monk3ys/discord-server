"""The server icon and the site's copies of it: the signature L (marks.py) on dark green.

    python assets/make_icon.py    # needs Pillow, fonttools and brotli

server-icon.png is the one to upload to Discord, which shows it at 48 px, so it carries the small
cut. The site shows its plate large and gets the display cut. The browser-tab icons drop the rim,
which can't be seen at that size, and let the L fill the tile.
"""
from pathlib import Path

import marks

ASSETS = Path(__file__).resolve().parent
PUBLIC = ASSETS.parent / "site" / "public"


def icon(size, knots=marks.L, fill=1.0):
    return marks.tile(size, marks.mask(knots, size, fill))


def tab_icon(size):
    return marks.tile(size, marks.mask(marks.L_SMALL, size, fill=1.24), plain=True)


def main():
    icon(1024, marks.L_SMALL, fill=0.92).save(ASSETS / "server-icon.png", optimize=True)
    plate = icon(600)  # twice the plate at its widest, for sharp screens
    plate.save(PUBLIC / "img" / "server-icon.png", optimize=True)
    plate.save(PUBLIC / "img" / "server-icon.webp", quality=60, method=6)
    tab_icon(64).save(PUBLIC / "img" / "favicon.png", optimize=True)
    sizes = [tab_icon(n) for n in (48, 32, 16)]  # each drawn at its own size, not scaled down
    sizes[0].save(PUBLIC / "favicon.ico", sizes=[i.size for i in sizes], append_images=sizes[1:])


if __name__ == "__main__":
    main()
