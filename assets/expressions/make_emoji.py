"""Custom emoji pack for the server, in the style of the server icon and the bot avatars
(../one_line.py, ../marks.py).

    python make_emoji.py        # writes emoji/<name>.png (128x128, transparent corners) and contact-sheet.png

One construction for every emoji: a dark green stamp (a rounded square with a hairline on its
edge) carrying one mark drawn with one pen. The mark is either a drawing or a word of one to
three characters in Lorenzo Hand, thickened to the weight of the drawings. The stamp is what
makes the set work on both Discord themes: the mark always sits on the same green, so it keeps
the same contrast on a white chat as on a dark one.

The ink says what kind of emoji it is:

    PEN    wins, hype, neutral words and the server's own things
    MUTED  losses, salt and bad connections

Emoji are shown at 22 to 48 px, so every mark is one idea whose main strokes are at least 8
units thick on the 128-unit grid; anything thinner is a detail the mark still reads without.
Everything is drawn at 8x and downsampled with LANCZOS; nothing is random, so a re-run writes
the same pixels. contact-sheet.png shows the set at 64, 32 and 22 px on both themes.
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import marks
from one_line import GROUND as NIGHT
from one_line import HAIR as HAIRLINE
from one_line import LINE as PEN
from one_line import hand, smooth

OUT = Path(__file__).with_name("emoji")

SIZE = 128  # the grid every coordinate below is in, and the size of the PNG
SS = 8  # draw at 8x and scale down, so curves and slanted strokes come out smooth
C = SIZE / 2

MUTED = (143, 181, 158)

RADIUS = 28  # corner radius of the stamp
EDGE = 2.5  # hairline on its edge

# ---------------------------------------------------------------- the stamp
class Stamp:
    """Dark green to draw on, in grid units. finish() cuts the stamp out of it."""

    def __init__(self):
        self.img = Image.new("RGB", (SIZE * SS, SIZE * SS), NIGHT)
        self.d = ImageDraw.Draw(self.img)

    def line(self, points, width, ink=PEN):
        """A stroke with round caps and joins."""
        pts = [(x * SS, y * SS) for x, y in points]
        self.d.line(pts, fill=ink, width=round(width * SS), joint="curve")
        r = width * SS / 2
        for x, y in pts:
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=ink)

    def arc(self, cx, cy, r, start, end, width, ink=PEN):
        """Part of a circle as a round-capped stroke; angles in degrees, clockwise from 3 o'clock."""
        n = max(8, int(abs(end - start) / 3))
        angles = [math.radians(start + (end - start) * i / n) for i in range(n + 1)]
        self.line([(cx + r * math.cos(a), cy + r * math.sin(a)) for a in angles], width, ink)

    def poly(self, points, ink=PEN):
        self.d.polygon([(x * SS, y * SS) for x, y in points], fill=ink)

    def disc(self, cx, cy, rx, ink=PEN, ry=None):
        ry = rx if ry is None else ry
        self.d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=ink)

    def box(self, x0, y0, x1, y1, radius=0, ink=PEN):
        self.d.rounded_rectangle([x0 * SS, y0 * SS, x1 * SS, y1 * SS], radius=radius * SS, fill=ink)

    def pie(self, x0, y0, x1, y1, start, end, ink=PEN):
        self.d.pieslice([x0 * SS, y0 * SS, x1 * SS, y1 * SS], start, end, fill=ink)

    def turn(self, degrees, cx=C, cy=C, shift=(0, 0)):
        """Rotate what has been drawn so far, clockwise, about (cx, cy), then move it by `shift`."""
        self.img = self.img.rotate(-degrees, resample=Image.BICUBIC, center=(cx * SS, cy * SS),
                                   translate=(shift[0] * SS, shift[1] * SS), fillcolor=NIGHT)
        self.d = ImageDraw.Draw(self.img)

    def word(self, text, ink=PEN, cap=62, max_width=92):
        """`text` centred on the stamp, up to `cap` units tall and `max_width` wide, as thick as the drawings."""
        ref, bold = 400, 3 * SS
        x0, y0, x1, y1 = hand(ref).getbbox(text)
        size = ref * min(cap * SS / (y1 - y0), max_width * SS / (x1 - x0))
        f, mid = hand(size), C * SS
        x0, y0, x1, y1 = f.getbbox(text)
        self.d.text((mid - (x0 + x1) / 2, mid - (y0 + y1) / 2), text, font=f, fill=ink, stroke_width=bold,
                    stroke_fill=ink)
        return self

    def finish(self):
        full = SIZE * SS
        frame = [0, 0, full - 1, full - 1]
        self.d.rounded_rectangle(frame, radius=RADIUS * SS, outline=HAIRLINE, width=round(EDGE * SS))
        mask = Image.new("L", (full, full), 0)
        ImageDraw.Draw(mask).rounded_rectangle(frame, radius=RADIUS * SS, fill=255)
        # Colour and coverage are scaled separately, so no dark or light fringe can form on the edge.
        out = self.img.resize((SIZE, SIZE), Image.LANCZOS).convert("RGBA")
        out.putalpha(mask.resize((SIZE, SIZE), Image.LANCZOS))
        return out


# ---------------------------------------------------------------- shapes
def teardrop(cx, cy, half_w, half_h, lean=0.0, n=120):
    """A drop with its point up: round at the bottom, the point pulled `lean` units sideways."""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        up = (1 + math.cos(t)) / 2  # 1 at the point, 0 at the bottom
        x = half_w * math.sin(t) * math.sin(t / 2) ** 1.5 / 0.69  # 0.69 = the curve's widest value
        pts.append((cx + x + lean * up * up, cy - half_h * math.cos(t)))
    return pts


def curve(p0, c, p1, n=24):
    """A quadratic Bezier from p0 to p1 with control point c."""
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1])
            for t in (i / n for i in range(n + 1))]


# ---------------------------------------------------------------- words
def gg():
    return Stamp().word("GG")


def ez():
    return Stamp().word("EZ")


def lfg():
    return Stamp().word("LFG")


def take_w():
    return Stamp().word("W", cap=76)


def take_l():
    return Stamp().word("L", MUTED, cap=76)


def ff():
    return Stamp().word("FF", MUTED)


def afk():
    return Stamp().word("AFK")


def brb():
    return Stamp().word("BRB")


def clutch():
    return Stamp().word("1v5")


# ---------------------------------------------------------------- glyphs
def mvp():
    """A trophy cup, in one line from the foot up."""
    s = Stamp()
    for cx, start, end in ((38, 90, 270), (90, -90, 90)):  # the handles
        s.arc(cx, 42, 12, start, end, 7)
    bowl = curve((64, 74), (88, 72), (89, 25)) + curve((39, 25), (40, 72), (64, 74))
    s.line([(40, 103), (88, 103), (64, 103), *bowl], 9)
    return s


def rip():
    """A skull."""
    s = Stamp()
    s.line(smooth([(46, 84), (26, 66), (32, 34), (64, 22), (96, 34), (102, 66), (82, 84)]), 9, MUTED)
    s.line([(46, 84), (46, 105), (82, 105), (82, 84)], 9, MUTED)
    s.line([(64, 92), (64, 105)], 7, MUTED)
    for cx in (49, 79):
        s.disc(cx, 58, 9, MUTED, ry=10)
    return s


def fire():
    """A flame, with a smaller one inside."""
    s = Stamp()
    s.line([*smooth([(70, 18), (74, 40), (96, 66), (90, 96), (64, 108), (38, 96), (32, 70), (44, 50)]), (54, 60),
            *smooth([(54, 60), (62, 42), (70, 18)])], 9)
    s.poly(teardrop(64, 84, 13, 17, lean=3))
    return s


def salty():
    """A salt shaker tipped over, pouring."""
    s = Stamp()
    s.line([(46, 54), (82, 54), (87, 98), (41, 98), (46, 54), *curve((46, 54), (46, 26), (64, 26)),
            *curve((64, 26), (82, 26), (82, 54))], 8, MUTED)
    s.disc(64, 40, 4.5, MUTED)
    s.turn(135, C, 62, shift=(-7, -6))
    for x, y in ((92, 90), (83, 102), (102, 104), (94, 115)):  # grains
        s.disc(x, y, 5, MUTED)
    return s


def sus():
    """Side-eye: two half-lidded eyes looking away, one brow up."""
    s = Stamp()
    for cx in (38, 90):
        s.line([(cx - 19, 62), *curve((cx - 19, 62), (cx - 14, 88), (cx, 88)),
                *curve((cx, 88), (cx + 14, 88), (cx + 19, 62)), (cx - 19, 62)], 7)
        s.disc(cx + 8, 71, 8)
    s.line([(72, 44), (108, 32)], 8)  # the raised brow
    s.line([(48, 107), (80, 103)], 8)  # unconvinced mouth
    return s


def star(cx, cy, r, inner=0.48):
    """A five-pointed star, one point up."""
    return [(cx + (r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / 5),
             cy - (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / 5)) for i in range(10)]


def hype():
    """Star-struck: stars for eyes and a wide open grin."""
    s = Stamp()
    for cx in (38, 90):
        s.poly(star(cx, 45, 20))
    s.line([(32, 72), (96, 72), *curve((96, 72), (92, 104), (64, 104)), *curve((64, 104), (36, 104), (32, 72))], 9)
    return s


def sad():
    """A face with a frown and one tear."""
    s = Stamp()
    s.line([(22, 46), (50, 34)], 8, MUTED)
    s.line([(78, 34), (106, 46)], 8, MUTED)
    for cx in (40, 88):
        s.disc(cx, 62, 8, MUTED)
    s.arc(C, 119, 26, 228, 312, 9, MUTED)
    s.poly(teardrop(105, 87, 8.5, 14), MUTED)
    return s


def headshot():
    """A crosshair."""
    s = Stamp()
    s.arc(C, C, 30, 0, 360, 9)
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        s.line([(C + 20 * dx, C + 20 * dy), (C + 48 * dx, C + 48 * dy)], 9)
    s.disc(C, C, 6.5)
    return s


def lag():
    """Signal bars with only the first one lit."""
    s = Stamp()
    for i in range(4):
        s.line([(28 + i * 24, 98), (28 + i * 24, 84 - i * 18)], 13, HAIRLINE if i else MUTED)
    return s


def touchgrass():
    """A tuft of grass in one line: along the ground, up each blade and down again."""
    s = Stamp()
    line = [(16, 102)]
    for x, tip in ((30, (18, 60)), (49, (42, 34)), (68, (72, 22)), (87, (98, 40)), (106, (114, 64))):
        knee = tip[1] + (102 - tip[1]) * 0.4
        line += [*curve((x - 9, 102), (x - 6, knee), tip), *curve(tip, (x + 6, knee), (x + 7, 102))]
    s.line([*line, (114, 102)], 7)
    return s


def frontdesk():
    """The front-desk bell, as on the bot's avatar."""
    s = Stamp()
    s.img.paste(PEN, (0, 0), marks.mask(marks.BELL_SMALL, SIZE * SS, fill=1.12, supersample=1))
    return s


# Discord names need 2+ chars, so the one-letter ones are take_w / take_l.
EMOJI = {
    "gg": gg, "ez": ez, "lfg": lfg, "take_w": take_w, "take_l": take_l,
    "clutch": clutch, "rip": rip, "ff": ff, "afk": afk, "brb": brb,
    "mvp": mvp, "fire": fire, "salty": salty, "sus": sus, "hype": hype,
    "sad": sad, "headshot": headshot, "lag": lag, "touchgrass": touchgrass,
    "frontdesk": frontdesk,
}


def contact_sheet():
    """The whole set as Discord shows it: 64, 32 and 22 px, on the dark theme and on white."""
    stamps = [Image.open(OUT / f"{name}.png") for name in EMOJI]
    sheet = Image.new("RGB", (76 * 10 + 12, 2 * (2 * 76 + 88) + 24), "white")
    for theme, ground in enumerate(((49, 51, 56), (255, 255, 255))):
        top = theme * (sheet.height // 2)
        sheet.paste(ground, (0, top, sheet.width, top + sheet.height // 2))
        for i, stamp in enumerate(stamps):
            for size, x, y in ((64, 12 + i % 10 * 76, 12 + i // 10 * 76), (32, 12 + i * 38, 166), (22, 17 + i * 38, 208)):
                small = stamp.resize((size, size), Image.LANCZOS)
                sheet.paste(small, (x, top + y), small)
    sheet.save(OUT.with_name("contact-sheet.png"), optimize=True)


def main():
    OUT.mkdir(exist_ok=True)
    for name, fn in EMOJI.items():
        path = OUT / f"{name}.png"
        fn().finish().save(path, optimize=True)
        print(f"{path.name:<16} {path.stat().st_size:>6} bytes")
    contact_sheet()


if __name__ == "__main__":
    main()
