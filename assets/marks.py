"""The server's two marks, drawn as a pair: the L (the server) and the desk bell (Front Desk).

Each is one pen line. The L follows the L in the owner's signature (site/public/img/cursive.svg)
and the bell is written the same way: the same loops, the same thick downstrokes, one sweep along
the bottom. make_icon.py, make_bot_avatars.py, listing/make_banner.py and expressions/make_emoji.py
all draw from here, so the marks match wherever they appear.

A line is a list of knots, (x, y, width) on a 1024 grid. There are two cuts of each mark, as with
type sizes: the display cut for the site's plate and the banners, and the small cut, heavier and
with wider loops, for anything seen at 16 to 64 px (the server list, avatars, browser tabs, emoji).
"""

import random

from PIL import Image, ImageDraw

GRID = 1024
NIGHT, PEN, RING = (17, 19, 23), (66, 169, 121), (58, 66, 70)

L = [(318, 352, 20), (400, 372, 34), (520, 346, 36), (640, 268, 30), (692, 206, 30), (668, 170, 34),
     (616, 196, 44), (570, 310, 62), (520, 480, 74), (462, 640, 66), (392, 760, 40), (304, 812, 28),
     (252, 764, 26), (296, 706, 30), (398, 730, 40), (520, 790, 52), (640, 806, 46), (738, 752, 28),
     (790, 690, 14)]
BELL = [(814, 658, 14), (760, 642, 30), (724, 566, 56), (698, 466, 64), (636, 380, 60), (556, 344, 44),
        (506, 324, 32), (482, 268, 30), (520, 224, 32), (558, 268, 30), (534, 324, 32), (484, 344, 44),
        (404, 380, 60), (342, 466, 64), (316, 566, 58), (284, 666, 46), (234, 728, 34), (196, 710, 26),
        (222, 670, 28), (308, 696, 36), (448, 746, 50), (598, 768, 50), (738, 748, 34), (844, 682, 12)]
L_SMALL = [(300, 356, 46), (400, 378, 58), (520, 350, 60), (650, 262, 54), (704, 188, 54), (664, 142, 58),
           (600, 182, 72), (556, 310, 100), (512, 480, 116), (456, 640, 104), (382, 768, 70), (286, 830, 56),
           (214, 766, 54), (276, 692, 56), (392, 722, 68), (520, 790, 86), (650, 806, 78), (752, 742, 56),
           (806, 668, 36)]
BELL_SMALL = [(800, 624, 40), (752, 606, 58), (724, 540, 96), (694, 446, 104), (630, 372, 96), (560, 344, 74),
              (512, 318, 58), (470, 244, 54), (520, 184, 56), (570, 244, 54), (528, 318, 58), (480, 344, 74),
              (410, 372, 96), (346, 446, 104), (316, 540, 98), (284, 650, 82), (222, 744, 62), (158, 712, 54),
              (200, 654, 56), (308, 696, 68), (448, 752, 88), (598, 776, 88), (744, 760, 66), (866, 692, 36)]

STEP = 2.0  # distance between points along a line, in grid units
SMOOTH = 8  # how far the line is relaxed at its knots, in steps


def _spline(knots):
    """Points on a centripetal Catmull-Rom curve through the knots, width included."""
    first = tuple(2 * a - b for a, b in zip(knots[0], knots[1]))
    last = tuple(2 * a - b for a, b in zip(knots[-1], knots[-2]))
    pts = [first, *knots, last]

    def mix(a, b, ta, tb, t):
        return tuple(((tb - t) * p + (t - ta) * q) / (tb - ta) for p, q in zip(a, b))

    out = []
    for p0, p1, p2, p3 in zip(pts, pts[1:], pts[2:], pts[3:]):
        times = [0.0]
        for a, b in ((p0, p1), (p1, p2), (p2, p3)):
            times.append(times[-1] + max(1e-6, ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.25))
        t0, t1, t2, t3 = times
        for i in range(120):
            t = t1 + (t2 - t1) * i / 120
            a1, a2, a3 = mix(p0, p1, t0, t1, t), mix(p1, p2, t1, t2, t), mix(p2, p3, t2, t3, t)
            out.append(mix(mix(a1, a2, t0, t2, t), mix(a2, a3, t1, t3, t), t1, t2, t))
    return [*out, tuple(knots[-1])]


def pen_line(knots):
    """The line as evenly spaced (x, y, width) points, relaxed so no knot shows as a corner."""
    curve, points, along = _spline(knots), [], 0.0
    for a, b in zip(curve, curve[1:]):
        length = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        while along < length:
            points.append(tuple(p + (q - p) * along / length for p, q in zip(a, b)))
            along += STEP
        along -= length
    points.append(curve[-1])
    weights = [2.718281828 ** (-0.5 * (k / SMOOTH) ** 2) for k in range(-3 * SMOOTH, 3 * SMOOTH + 1)]
    n, out = len(points), []
    for i in range(n):
        near = [points[min(n - 1, max(0, i + k))] for k in range(-3 * SMOOTH, 3 * SMOOTH + 1)]
        out.append(tuple(sum(w * p[axis] for w, p in zip(weights, near)) / sum(weights) for axis in range(3)))
    return out


def mask(knots, size, fill=1.0, supersample=4):
    """An L-mode mask of `size` px with the mark on it. `fill` scales the mark about its own middle,
    which is then centred; 1.0 keeps it at the size it has on the grid."""
    line = pen_line(knots)
    left, right = min(x - w / 2 for x, _, w in line), max(x + w / 2 for x, _, w in line)
    top, bottom = min(y - w / 2 for _, y, w in line), max(y + w / 2 for _, y, w in line)
    big, scale = size * supersample, size * supersample / GRID * fill
    dx, dy = big / 2 - (left + right) / 2 * scale, big / 2 - (top + bottom) / 2 * scale
    img = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(img)
    for x, y, w in line:
        cx, cy, r = x * scale + dx, y * scale + dy, w * scale / 2
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def tile(size, glyph, plain=False):
    """Night paper with the mask `glyph` on it in pen green, inside the hairline ring, with the
    site's paper grain. The ring is inset so it survives Discord's circle crop. `plain` leaves out the
    ring and the grain, which only blur a browser-tab icon."""
    big, unit = size * 4, size * 4 / GRID
    frame = Image.new("RGB", (big, big), NIGHT)
    if not plain:
        box = [88 * unit, 88 * unit, 936 * unit, 936 * unit]
        ImageDraw.Draw(frame).ellipse(box, outline=RING, width=round(7 * unit))
    img = frame.resize((size, size), Image.Resampling.LANCZOS)
    img.paste(PEN, (0, 0), glyph)
    if plain:
        return img
    rng, px = random.Random(7), img.load()
    for y in range(size):
        for x in range(size):
            grain = int((rng.random() - 0.5) * 13)
            px[x, y] = tuple(max(0, min(255, c + grain)) for c in px[x, y])
    return img
