"""The server's L and Front Desk's bell (assets/marks.py), as committed."""

from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
RING = 0.402  # the inside edge of the hairline ring, as a share of the picture's width


@pytest.mark.parametrize("name", ["assets/server-icon.png", "assets/bots/front-desk.png",
                                  "site/public/img/server-icon.png"])
def test_mark_sits_inside_its_ring(name):
    """Discord crops to a circle, and a mark that touches the ring reads as a mistake."""
    img = Image.open(ROOT / name).convert("RGB")
    size = img.width
    assert img.height == size
    pixels = img.load()
    reach = [((x - size / 2) ** 2 + (y - size / 2) ** 2) ** 0.5
             for y in range(size) for x in range(size) if pixels[x, y][1] - pixels[x, y][0] > 60]
    assert reach, "no pen-green mark in the picture"
    assert max(reach) < RING * size


def test_tab_icon_is_drawn_for_each_size():
    with Image.open(ROOT / "site" / "public" / "favicon.ico") as ico:
        assert ico.info["sizes"] == {(16, 16), (32, 32), (48, 48)}
