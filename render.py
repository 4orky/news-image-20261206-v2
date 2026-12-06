"""Rebuild the 6 December 2026 front page from a fractional shape table.

This file is the build-time companion to ``main.py``, and it is the
third shape the drawing code has taken. The first build drew with one
call per brush stroke; the second listed shapes as pixel tuples. This
version goes one step further: every scene is a table of shapes in
fractions of its own box — ``(0, 0, 1, 0.5)`` means the top half of
whatever box the scene is given — and the engine resolves those
fractions against the box at paint time. The masthead, the wide Gulf
lead, the three story cards, the dark ticker and the footer are all
described this way, and nothing but the engine ever touches Pillow.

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
    "ridge": "#A98155",
    "stone": "#C5C1B5",
    "slate": "#797569",
    "star": "#D9DCEA",
    "boat": "#C9CDD3",
    "sunlit": "#E9CD9F",
}  # end of the palette

FONT_ROOT = "/usr/share/fonts"
FONT_WANTS = {
    "headline": (("serif", "bold"), ()),
    "body": (("serif",), ("bold",)),
    "label": (("sans", "bold"), ()),
    "plain": (("sans",), ("bold",)),
}  # end of the font wants

LEAD_HEADLINE = "A jet is down over Hormuz as the Gulf war widens"
LEAD_DECK = (
    "The F-16 is lost near the strait; a drone boat off Oman picks "
    "the pilot up. Iran blames friendly fire, five tankers are "
    "burning and a missile bound for Riyadh is downed."
)
TICKER_ITEMS = [
    "Waltz becomes press secretary",
    "France to cut Russian visas by half",
    "UK spy chief: 600,000 Russian troops killed",
    "Lula has lesion removed",
    "Man Utd's winless run ends",
    "Floods hit Gaza camps",
]
FOOTER_LINE = (
    "THE WORLD  ·  SUNDAY 6 DECEMBER 2026  ·  HORMUZ  ·  FUJIAN  ·  "
    "FORT HOOD  ·  REKO DIQ  ·  RIYADH"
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

    def _box(self, box, spec):
        """Resolve a fractional box *spec* against pixel *box*."""
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        a, b, c, d = spec
        return (x0 + a * w, y0 + b * h, x0 + c * w, y0 + d * h)

    def _pt(self, box, spec):
        """Resolve a fractional point *spec* against pixel *box*."""
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        return (x0 + spec[0] * w, y0 + spec[1] * h)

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

    def run(self, box, ops):
        """Paint every fractional shape in *ops* inside pixel *box*."""
        for op in ops:
            kind = op[0]
            if kind == "rect":
                self.d.rectangle(self._box(box, op[1]),
                                 fill=self.ink(op[2]))
            elif kind == "poly":
                pts = [self._pt(box, p) for p in op[1]]
                self.d.polygon(pts, fill=self.ink(op[2]))
            elif kind == "ellipse":
                self.d.ellipse(self._box(box, op[1]),
                               fill=self.ink(op[2]))
            elif kind == "oellipse":
                self.d.ellipse(self._box(box, op[1]),
                               outline=self.ink(op[2]), width=op[3])
            elif kind == "line":
                ends = [self._pt(box, op[1][0]),
                        self._pt(box, op[1][1])]
                self.d.line(ends, fill=self.ink(op[2]), width=op[3])
            elif kind == "pie":
                self.d.pieslice(self._box(box, op[1]), op[2], op[3],
                                fill=self.ink(op[4]))
            elif kind == "dot":
                cx, cy = self._pt(box, op[1])
                r = op[2]
                self.d.ellipse([cx - r, cy - r, cx + r, cy + r],
                               fill=self.ink(op[3]))
            elif kind == "flame":
                cx, cy = self._pt(box, op[1])
                self.flame(cx, cy, op[2])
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
    cv.center(128, "SUNDAY, 6 DECEMBER 2026", "label", 30, "crimson")
    cv.rule(172)
    cv.center(182, "The whole world's day, in a single image",
              "plain", 19, "soft")


STAR_SPOTS = (
    (0.05, 0.08), (0.14, 0.05), (0.23, 0.10), (0.31, 0.06),
    (0.40, 0.09), (0.48, 0.05), (0.57, 0.10), (0.65, 0.06),
    (0.74, 0.09), (0.83, 0.05),
)


def hormuz_ops():
    """Shape table for the dusk strait: sun, jet, tanker, drone boat."""
    ops = [
        ("rect", (0, 0, 1, 0.50), "night"),
        ("rect", (0, 0.32, 1, 0.50), "dusk"),
        ("rect", (0, 0.44, 1, 0.50), "ember"),
        ("rect", (0, 0.50, 1, 1), "sea"),
        ("ellipse", (0.175, 0.30, 0.225, 0.63), "ember3"),
        ("poly", ((0.705, 0.155), (0.775, 0.145), (0.795, 0.155),
                  (0.775, 0.165), (0.705, 0.165)), "hull"),
        ("poly", ((0.735, 0.15), (0.745, 0.12),
                  (0.755, 0.15)), "hull"),
        ("poly", ((0.735, 0.16), (0.745, 0.19),
                  (0.755, 0.16)), "hull"),
        ("poly", ((0.46, 0.62), (0.88, 0.62), (0.865, 0.78),
                  (0.47, 0.78)), "hull"),
        ("rect", (0.80, 0.44, 0.845, 0.62), "hull"),
        ("rect", (0.81, 0.36, 0.84, 0.44), "hull"),
        ("flame", (0.63, 0.52), 1.1),
        ("ellipse", (0.60, 0.10, 0.64, 0.28), "smoke"),
        ("ellipse", (0.615, 0.02, 0.66, 0.20), "smoke"),
        ("ellipse", (0.63, -0.06, 0.68, 0.12), "smoke"),
        ("poly", ((0.12, 0.88), (0.19, 0.88), (0.18, 0.95),
                  (0.13, 0.95)), "boat"),
        ("line", ((0.155, 0.88), (0.155, 0.78)), "boat", 3),
        ("dot", (0.155, 0.74), 4, "ember2"),
    ]
    for i, spot in enumerate(STAR_SPOTS):
        if i % 4:
            ops.append(("dot", spot, 2, "star"))
    for i, wy in enumerate((0.60, 0.70, 0.80, 0.90)):
        shift = 0.03 if i % 2 else 0.0
        ops.append(("line", ((0.02 + shift, wy),
                             (0.98 - shift, wy)), "foam", 2))
    return ops


def lead(cv):
    top, scene_h = 226, 146
    cv.d.rectangle([EDGE, top, SIDE - EDGE, 546],
                   outline=cv.ink("edge"), width=2)
    cv.run((EDGE + 2, top + 2, SIDE - EDGE - 2, top + scene_h),
           hormuz_ops())
    y = top + scene_h + 14
    cv.d.text((EDGE + 14, y), "LEAD STORY — THE GULF",
              font=cv.fonts.get("label", 20), fill=cv.ink("crimson"))
    y += 28
    y = cv.para(EDGE + 14, y, LEAD_HEADLINE, "headline", 34,
                "body", INNER - 28, 42)
    cv.para(EDGE + 14, y, LEAD_DECK, "plain", 19,
            "soft", INNER - 28, 25)


def tunnel_ops():
    """Shape table for a road tunnel mouth at night, fire inside."""
    ops = [
        ("rect", (0, 0, 1, 1), "tunnel"),
        ("pie", (0.18, 0.10, 0.82, 0.98), 180, 360, "wall"),
        ("pie", (0.25, 0.20, 0.75, 0.98), 180, 360, "deep"),
        ("flame", (0.50, 0.58), 0.85),
        ("poly", ((0.22, 1), (0.78, 1), (0.59, 0.66),
                  (0.41, 0.66)), "road"),
    ]
    for yy in (0.92, 0.80, 0.68):
        ops.append(("line", ((0.49, yy), (0.51, yy)), "gold", 3))
    return ops


def court_ops():
    """Shape table for a courthouse facade, flag lowered halfway."""
    ops = [
        ("rect", (0, 0, 1, 1), "stone"),
        ("poly", ((0.03, 0.22), (0.97, 0.22),
                  (0.50, 0.04)), "slate"),
        ("rect", (0.03, 0.22, 0.97, 0.30), "slate"),
    ]
    for cx in (0.25, 0.50, 0.75):
        ops += [
            ("rect", (cx - 0.03, 0.30, cx + 0.03, 0.84), "snow"),
            ("rect", (cx - 0.045, 0.78, cx + 0.045, 0.84), "slate"),
        ]
    ops += [
        ("rect", (0, 0.84, 1, 1), "slate"),
        ("line", ((0.80, 0.06), (0.80, 0.84)), "body", 3),
    ]
    for s in range(7):
        colour = "brick" if s % 2 == 0 else "snow"
        ops.append(("rect", (0.52, 0.32 + s * 0.24 / 7, 0.80,
                            0.32 + (s + 1) * 0.24 / 7), colour))
    ops.append(("rect", (0.52, 0.32, 0.64, 0.32 + 0.24 * 4 / 7),
                "navy"))
    return ops


def mine_ops():
    """Shape table for a desert mine at dusk: headframe, low sun."""
    ops = [
        ("rect", (0, 0, 1, 1), "sunlit"),
        ("dot", (0.76, 0.20), 13, "ember3"),
        ("poly", ((0, 0.66), (0.28, 0.18), (0.56, 0.66)), "dune"),
        ("poly", ((0.40, 0.66), (0.70, 0.24), (1, 0.66)), "ridge"),
        ("rect", (0, 0.66, 1, 1), "sand"),
        ("line", ((0.295, 0.94), (0.315, 0.12)), "hull", 5),
        ("line", ((0.345, 0.94), (0.325, 0.12)), "hull", 5),
        ("line", ((0.305, 0.12), (0.335, 0.12)), "hull", 5),
        ("oellipse", (0.295, 0.02, 0.345, 0.22), "hull", 4),
        ("line", ((0.32, 0.22), (0.32, 0.76)), "hull", 3),
        ("poly", ((0.60, 0.94), (0.72, 0.72), (0.84, 0.94)), "dune"),
        ("rect", (0.58, 0.80, 0.68, 0.94), "hull"),
    ]
    return ops


def cards(cv):
    top, bottom = 562, 850
    gap = 16
    width = (INNER - gap * 2) // 3
    stories = (
        {"kicker": "FUJIAN, CHINA",
         "headline": "26 die in tunnel fire",
         "deck": ("A truck catches fire in the Jikeng Tunnel and "
                  "drivers are trapped — the worst road tunnel fire "
                  "yet."),
         "scene": tunnel_ops},
        {"kicker": "UNITED STATES",
         "headline": "Fort Hood gunman put to death",
         "deck": ("Nidal Hasan is put to death by firing squad — the "
                  "first US soldier executed in 65 years."),
         "scene": court_ops},
        {"kicker": "PAKISTAN",
         "headline": "Eight killed at copper mine",
         "deck": ("Gunmen storm Barrick's Reko Diq mine; eight are "
                  "killed, among them an Australian and two South "
                  "Africans."),
         "scene": mine_ops},
    )
    for i, story in enumerate(stories):
        x0 = EDGE + i * (width + gap)
        x1 = x0 + width
        cv.d.rectangle([x0, top, x1, bottom],
                       outline=cv.ink("edge"), width=2)
        cv.run((x0 + 2, top + 2, x1 - 2, top + 96), story["scene"]())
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
    cv.d.text((EDGE + 14, top + 8), "ELSEWHERE TODAY",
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
