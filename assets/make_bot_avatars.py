"""Avatars for Front Desk and its webhooks, in the server icon's style: one pen line on dark
green, inside the round table's rim (see marks.py).

  front-desk.png  the desk bell, written like the server's L: the bot itself. Discord shows
                  avatars at 40 px, so it is the small cut
  watchdog.png    a pulse line: the watchdog webhook that reports restarts in the mod log
  appeals.png     an envelope: the webhook the ban-appeal form posts through
"""
from pathlib import Path

import marks
from one_line import TAU, circle
from PIL import Image, ImageDraw

SIZE = 1024
SS = 3  # draw at 3x and scale down, so curves and slanted strokes come out smooth
OUT = Path(__file__).with_name("bots")



def line(d, points, width):
    """A stroke with round caps and joins."""
    pts = [(x * SS, y * SS) for x, y in points]
    d.line(pts, fill=255, width=width * SS, joint="curve")
    r = width * SS / 2
    for x, y in pts:
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)


def pulse(d):
    start = circle(238, 520, 28, 0, TAU)
    line(d, [*start, (392, 520), (446, 352), (528, 690), (592, 430), (636, 520), (796, 520), (796, 478), (796, 562)], 40)


def envelope(d):
    x0, y0, x1, y1 = 262, 360, 762, 690
    line(d, [(x0, y0), (x0, y1), (x1, y1), (x1, y0), (x0, y0), (512, 556), (x1, y0)], 40)


def drawn(glyph):
    """A glyph drawn by one of the functions above, as a mask."""
    img = Image.new("L", (SIZE * SS, SIZE * SS), 0)
    glyph(ImageDraw.Draw(img))
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def make(name, mask):
    OUT.mkdir(exist_ok=True)
    out = OUT / f"{name}.png"
    marks.tile(SIZE, mask).save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    make("front-desk", marks.mask(marks.BELL_SMALL, SIZE, fill=0.9))
    make("watchdog", drawn(pulse))
    make("appeals", drawn(envelope))
