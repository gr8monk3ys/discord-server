"""Listing images for the server: a 960x540 banner (Disboard, top.gg, discord.me) and a
1920x1080 hero (Discovery cover, social posts).

The round table: every game played here has a seat with its own seal, and the last seat is
open. The server's L (../marks.py) is in the middle.

    python assets/listing/make_banner.py   # writes banner.png and hero.png next to this file
"""

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import marks
from one_line import GROUND, HAIR, LINE, SOFT, TAU, TEXT, Sheet, circle, hand

NAME = "Lorenzo's Server"
LABEL = "Co-op and PvE, Pacific time"
TAGLINE = ("Chill gamers.", "No tryhards, no toxicity.")
# The games played here (server/layout.py GAMES).
GAMES = ("Risk of Rain 2", "Gears of War", "Overwatch", "Marvel Rivals", "Minecraft", "Tabletop Simulator",
         "Wardogs", "Apex")
INVITE = "discord.gg/C25hy9Ca9W"
ASIDE = "A small server. Evenings, mostly in voice."  # the quiet line under the invite

SIZES = {"banner.png": (960, 540), "hero.png": (1920, 1080)}


def table(s, u, cx, cy, r):
    """One line round the table: an arc from seat to seat, a seal in each, the open seat last."""
    step, seal, seat = TAU / (len(GAMES) + 1), r * 0.155, r * 0.205
    gap = 2 * math.asin(seat / 2 / r)
    for i, name in enumerate((*GAMES, "Your seat")):
        taken, a = name in GAMES, (i + 0.5) * step - TAU / 4
        c, q = math.cos(a), math.sin(a)
        x, y = cx + c * r, cy + q * r
        s.line(circle(cx, cy, r, a + gap, a + step - gap), 2.8 * u)
        s.line(circle(x, y, seat), (1 if taken else 2.8) * u, HAIR if taken else LINE)
        if taken:
            s.seal(name, x, y, seal, 2.6 * u)
        size, d = 20 * u, r + seat * 1.3
        w, h = hand(size).getlength(name), size * 0.6
        s.text(cx + c * d - (1 - c) / 2 * w, cy + q * d + (1 + q) / 2 * h, name, size)


def render(w: int, h: int):
    u = h / 540  # layout unit: everything is drawn for 540 px tall and scaled
    s = Sheet(w, h)
    left = 50 * u
    s.text(left, 116 * u, LABEL, 20 * u, SOFT)
    for i, word in enumerate(NAME.split()):
        s.text(left, (200 + 68 * i) * u, word, 76 * u, TEXT)
    for i, line in enumerate(TAGLINE):
        s.text(left, (312 + 32 * i) * u, line, 27 * u, SOFT)

    size, tall, y = 23 * u, 48 * u, 398 * u  # the invite, on a stroke of the pen
    wide = hand(size).getlength(INVITE) + 44 * u
    s.line([(left + tall / 2, y), (left + wide - tall / 2, y)], tall)
    s.text(left + 22 * u, y + size * 0.27, INVITE, size, GROUND)

    s.text(left, 462 * u, ASIDE, 20 * u, SOFT)

    cx, cy = round(664 * u), round(270 * u)
    table(s, u, cx, cy, 162 * u)
    img, size = s.finish(), round(250 * u)
    img.paste(LINE, (cx - size // 2, cy - size // 2), marks.mask(marks.L, size, fill=0.95))
    return img


def main() -> None:
    for name, (w, h) in SIZES.items():
        out = HERE / name
        render(w, h).save(out, optimize=True)
        print(out)


if __name__ == "__main__":
    main()
