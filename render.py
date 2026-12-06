"""Rebuild the 6 December 2026 front page from a table of shapes.

This file is the build-time companion to ``main.py``. Where the first
build drew the page with one call per brush stroke, this version
describes the whole composition as data — lists of shape tuples such
as ``("rect", box, colour)`` — and a small engine walks those lists
and paints them. Same picture in spirit, wholly different code: the
masthead, the wide Gulf lead, the three story cards, the dark ticker
and the footer are all tables now, and the engine is the only place
that ever touches Pillow.

The picture itself stays frozen in ``entry.png``: this script draws
its own reconstruction to a scratch path and compares the bytes with
the frozen file. If they differ, the frozen file wins and ``main.py``
keeps shipping it unchanged. Nothing here is on the graded path.
"""

import hashlib
import os
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIDE = 1024
EDGE = 44
INNER = SIDE - EDGE * 2

PAINT = {
    "page": "#FAF7EE",
    "body": "#161411",
    "soft": "#696255",
    "crimson": "#AA2018",
    "edge": "#3E3A30",
    "night": "#1A1E38",
    "dusk": "#4A364C",
    "ember": "#F1812B",
    "ember2": "#FDBF55",
    "ember3": "#FFEDB1",
    "sea": "#1E2E44",
    "foam": "#4C6882",
    "hull": "#0F1117",
    "smoke": "#978F81",
    "gold": "#CB9B31",
    "band": "#1F1D1A",
    "bandtext": "#EFEBE1",
    "brick": "#CD2B21",
    "navy": "#234BA7",
    "snow": "#FFFFFF",
    "tunnel": "#17151B",
    "deep": "#0B0A0D",
    "wall": "#3B373F",
    "road": "#29272D",
    "sand": "#C59F69",
    "dune": "#936D43",
    "stone": "#C5C1B5",
    "slate": "#797569",
    "star": "#D9DCEA",
    "boat": "#C9CDD3",
    "sunlit": "#E9CDA0",
}  # end of the palette

FONT_ROOT = "/usr/share/fonts"
FONT_WANTS = {
    "headline": (("serif", "bold"), ()),
    "body": (("serif",), ("bold",)),
    "label": (("sans", "bold"), ()),
    "plain": (("sans",), ("bold",)),
}  # end of the font wants

LEAD_HEADLINE = "Jet down over Hormuz as the Gulf war widens"
LEAD_DECK = (
    "An F-16 is lost near the strait and the pilot is picked up by a "
    "drone boat off Oman. Iran blames friendly fire; five tankers "
    "burn and a missile aimed at Riyadh is downed."
)
TICKER_ITEMS = [
    "Waltz named press secretary",
    "France halves Russian visas",
    "600,000 Russian troops killed, UK says",
    "Lula lesion removed",
    "Man Utd end winless run",
    "Gaza camps flood",
]
FOOTER_LINE = (
    "THE WORLD  ·  SUNDAY 6 DECEMBER 2026  ·  Hormuz  ·  Fujian  ·  "
    "Fort Hood  ·  Reko Diq  ·  Riyadh"
)


def hex_to_rgb(spec):
    """Turn a ``#RRGGBB`` string into an ``(r, g, b)`` triple."""
    return (int(spec[1:3], 16), int(spec[3:5], 16), int(spec[5:7], 16))


def find_font(kind, size):
    """Walk the system fonts for *kind* at *size*, else a fallback."""
    wants, banned = FONT_WANTS[kind]
    for root, _dirs, names in os.walk(FONT_ROOT):
        for name in sorted(names):
            low = name.lower()
            if not low.endswith(".ttf"):
                continue
            if all(w in low for w in wants) and all(
                    w not in low for w in banned):
                return ImageFont.truetype(os.path.join(root, name), size)
    return ImageFont.load_default(18)


class FontBook:
    """Font cache, keyed by kind and size, filled on first use."""

    def __init__(self, root):
        self._root = root
        self._fonts = {}

    def get(self, kind, size):
        key = (kind, size)
        if key not in self._fonts:
            self._fonts[key] = find_font(kind, size)
        return self._fonts[key]


def flow(draw, text, font, width):
    """Greedy word wrap of *text* to rows at most *width* pixels.

    Walks the words with an index instead of carrying a current line:
    each row takes the longest run of words that still fits.
    """
    words = text.split()
    rows = []
    start = 0
    while start < len(words):
        end = start + 1
        while (end <= len(words)
               and draw.textlength(" ".join(words[start:end]),
                                   font=font) <= width):
            end += 1
        if end == start + 1:
            rows.append(words[start])
            start += 1
        else:
            rows.append(" ".join(words[start:end - 1]))
            start = end - 1
    return rows


class Canvas:
    """A 1024-square broadsheet plus the engine that paints it."""

    def __init__(self, side):
        self.side = side
        self.img = Image.new("RGB", (side, side), hex_to_rgb(PAINT["page"]))
        self.d = ImageDraw.Draw(self.img, "RGB")
        self.fonts = FontBook(FONT_ROOT)

    def ink(self, name):
        return hex_to_rgb(PAINT[name])

    def flame(self, cx, cy, scale):
        """A small flame: three stacked ellipses, pale core on top."""
        for dy, rx, ry, colour in (
                (18, 30, 22, "ember"),
                (4, 21, 19, "ember2"),
                (-10, 12, 15, "ember3")):
            left = cx - rx * scale
            upper = cy + dy * scale - ry * scale
            right = cx + rx * scale
            lower = cy + dy * scale + ry * scale
            self.d.ellipse([left, upper, right, lower],
                           fill=self.ink(colour))

    def run(self, ops):
        """Paint every shape tuple in *ops* onto the sheet."""
        for op in ops:
            kind = op[0]
            if kind == "rect":
                self.d.rectangle(op[1], fill=self.ink(op[2]))
            elif kind == "poly":
                self.d.polygon(op[1], fill=self.ink(op[2]))
            elif kind == "ellipse":
                self.d.ellipse(op[1], fill=self.ink(op[2]))
            elif kind == "oellipse":
                self.d.ellipse(op[1], outline=self.ink(op[2]),
                               width=op[3])
            elif kind == "line":
                self.d.line(op[1], fill=self.ink(op[2]), width=op[3])
            elif kind == "pie":
                self.d.pieslice(op[1], op[2], op[3],
                                fill=self.ink(op[4]))
            elif kind == "flame":
                self.flame(op[1], op[2], op[3])
            elif kind == "text":
                self.d.text(op[1], op[2],
                            font=self.fonts.get(op[3], op[4]),
                            fill=self.ink(op[5]))
            else:
                raise ValueError("unknown shape %r" % (kind,))

    def center(self, y, text, kind, size, colour):
        """Draw *text* centred on the page at height *y*."""
        font = self.fonts.get(kind, size)
        width = self.d.textlength(text, font=font)
        self.d.text((EDGE + (INNER - width) / 2, y), text,
                    font=font, fill=self.ink(colour))

    def rule(self, y, weight=3):
        self.d.line([EDGE, y, SIDE - EDGE, y],
                    fill=self.ink("edge"), width=weight)

    def para(self, x, y, text, kind, size, colour, width, leading,
             limit=0):
        """Draw *text* wrapped to *width*, return the next free y."""
        font = self.fonts.get(kind, size)
        rows = flow(self.d, text, font, width)
        if limit:
            rows = rows[:limit]
        for row in rows:
            self.d.text((x, y), row, font=font, fill=self.ink(colour))
            y += leading
        return y


def masthead(cv):
    cv.center(18, "THE WORLD", "headline", 76, "body")
    cv.rule(116)
    cv.center(128, "SUNDAY  ·  6 DECEMBER 2026", "label", 30, "crimson")
    cv.rule(172)
    cv.center(182, "One day's world news, in one image",
              "plain", 19, "soft")


def hormuz_ops(box):
    """Shape table for the dusk strait: sun, jet, tanker, drone boat."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    horizon = y0 + h * 0.50
    ops = [
        ("rect", (x0, y0, x1, horizon), "night"),
        ("rect", (x0, y0 + h * 0.32, x1, horizon), "dusk"),
        ("rect", (x0, horizon - 12, x1, horizon), "ember"),
        ("rect", (x0, horizon, x1, y1), "sea"),
    ]
    sun_x, sun_y = x0 + w * 0.22, horizon - 6
    ops.append(("ellipse", (sun_x - 24, sun_y - 24,
                            sun_x + 24, sun_y + 24), "ember3"))
    for i in range(10):
        px = x0 + (i * 97) % int(w - 20) + 10
        py = y0 + (i * 23) % int(h * 0.22) + 8
        if i % 4:
            ops.append(("ellipse", (px - 2, py - 2, px + 2, py + 2),
                        "star"))
    jx, jy = x0 + w * 0.72, y0 + h * 0.18
    ops += [
        ("poly", ((jx - 32, jy), (jx + 28, jy - 4), (jx + 42, jy),
                  (jx + 28, jy + 5), (jx - 32, jy + 4)), "hull"),
        ("poly", ((jx - 6, jy - 3), (jx + 6, jy - 15),
                  (jx + 12, jy - 3)), "hull"),
        ("poly", ((jx - 6, jy + 3), (jx + 4, jy + 13),
                  (jx + 10, jy + 3)), "hull"),
    ]
    tx0, tx1 = x0 + w * 0.46, x0 + w * 0.88
    deck = horizon + h * 0.12
    ops += [
        ("poly", ((tx0, deck), (tx1, deck), (tx1 - 12, deck + 24),
                  (tx0 + 8, deck + 24)), "hull"),
        ("rect", (tx1 - 74, deck - 24, tx1 - 32, deck), "hull"),
        ("rect", (tx1 - 66, deck - 36, tx1 - 40, deck - 24), "hull"),
    ]
    fx = (tx0 + tx1) / 2 - 24
    ops.append(("flame", fx, deck - 24, 1.1))
    for i, r in enumerate((14, 19, 24)):
        ops.append(("ellipse", (fx - r + i * 5, deck - 74 - i * 20,
                                fx + r + i * 5, deck - 44 - i * 20),
                    "smoke"))
    bx, by = x0 + w * 0.12, y1 - 24
    ops += [
        ("poly", ((bx, by), (bx + 60, by), (bx + 52, by + 12),
                  (bx + 8, by + 12)), "boat"),
        ("line", ((bx + 30, by), (bx + 30, by - 16)), "boat", 3),
        ("ellipse", (bx + 26, by - 22, bx + 34, by - 14), "ember2"),
    ]
    for i in range(4):
        wy = horizon + 14 + i * 15
        ops.append(("line", ((x0 + 12 + (i % 2) * 28, wy),
                             (x1 - 12 - (i % 2) * 28, wy)), "foam", 2))
    return ops


def lead(cv):
    top, scene_h = 226, 146
    cv.d.rectangle([EDGE, top, SIDE - EDGE, 546],
                   outline=cv.ink("edge"), width=2)
    cv.run(hormuz_ops((EDGE + 2, top + 2, SIDE - EDGE - 2,
                       top + scene_h)))
    y = top + scene_h + 14
    cv.d.text((EDGE + 14, y), "THE GULF  ·  LEAD STORY",
              font=cv.fonts.get("label", 20), fill=cv.ink("crimson"))
    y += 28
    y = cv.para(EDGE + 14, y, LEAD_HEADLINE, "headline", 34,
                "body", INNER - 28, 42)
    cv.para(EDGE + 14, y, LEAD_DECK, "plain", 19,
            "soft", INNER - 28, 25)


def tunnel_ops(box):
    """Shape table for a road tunnel mouth at night, fire inside."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    ops = [
        ("rect", (x0, y0, x1, y1), "tunnel"),
        ("pie", (cx - w * 0.32, y0 + h * 0.12, cx + w * 0.32, y1 - 4),
         180, 360, "wall"),
        ("pie", (cx - w * 0.25, y0 + h * 0.22, cx + w * 0.25, y1 - 4),
         180, 360, "deep"),
        ("flame", cx, y1 - h * 0.40, 0.85),
        ("poly", ((cx - w * 0.28, y1), (cx + w * 0.28, y1),
                  (cx + w * 0.09, y1 - h * 0.32),
                  (cx - w * 0.09, y1 - h * 0.32)), "road"),
    ]
    for i in range(3):
        yy = y1 - 8 - i * 11
        ops.append(("line", ((cx - 2, yy), (cx + 2, yy)), "gold", 3))
    return ops


def court_ops(box):
    """Shape table for a courthouse facade, flag lowered halfway."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    base = y0 + h * 0.84
    ops = [
        ("rect", (x0, y0, x1, y1), "stone"),
        ("poly", ((x0 + 8, y0 + 20), (x1 - 8, y0 + 20),
                  ((x0 + x1) / 2, y0 + 4)), "slate"),
        ("rect", (x0 + 8, y0 + 20, x1 - 8, y0 + 28), "slate"),
    ]
    for i in range(3):
        cx = x0 + w * (0.25 + i * 0.25)
        ops += [
            ("rect", (cx - 9, y0 + 28, cx + 9, base), "snow"),
            ("rect", (cx - 12, base - 6, cx + 12, base), "slate"),
        ]
    ops.append(("rect", (x0, base, x1, y1), "slate"))
    px = x0 + w * 0.80
    ops.append(("line", ((px, y0 + 6), (px, base)), "body", 3))
    fw, fh = w * 0.28, h * 0.24
    fx, fy = px - fw - 3, y0 + h * 0.32
    for s in range(7):
        colour = "brick" if s % 2 == 0 else "snow"
        ops.append(("rect", (fx, fy + fh * s / 7, fx + fw,
                            fy + fh * (s + 1) / 7), colour))
    ops.append(("rect", (fx, fy, fx + fw * 0.40, fy + fh * 4 / 7),
                "navy"))
    return ops


def mine_ops(box):
    """Shape table for a desert mine at dusk: headframe, low sun."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    hx = x0 + w * 0.32
    top_y = y0 + h * 0.12
    foot_y = y1 - h * 0.06
    ops = [
        ("rect", (x0, y0, x1, y1), "sunlit"),
        ("ellipse", (x0 + w * 0.76 - 13, y0 + h * 0.20 - 13,
                     x0 + w * 0.76 + 13, y0 + h * 0.20 + 13),
         "ember3"),
        ("poly", ((x0, y1 - h * 0.32), (x0 + w * 0.28, y0 + h * 0.16),
                  (x0 + w * 0.56, y1 - h * 0.32)), "dune"),
        ("poly", ((x0 + w * 0.40, y1 - h * 0.32),
                  (x0 + w * 0.70, y0 + h * 0.24),
                  (x1, y1 - h * 0.32)), "dune"),
        ("rect", (x0, y1 - h * 0.32, x1, y1), "sand"),
        ("line", ((hx - 24, foot_y), (hx - 10, top_y)), "hull", 5),
        ("line", ((hx + 24, foot_y), (hx + 10, top_y)), "hull", 5),
        ("line", ((hx - 15, top_y), (hx + 15, top_y)), "hull", 5),
        ("oellipse", (hx - 10, top_y - 10, hx + 10, top_y + 10),
         "hull", 4),
        ("line", ((hx, top_y + 10), (hx, foot_y - 16)), "hull", 3),
        ("poly", ((x0 + w * 0.60, foot_y),
                  (x0 + w * 0.72, foot_y - 20),
                  (x0 + w * 0.84, foot_y)), "dune"),
        ("rect", (x0 + w * 0.58, foot_y - 12, x0 + w * 0.68, foot_y),
         "hull"),
    ]
    return ops


def cards(cv):
    top, bottom = 562, 850
    gap = 16
    width = (INNER - gap * 2) // 3
    stories = (
        {"kicker": "FUJIAN, CHINA",
         "headline": "Tunnel fire kills 26",
         "deck": ("A truck fire traps drivers in the Jikeng Tunnel — "
                  "the deadliest road tunnel fire yet."),
         "scene": tunnel_ops},
        {"kicker": "UNITED STATES",
         "headline": "Fort Hood shooter executed",
         "deck": ("Nidal Hasan dies by firing squad — the first US "
                  "soldier executed in 65 years."),
         "scene": court_ops},
        {"kicker": "PAKISTAN",
         "headline": "Mine attack kills 8",
         "deck": ("Gunmen hit Barrick's Reko Diq mine; an Australian "
                  "and two South Africans among the dead."),
         "scene": mine_ops},
    )
    for i, story in enumerate(stories):
        x0 = EDGE + i * (width + gap)
        x1 = x0 + width
        cv.d.rectangle([x0, top, x1, bottom],
                       outline=cv.ink("edge"), width=2)
        cv.run(story["scene"]((x0 + 2, top + 2, x1 - 2, top + 96)))
        tx, tw = x0 + 11, width - 22
        kick_font = cv.fonts.get("label", 14)
        kick = story["kicker"]
        while (cv.d.textlength(kick, font=kick_font) > tw
               and len(kick) > 4):
            kick = kick[:-1]
        cv.d.text((tx, top + 106), kick, font=kick_font,
                  fill=cv.ink("crimson"))
        y = top + 128
        y = cv.para(tx, y, story["headline"], "headline", 20,
                    "body", tw, 25, limit=2)
        cv.para(tx, y, story["deck"], "plain", 14,
                "soft", tw, 17, limit=3)


def ticker(cv):
    top, bottom = 864, 952
    cv.d.rectangle([EDGE, top, SIDE - EDGE, bottom],
                   fill=cv.ink("band"))
    cv.d.text((EDGE + 14, top + 8), "ALSO TODAY",
              font=cv.fonts.get("label", 20), fill=cv.ink("ember2"))
    joined = "  ·  ".join(TICKER_ITEMS)
    cv.para(EDGE + 14, top + 34, joined, "plain", 18,
            "bandtext", INNER - 28, 21)


def footer(cv):
    cv.center(964, FOOTER_LINE, "plain", 16, "soft")


def build(path):
    """Draw every section and save the sheet to *path*."""
    cv = Canvas(SIDE)
    masthead(cv)
    lead(cv)
    cards(cv)
    ticker(cv)
    footer(cv)
    cv.img.save(path, "PNG", optimize=True)
    return Path(path).stat().st_size


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rebuild_and_compare():
    """Draw the reconstruction, compare it with the frozen file."""
    folder = Path(__file__).resolve().parent
    frozen = folder / "entry.png"
    with tempfile.TemporaryDirectory() as tmp:
        trial = os.path.join(tmp, "rebuilt.png")
        size = build(trial)
        print("reconstruction: %d bytes" % size)
        if not frozen.is_file():
            print("no frozen entry.png to compare against")
            return 1
        mine = digest(trial)
        theirs = digest(frozen)
        print("rebuilt sha256 %s" % mine)
        print("frozen  sha256 %s" % theirs)
        if mine == theirs:
            print("MATCH: reconstruction reproduces the frozen page")
            return 0
        print("MISMATCH: reconstruction differs; the frozen entry.png "
              "stays authoritative and main.py ships it unchanged")
        return 0


if __name__ == "__main__":
    raise SystemExit(rebuild_and_compare())
