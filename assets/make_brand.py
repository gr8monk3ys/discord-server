"""Every picture of the server's own mark, drawn from one idea: the Front Desk's key rack.

A key tag with a handwritten "+1" (room for one more) on forest green is the server icon, the
favicon and the site's masthead. The wide images hang one tag per game on the rack, with the "+1"
on the last hook. The writing is Lorenzo Hand, the face of the site's headings.

    python assets/make_brand.py    # needs Pillow; writes every file in OUTPUTS

Discord crops the icon to a circle or a rounded square, so nothing that matters is near its edge.
"""

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
HAND = ROOT / "site" / "src" / "fonts" / "LorenzoHand-Bold.woff2"
PLEX = ROOT / "bot" / "assets" / "fonts" / "IBMPlexSans-Variable.ttf"
SITE = ROOT / "site" / "public"

FOREST = (31, 102, 71)  # the wall the keys hang on
RAIL = (22, 74, 51)
PAPER = (249, 248, 245)
PAPER_EDGE = (205, 214, 206)
PAPER_DIM = (196, 215, 204)
INK = (24, 78, 53)  # the site's pen, by day
PEN = (66, 169, 121)  # and at night: only the "+1" on the rack wears it
STEEL = (171, 176, 186)

# The games played here (server/layout.py GAMES), broken where the name breaks best.
GAMES = ["Risk of\nRain 2", "Gears\nof War", "Overwatch", "Marvel\nRivals", "Minecraft",
         "Tabletop\nSim", "Wardogs", "Apex\nLegends"]
TAGLINE = "Co-op and PvE nights. No tryhards, no toxicity."


def hand(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(HAND), round(size))


def plex(size: float) -> ImageFont.FreeTypeFont:
    face = ImageFont.truetype(str(PLEX), round(size))
    face.set_variation_by_name("Regular")
    return face


def tag(width: int, height: int, text: str, size: float, fill=PAPER, ink=INK, edge=PAPER_EDGE,
        bold: float = 0) -> Image.Image:
    """One upright key tag on a clear background: a long six-sided fob, hole at the top. `bold` thickens
    the writing by that share of its size, for the sizes where a pen line would disappear."""
    ss, pad = 3, height // 4
    w, h = width * ss, height * ss

    def outline(inset: int) -> Image.Image:
        i, shoulder = inset * ss, h * 0.24
        mask = Image.new("L", (w + 2 * pad, h + 2 * pad), 0)
        points = [(w / 2, i), (w - i, shoulder), (w - i, h - shoulder), (w / 2, h - i), (i, h - shoulder), (i, shoulder)]
        ImageDraw.Draw(mask).polygon([(x + pad, y + pad) for x, y in points], fill=255)
        # Blur then threshold rounds every corner by the same amount.
        mask = mask.filter(ImageFilter.GaussianBlur(w * 0.055)).point(lambda v: 255 if v > 127 else 0)
        return mask.crop((pad, pad, pad + w, pad + h))

    body = outline(0)
    r, hole = w * 0.055, h * 0.15
    ImageDraw.Draw(body).ellipse((w / 2 - r, hole - r, w / 2 + r, hole + r), fill=0)
    face = Image.new("RGBA", (w, h), fill + (255,))
    line = max(2, round(width * 0.012))
    inner = outline(round(width * 0.05))
    inner.paste(0, (0, 0), outline(round(width * 0.05) + line))
    face.paste(edge + (255,), (0, 0), inner)
    ImageDraw.Draw(face).multiline_text((w / 2, h * 0.57), text, font=hand(size * ss), fill=ink, anchor="mm",
                                        align="center", spacing=size * ss * 0.02,
                                        stroke_width=round(size * ss * bold))
    out = Image.new("RGBA", (w, h), fill + (0,))
    out.paste(face, (0, 0), body)
    return out.resize((width, height), Image.Resampling.LANCZOS)


def ringed(image: Image.Image, width: int, height: int) -> Image.Image:
    """`image` (a tag) with its key ring through the hole, on a taller clear canvas."""
    r, top = round(width * 0.15), round(width * 0.24)
    out = Image.new("RGBA", (width, height + top), STEEL + (0,))
    ss = 3
    ring = Image.new("L", (width * ss, (height + top) * ss), 0)
    cx, cy = width / 2, top + height * 0.15 - r
    ImageDraw.Draw(ring).ellipse([v * ss for v in (cx - r, cy - r, cx + r, cy + r)], outline=255,
                                 width=max(3, round(width * 0.028 * ss)))
    ring = ring.resize(out.size, Image.Resampling.LANCZOS)
    steel = Image.new("RGBA", out.size, STEEL + (255,))
    out.paste(steel, (0, 0), ring)
    out.alpha_composite(image, (0, top))
    front = ring.copy()
    front.paste(0, (0, 0, round(cx), height + top))
    out.paste(steel, (0, 0), front)
    return out


def plus_one(height: int, angle: float, *colours) -> Image.Image:
    """The mark: a tilted tag that says "+1", in paper unless `colours` (fill, ink, edge) says otherwise."""
    h = round(height * 0.82)
    w = round(h * 0.76)
    return ringed(tag(w, h, "+1", w * 0.76, *colours, bold=0.022), w, h).rotate(angle, Image.Resampling.BICUBIC, expand=True)


def icon(size: int = 1024) -> Image.Image:
    img = Image.new("RGBA", (size, size), FOREST + (255,))
    mark = plus_one(round(size * 0.96), 12)
    img.alpha_composite(mark, ((size - mark.width) // 2, round((size - mark.height) / 2 - size * 0.04)))
    return img.convert("RGB")


def rack(width: int, height: int, name: str) -> Image.Image:
    """A wide image: the name, the tagline, and two rails of game keys."""
    final = (width, height)
    width, height = width * 2, height * 2  # drawn at twice the size, so tilted edges come out smooth
    u = height / 540
    img = Image.new("RGBA", (width, height), FOREST + (255,))
    draw = ImageDraw.Draw(img)
    left = round(56 * u)
    draw.text((left, 112 * u), name, font=hand(104 * u), fill=PAPER, anchor="ls")
    draw.text((left + 4 * u, 156 * u), TAGLINE, font=plex(24 * u), fill=PAPER_DIM, anchor="ls")

    labels = [*GAMES, "+1"]
    columns, tw, th = 5, round(128 * u), round(166 * u)
    span = (width - 2 * left - tw) / (columns - 1)
    rng = random.Random(3)  # the same gentle swing every run
    for row, y in enumerate((198 * u, 374 * u)):
        draw.rounded_rectangle((left - 8 * u, y - 5 * u, width - left + 8 * u, y + 5 * u), radius=5 * u, fill=RAIL)
        for col in range(columns):
            x = left + tw / 2 + col * span
            i = row * columns + col
            if i < len(labels):
                last = labels[i] == "+1"
                size = (70 if last else 31) * u
                size *= min(1, tw * 0.8 / max(hand(size).getlength(part) for part in labels[i].split("\n")))
                key = tag(tw, th, labels[i], size, PEN if last else PAPER, PAPER if last else INK,
                          (140, 205, 172) if last else PAPER_EDGE, bold=0.02 if last else 0)
                key = key.rotate(rng.uniform(-4, 4), Image.Resampling.BICUBIC, expand=True)
                img.alpha_composite(key, (round(x - key.width / 2), round(y - th * 0.15 + 2 * u)))
            r = 6 * u
            ImageDraw.Draw(img).ellipse((x - r, y - r, x + r, y + r), fill=STEEL)  # the hook
    return img.convert("RGB").resize(final, Image.Resampling.LANCZOS)


def main() -> None:
    server = icon()
    outputs = {
        ROOT / "assets" / "server-icon.png": server,
        SITE / "img" / "server-icon.png": server.resize((512, 512), Image.Resampling.LANCZOS),
        SITE / "img" / "favicon.png": server.resize((64, 64), Image.Resampling.LANCZOS),
        SITE / "img" / "key-tag.webp": plus_one(640, 10, FOREST, PAPER, (112, 160, 138)),  # shows on both pages, day and night
        SITE / "img" / "og.png": rack(1200, 630, "Chill Gamers"),
        ROOT / "assets" / "listing" / "banner.png": rack(960, 540, "Lorenzo's Server"),
        ROOT / "assets" / "listing" / "hero.png": rack(1920, 1080, "Lorenzo's Server"),
    }
    for path, image in outputs.items():
        image.save(path, **({"quality": 90, "method": 6} if path.suffix == ".webp" else {"optimize": True}))
        print(path.relative_to(ROOT), image.size)
    server.save(SITE / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])


if __name__ == "__main__":
    main()
