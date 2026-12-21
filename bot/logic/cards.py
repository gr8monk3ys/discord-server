"""Welcome cards: who gets one, and drawing the 1100x400 PNG: a hotel key tag from the Front
Desk, forest green with the member's name in the owner's handwriting and their member number
where the room number goes. The background is clear, so the tag hangs in the chat in both Discord
themes. Pure: no Discord, no network; render_card is CPU-bound, so callers run it in a thread.

Names can be anything Discord allows, so the text is cleaned before drawing: compatibility
forms fold to plain letters (fullwidth, "math bold"), control and format characters go
(including bidi overrides), and anything the chosen font can't draw (emoji, scripts we ship
no font for) is dropped. If nothing drawable is left, the card just says "Welcome"."""

from __future__ import annotations

import functools
import io
import logging
import unicodedata
from pathlib import Path
from typing import Callable

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps, features

log = logging.getLogger(__name__)

WIDTH, HEIGHT = 1100, 400
AVATAR_SIZE = 200
AVATAR_CENTER = (268, 200)
TEXT_X = 404
NUMBER_RIGHT = WIDTH - 116  # the member number ends here; the name stops short of it
NAME_BASELINE = 238  # names sit on one baseline whatever their script or size
HOLE_CENTER = (112, HEIGHT // 2)
MAX_AVATAR_PIXELS = 4096 * 4096  # refuse anything absurd before decoding it

# Field Notebook, night side (theme/field-notebook.theme.css)
GROUND = (22, 24, 29)  # night-card
DOTS = (40, 43, 50)
HAIRLINE = (41, 44, 50)
INK = (250, 250, 250)
INK_MUTED = (171, 176, 186)
INK_FAINT = (118, 124, 135)
PEN = (0x42, 0xA9, 0x79)  # the one pen
PEN_TEXT = (11, 26, 18)

# The key tag
TAG = (31, 102, 71)
TAG_EDGE = (112, 160, 138)  # the line engraved inside the edge
PAPER = (249, 248, 245)  # the site's page
PAPER_DIM = (196, 215, 204)
STEEL = (171, 176, 186)  # the key ring

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
FONTS = {  # script -> file; each ships with its OFL licence next to it
    "latin": "IBMPlexSans-Variable.ttf",
    "arabic": "NotoSansArabic-Variable.ttf",
    "hebrew": "NotoSansHebrew-Variable.ttf",
}
HAND = "hand"  # the owner's own handwriting, as on the site; basic Latin only
HAND_FILE = "LorenzoHand-Bold.ttf"
REMOVE_CATEGORIES = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}
ELLIPSIS = "…"


# ---------------------------------------------------------------- rules
def card_key(user_id: int) -> str:
    """meta key marking that this member got their card (once per member, ever)."""
    return f"card:{user_id}"


def should_card(is_bot: bool, already_done: bool) -> bool:
    return not is_bot and not already_done


RETRY_PREFIX = "card:retry:"
RETRY_EVERY = 10 * 60  # seconds between attempts
RETRY_FOR = 24 * 60 * 60  # then give up
RETRY, GIVE_UP, DROP = "retry", "give_up", "drop"


def retry_key(user_id: int) -> str:
    """meta key for a card that failed to post; the value is the time of the first failure."""
    return f"{RETRY_PREFIX}{user_id}"


def retry_user(key: str) -> int | None:
    """The user id in a retry key, or None if it isn't one."""
    tail = key[len(RETRY_PREFIX):] if key.startswith(RETRY_PREFIX) else ""
    return int(tail) if tail.isascii() and tail.isdigit() else None


def retry_action(first_failed: int, now: int, in_server: bool, already_done: bool) -> str:
    """What to do with a failed card: DROP the record (they left, or the card got posted
    some other way), GIVE_UP after RETRY_FOR, else RETRY."""
    if not in_server or already_done:
        return DROP
    if now - first_failed >= RETRY_FOR:
        return GIVE_UP
    return RETRY


def member_label(count: int | None) -> str | None:
    if not count or count < 1:
        return None
    return f"Member #{count:,}"


# ---------------------------------------------------------------- text
def clean_text(text: str | None, drawable: Callable[[str], bool]) -> str:
    """Fold, strip control/format characters and anything `drawable` rejects, collapse spaces."""
    if not text:
        return ""
    out = []
    for ch in unicodedata.normalize("NFKC", text):
        if ch.isspace():
            out.append(" ")
        elif unicodedata.category(ch) in REMOVE_CATEGORIES:
            continue
        elif drawable(ch):
            out.append(ch)
    return " ".join("".join(out).split())


def fit_text(text: str, measure: Callable[[str], float], max_width: float) -> str:
    """`text`, or its longest prefix plus an ellipsis that fits in `max_width`."""
    if max_width <= 0:
        return ""
    if measure(text) <= max_width:
        return text
    for end in range(len(text) - 1, 0, -1):
        candidate = text[:end].rstrip() + ELLIPSIS
        if candidate != ELLIPSIS and measure(candidate) <= max_width:
            return candidate
    return ""


def initial(name: str | None) -> str:
    for ch in name or "":
        if ch.isalnum():
            return ch.upper()
    return "?"


# ---------------------------------------------------------------- fonts
@functools.lru_cache(maxsize=64)
def load_font(size: int, bold: bool = False, script: str = "latin"):
    """The shipped font for `script` at `size`, or Pillow's default font if it's missing."""
    path = FONT_DIR / (HAND_FILE if script == HAND else FONTS.get(script, FONTS["latin"]))
    try:
        engine = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
        font = ImageFont.truetype(str(path), size, layout_engine=engine)
        try:
            font.set_variation_by_name("Bold" if bold else "Regular")
        except Exception:  # not a variable font, or no such instance: keep its default
            pass
        return font
    except Exception:
        log.warning("cards: couldn't load %s; using Pillow's default font", path.name)
        return ImageFont.load_default(size)


def _glyph(font, ch: str) -> bytes | None:
    try:
        left, top, right, bottom = font.getbbox(ch)
    except Exception:
        return None
    if right <= left or bottom <= top:
        return b""
    img = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(img).text((-left, -top), ch, font=font, fill=255)
    return bytes(img.tobytes()) + f"{img.size}".encode()


_NOTDEF = "\U000F0000"  # private-use plane: no font we ship maps it, so it draws .notdef
_draw_cache: dict[tuple[int, str], bool] = {}


def can_draw(font, ch: str) -> bool:
    """Whether `font` has a real glyph for `ch` (not the .notdef box)."""
    if ch.isspace():
        return True
    key = (id(font), ch)
    if key not in _draw_cache:
        glyph = _glyph(font, ch)
        if glyph is None:
            ok = False
        elif glyph == b"":
            # Invisible: fine for combining marks, useless for anything else.
            ok = unicodedata.category(ch).startswith("M")
        else:
            ok = glyph != _glyph(font, _NOTDEF)
        if len(_draw_cache) > 20_000:
            _draw_cache.clear()
        _draw_cache[key] = ok
    return _draw_cache[key]


def pick_script(text: str, size: int, bold: bool = True) -> str:
    """The shipped script font that can draw the most of `text` (Latin wins ties)."""
    best, best_score = "latin", -1
    for script in FONTS:
        font = load_font(size, bold, script)
        score = sum(1 for ch in text if not ch.isspace() and can_draw(font, ch))
        if score > best_score:
            best, best_score = script, score
    return best


def name_script(text: str, size: int = 72) -> str:
    """The handwriting if it has every letter of `text`, else the font that has the most of it."""
    hand = load_font(size, True, HAND)
    if text and all(can_draw(hand, ch) for ch in text):
        return HAND
    return pick_script(text, size)


def shown_name(name: str | None, alt_name: str | None, size: int = 72) -> str:
    """The first of `name` and `alt_name` with something left to draw, cleaned, or ""."""
    for candidate in (name, alt_name):
        script = pick_script(candidate or "", size)
        cleaned = clean_text(candidate, functools.partial(can_draw, load_font(size, True, script)))
        if cleaned:
            return cleaned
    return ""


# ---------------------------------------------------------------- drawing
def _supersampled_circle(size: int, scale: int = 4) -> Image.Image:
    big = Image.new("L", (size * scale, size * scale), 0)
    ImageDraw.Draw(big).ellipse((0, 0, size * scale - 1, size * scale - 1), fill=255)
    return big.resize((size, size), Image.Resampling.LANCZOS)


def decode_avatar(data: bytes | None, size: int = AVATAR_SIZE) -> Image.Image | None:
    """A square RGBA crop of the avatar, or None if it isn't a usable image."""
    if not data:
        return None
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.width * img.height > MAX_AVATAR_PIXELS:
                return None
            img.seek(0)  # first frame of an animated avatar
            img.load()
            rgba = img.convert("RGBA")
    except Exception:
        return None
    rgba = ImageOps.fit(rgba, (size, size), Image.Resampling.LANCZOS)
    flat = Image.new("RGBA", (size, size), GROUND + (255,))  # transparent avatars sit on the page
    flat.alpha_composite(rgba)
    return flat


def initial_avatar(letter: str, size: int = AVATAR_SIZE) -> Image.Image:
    img = Image.new("RGBA", (size, size), PEN + (255,))
    font = load_font(int(size * 0.46), True, pick_script(letter, int(size * 0.46)))
    if not can_draw(font, letter):
        letter = "?"
    ImageDraw.Draw(img).text((size / 2, size / 2), letter, font=font, fill=PEN_TEXT, anchor="mm")
    return img


@functools.lru_cache(maxsize=8)
def _tag_mask(width: int, height: int, left: int, hole: tuple[int, int], inset: int = 0) -> Image.Image:
    """The key tag's outline as an alpha mask: a long six-sided fob with soft corners and a hole."""
    scale, pad = 2, height // 5  # the padding keeps the blur from flattening corners at the edge
    w, h = width * scale, height * scale
    shoulder, edge = int(h * 0.3), (4 + inset) * scale
    x0, x1, middle = left * scale + inset * scale, w - edge, h // 2
    points = [(x0, middle), (x0 + shoulder, edge), (x1 - shoulder, edge), (x1, middle),
              (x1 - shoulder, h - edge), (x0 + shoulder, h - edge)]
    big = Image.new("L", (w + 2 * pad, h + 2 * pad), 0)
    ImageDraw.Draw(big).polygon([(x + pad, y + pad) for x, y in points], fill=255)
    # Blur then threshold rounds every corner by the same amount.
    big = big.filter(ImageFilter.GaussianBlur(h * 0.05)).point(lambda v: 255 if v > 127 else 0)
    big = big.crop((pad, pad, pad + w, pad + h))
    if not inset:
        r, hx, hy = int(h * 0.05), hole[0] * scale, hole[1] * scale
        ImageDraw.Draw(big).ellipse((hx - r, hy - r, hx + r, hy + r), fill=0)
    return big.resize((width, height), Image.Resampling.LANCZOS)


def key_tag(width: int, height: int, left: int, hole: tuple[int, int]) -> Image.Image:
    """An empty key tag on a clear background, on its ring. `left` is where the tag starts; the
    ring takes the room before it."""
    card = Image.new("RGBA", (width, height), TAG + (0,))
    ring = Image.new("L", (width * 3, height * 3), 0)
    r = int(height * 0.13)
    cx, cy = hole[0] - r, hole[1]
    box = tuple(3 * v for v in (cx - r, cy - r, cx + r, cy + r))
    ImageDraw.Draw(ring).ellipse(box, outline=255, width=3 * max(4, height // 44))
    ring = ring.resize((width, height), Image.Resampling.LANCZOS)
    steel = Image.new("RGBA", (width, height), STEEL + (255,))
    card.paste(steel, (0, 0), ring)  # the half of the ring behind the tag
    body = Image.new("RGBA", (width, height), TAG + (255,))
    inset = max(8, height // 26)
    outer = _tag_mask(width, height, left, hole, inset)
    inner = _tag_mask(width, height, left, hole, inset + max(2, height // 130))
    body.paste(Image.new("RGBA", (width, height), TAG_EDGE + (255,)), (0, 0), ImageChops.subtract(outer, inner))
    card.paste(body, (0, 0), _tag_mask(width, height, left, hole))
    front = ring.copy()
    front.paste(0, (0, cy, width, height))
    card.paste(steel, (0, 0), front)  # and the half in front
    return card


def paste_face(card: Image.Image, face: Image.Image, center: tuple[int, int], size: int) -> None:
    """A round avatar with a paper rim."""
    cx, cy = center
    rim = size + 12
    card.paste(Image.new("RGBA", (rim, rim), PAPER + (255,)), (cx - rim // 2, cy - rim // 2), _supersampled_circle(rim))
    card.paste(face, (cx - size // 2, cy - size // 2), _supersampled_circle(size))


def fit_name(name: str, width: float, sizes: tuple[int, ...]) -> tuple[str, object]:
    """(text, font) for a name line: the handwriting where it can, shrunk first, then cut short.
    `sizes` are for the printed fonts; the handwriting is lighter, so it is set larger."""
    script = name_script(name)
    scale = 1.35 if script == HAND else 1
    for size in sizes:
        font = load_font(round(size * scale), True, script)
        if font.getlength(name) <= width:
            return name, font
    font = load_font(round(sizes[-1] * scale), True, script)
    return fit_text(name, font.getlength, width), font


def draw_number(draw: ImageDraw.ImageDraw, number: int, caption: str, right: int, baseline: int, size: int) -> int:
    """The room-number spot: a handwritten number with its caption centred below. Returns the left
    edge of whichever is wider."""
    text, small = f"{number:,}", load_font(round(size * 0.19))
    font = load_font(size if len(text) < 4 else round(size * 0.62), True, HAND)
    width = max(font.getlength(text), small.getlength(caption))
    center = right - width / 2
    draw.text((center, baseline), text, font=font, fill=PAPER, anchor="ms")
    draw.text((center, baseline + round(size * 0.33)), caption, font=small, fill=PAPER_DIM, anchor="ms")
    return int(right - width)


def render_card(name: str | None, member_count: int | None, server_name: str | None,
                avatar: bytes | None, alt_name: str | None = None) -> bytes:
    """The welcome card as PNG bytes. `alt_name` (e.g. the username) is used if nothing in
    `name` is drawable."""
    card = key_tag(WIDTH, HEIGHT, 56, HOLE_CENTER)
    draw = ImageDraw.Draw(card)

    shown = shown_name(name, alt_name)
    face = decode_avatar(avatar) or initial_avatar(initial(shown))
    paste_face(card, face, AVATAR_CENTER, AVATAR_SIZE)

    text_right = NUMBER_RIGHT
    if member_label(member_count):
        text_right = draw_number(draw, member_count, "member", NUMBER_RIGHT, 240, 150) - 36
    width = text_right - TEXT_X

    draw.text((TEXT_X, 142), "Welcome in,", font=load_font(34), fill=PAPER_DIM, anchor="ls")
    text, font = fit_name(shown or "stranger", width, (74, 62, 52, 44))
    draw.text((TEXT_X, NAME_BASELINE), text, font=font, fill=PAPER, anchor="ls")

    small = load_font(28)
    server = clean_text(server_name, functools.partial(can_draw, small))
    if server:
        draw.text((TEXT_X, 296), fit_text(server, small.getlength, width), font=small, fill=PAPER_DIM, anchor="ls")

    buf = io.BytesIO()
    card.save(buf, "PNG", optimize=True)
    return buf.getvalue()
