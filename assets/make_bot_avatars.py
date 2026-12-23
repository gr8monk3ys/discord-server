"""Avatars for Front Desk and its webhooks, in the server icon's Field Notebook style: one
forest-ink glyph on night paper inside the hairline ring (see marks.py).

  front-desk.png  the desk bell, written like the server's L: the bot itself. Discord shows
                  avatars at 40 px, so it is the small cut
  watchdog.png    a pulse line: the watchdog webhook that reports restarts in the mod log
  appeals.png     an envelope: the webhook the ban-appeal form posts through
"""
from pathlib import Path

import marks
from PIL import Image, ImageDraw

SIZE = 1024
SS = 3  # draw at 3x and scale down, so curves and slanted strokes come out smooth
OUT = Path(__file__).with_name("bots")


def s(*values):
    return [v * SS for v in values]


def line(d, points, width):
    """A stroke with round caps and joins."""
    pts = [(x * SS, y * SS) for x, y in points]
    d.line(pts, fill=255, width=width * SS, joint="curve")
    r = width * SS / 2
    for x, y in pts:
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)


def pulse(d):
    line(d, [(236, 520), (392, 520), (446, 372), (528, 668), (592, 440), (636, 520), (788, 520)], 34)


def envelope(d):
    d.rounded_rectangle(s(252, 352, 772, 692), radius=34 * SS, outline=255, width=30 * SS)
    line(d, [(282, 392), (512, 560), (742, 392)], 30)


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
