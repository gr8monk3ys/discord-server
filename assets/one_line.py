"""The look of everything this server shows on Discord: one pen line on dark green.

The colours are the night side of the theme the sites share. The two marks, the L and the bell,
are in marks.py and sit at the round table: a rim with one open seat, which is yours. A seal is a word drawn in one
stroke: consonants stand on an outer ring and vowels on an inner one; start at the small
circle, go from letter to letter, skip any letter already touched, and stop at the bar.
The lettering is Lorenzo Hand, read from the site's own font file.
"""

import io
import math
from functools import cache
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
HAND = ROOT / "site" / "src" / "fonts" / "LorenzoHand-Bold.woff2"

GROUND, LINE, TEXT = (17, 51, 36), (211, 241, 220), (242, 249, 243)
SOFT, RIM, HAIR = (180, 209, 190), (112, 158, 131), (58, 90, 74)
SS = 6  # draw at 6x and scale down, so the line comes out smooth

TAU = math.tau
CONSONANTS, VOWELS, INNER = "BCDFGHJKLMNPQRSTVWXZ", "AEIOUY", 0.46
RING = {c: (math.cos(a), math.sin(a)) for i, c in enumerate(CONSONANTS) for a in [i / 20 * TAU - TAU / 4]}
RING |= {
    c: (math.cos(a) * INNER, math.sin(a) * INNER) for i, c in enumerate(VOWELS) for a in [(i + 0.5) / 6 * TAU - TAU / 4]
}


@cache
def _hand_bytes() -> bytes:
    f = TTFont(HAND)
    f.flavor = None  # Pillow reads plain TrueType on every platform, woff2 only on some
    out = io.BytesIO()
    f.save(out)
    return out.getvalue()


def hand(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(io.BytesIO(_hand_bytes()), max(1, round(size)))


def circle(cx, cy, r, start=0.0, end=TAU):
    n = max(12, int(abs(end - start) * 24))
    return [
        (cx + r * math.cos(start + (end - start) * i / n), cy + r * math.sin(start + (end - start) * i / n))
        for i in range(n + 1)
    ]


def seal(word: str, ring=0.13, bar=0.17):
    """The word as one stroke, scaled to fill a circle of radius 1 round (0, 0)."""
    stops = [RING[c] for c in dict.fromkeys(word.upper()) if c in RING]
    (x0, y0), (x1, y1) = stops[:2]
    a = math.atan2(y1 - y0, x1 - x0)
    points = circle(x0, y0, ring, a, a + TAU) + stops[1:]
    (px, py), (x, y) = stops[-2:]
    a = math.atan2(y - py, x - px) + TAU / 4
    bx, by = math.cos(a) * bar, math.sin(a) * bar
    points += [(x + bx, y + by), (x - bx, y - by)]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    k = max(math.hypot(px - cx, py - cy) for px, py in points)
    return [((px - cx) / k, (py - cy) / k) for px, py in points]


def smooth(points, closed=False, per=12):
    """A soft curve through the points (Catmull-Rom)."""
    n = len(points)

    def at(i):
        return points[i % n] if closed else points[max(0, min(n - 1, i))]

    out = []
    for i in range(n if closed else n - 1):
        a, b, c, d = at(i - 1), at(i), at(i + 1), at(i + 2)
        for k in range(per):
            t = k / per
            out.append(
                tuple(
                    0.5
                    * (
                        2 * b[j]
                        + (c[j] - a[j]) * t
                        + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * t * t
                        + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * t**3
                    )
                    for j in (0, 1)
                )
            )
    return [*out, points[0] if closed else points[-1]]


def rim(cx, cy, r, seat):
    """The round table: its edge, broken at the upper left by the open seat. Two lines to draw."""
    a, gap = -TAU * 3 / 8, 2 * math.asin(seat / 2 / r)
    return circle(cx, cy, r, a + gap, a + TAU - gap), circle(cx + r * math.cos(a), cy + r * math.sin(a), seat)


class Sheet:
    """Dark green to draw on, in the picture's own pixels."""

    def __init__(self, w: int, h: int):
        self.size = (w, h)
        self.img = Image.new("RGB", (w * SS, h * SS), GROUND)
        self.d = ImageDraw.Draw(self.img)

    def line(self, points, width, ink=LINE):
        """A stroke with round caps and joins."""
        pts = [(x * SS, y * SS) for x, y in points]
        self.d.line(pts, fill=ink, width=round(width * SS), joint="curve")
        r = width * SS / 2
        for x, y in (pts[0], pts[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=ink)

    def dot(self, x, y, r, ink=LINE):
        self.d.ellipse([(x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS], fill=ink)

    def seal(self, word, cx, cy, r, width, ink=LINE):
        self.line([(cx + x * r, cy + y * r) for x, y in seal(word)], width, ink)

    def text(self, x, y, words, size, ink=TEXT, anchor="ls"):
        self.d.text((x * SS, y * SS), words, font=hand(size * SS), fill=ink, anchor=anchor)

    def finish(self) -> Image.Image:
        return self.img.resize(self.size, Image.LANCZOS)
