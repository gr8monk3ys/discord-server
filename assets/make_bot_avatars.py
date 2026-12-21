"""Avatars for Front Desk and its webhooks, in the server icon's colours: one paper glyph on
forest green (see make_brand.py).

  front-desk.png  a desk bell: the bot itself
  watchdog.png    a pulse line: the watchdog webhook that reports restarts in the mod log
  appeals.png     an envelope: the webhook the ban-appeal form posts through
"""
from pathlib import Path

from PIL import Image, ImageDraw

SIZE = 1024
SS = 3  # draw at 3x and scale down, so curves and slanted strokes come out smooth
FOREST, PAPER = (31, 102, 71), (249, 248, 245)
OUT = Path(__file__).with_name("bots")


def s(*values):
    return [v * SS for v in values]


def line(d, points, width):
    """A stroke with round caps and joins."""
    pts = [(x * SS, y * SS) for x, y in points]
    d.line(pts, fill=PAPER, width=width * SS, joint="curve")
    r = width * SS / 2
    for x, y in pts:
        d.ellipse([x - r, y - r, x + r, y + r], fill=PAPER)


def bell(d):
    d.pieslice(s(292, 372, 732, 892), 180, 360, fill=PAPER)  # the dome
    d.rounded_rectangle(s(232, 648, 792, 708), radius=30 * SS, fill=PAPER)  # the plate it sits on
    d.rectangle(s(292, 620, 732, 632), fill=FOREST)  # a paper-thin gap between dome and plate
    d.rounded_rectangle(s(490, 318, 534, 384), radius=10 * SS, fill=PAPER)  # the plunger
    d.ellipse(s(474, 286, 550, 362), fill=PAPER)
    for a, b in (((700, 330), (742, 270)), ((752, 398), (822, 362)), ((772, 478), (848, 478))):
        line(d, [a, b], 18)  # ding


def pulse(d):
    line(d, [(236, 520), (392, 520), (446, 372), (528, 668), (592, 440), (636, 520), (788, 520)], 34)


def envelope(d):
    d.rounded_rectangle(s(252, 352, 772, 692), radius=34 * SS, outline=PAPER, width=30 * SS)
    line(d, [(282, 392), (512, 560), (742, 392)], 30)


def make(name, glyph):
    img = Image.new("RGB", (SIZE * SS, SIZE * SS), FOREST)
    glyph(ImageDraw.Draw(img))
    OUT.mkdir(exist_ok=True)
    out = OUT / f"{name}.png"
    img.resize((SIZE, SIZE), Image.LANCZOS).save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    make("front-desk", bell)
    make("watchdog", pulse)
    make("appeals", envelope)
