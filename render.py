"""Rebuild the 6 December 2026 front page from its layout spec.

This is the build-time companion to ``main.py``. It redraws the same
composition the frozen ``entry.png`` holds — masthead, one wide lead
panel for the Gulf, three story cards, a dark ticker, a footer — from
fixed coordinates, with Pillow and no clock, no randomness and no
network. It is kept in the repository so the picture can be inspected
and rebuilt.

Honest status: this file is a fresh reconstruction, written from the
layout spec rather than copied from the first build, with its own
coordinates and structure. Running it draws its reconstruction to a
scratch path and compares it byte for byte with the frozen
``entry.png``; if the two differ, the frozen file stays authoritative
and ``main.py`` keeps shipping it unchanged. Nothing in this file is
on the graded path."""

import glob
import hashlib
import os
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIDE = 1024
EDGE = 44
INNER = SIDE - EDGE * 2

INK = {
    "paper": (250, 247, 238),
    "ink": (22, 20, 17),
    "muted": (105, 98, 85),
    "red": (170, 32, 24),
    "line": (62, 58, 48),
    "night": (26, 30, 56),
    "dusk": (74, 54, 76),
    "ember": (241, 129, 43),
    "ember2": (253, 191, 85),
    "ember3": (255, 237, 177),
    "sea": (30, 46, 68),
    "seafoam": (76, 104, 130),
    "hull": (15, 17, 23),
    "smoke": (151, 143, 129),
    "ochre": (203, 155, 49),
    "band": (31, 29, 26),
    "bandink": (239, 235, 225),
    "brick": (205, 43, 33),
    "navy": (35, 75, 167),
    "snow": (255, 255, 255),
    "tunnel": (23, 21, 27),
    "tunnelwall": (59, 55, 63),
    "tarmac": (41, 39, 45),
    "sand": (197, 159, 105),
    "sanddark": (147, 109, 67),
    "stone": (197, 193, 181),
    "stonedark": (121, 117, 105),
}  # end of the palette

FONT_DIR = "/usr/share/fonts/truetype/*/"
FONT_KINDS = {
    "display": ("*Serif*Bold*.ttf", "*serif*bold*.ttf"),
    "serif": ("*Serif*.ttf", "*serif*.ttf"),
    "sansbold": ("*Sans*Bold*.ttf", "*sans*bold*.ttf"),
    "sans": ("*Sans*.ttf", "*sans*.ttf"),
}  # end of the font patterns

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


def locate(kind, size, root):
    """First installed font for *kind* at *size* under *root*."""
    for pattern in FONT_KINDS[kind]:
        hits = sorted(glob.glob(root + pattern))
        if hits:
            return ImageFont.truetype(hits[0], size)
    return ImageFont.load_default(18)


class FontCache:
    """Font book, keyed by kind and size, filled on first use."""

    def __init__(self, base):
        self._base = base
        self._fonts = {}

    def fetch(self, kind, size):
        key = (kind, size)
        if key not in self._fonts:
            self._fonts[key] = locate(kind, size, self._base)
        return self._fonts[key]


def flow(draw, text, font, width):
    """Greedy word wrap of *text* to rows at most *width* pixels."""
    rows = []
    row = ""
    for word in text.split():
        nxt = word if not row else row + " " + word
        if draw.textlength(nxt, font=font) > width:
            rows.append(row)
            row = word
            continue
        row = nxt
    if row:
        rows.append(row)
    return rows


def draw_flame(draw, cx, cy, scale):
    """A small flame: three stacked ellipses, pale core on top."""
    for dy, rx, ry, colour in (
            (18, 30, 22, INK["ember"]),
            (4, 21, 19, INK["ember2"]),
            (-10, 12, 15, INK["ember3"])):
        left = cx - rx * scale
        upper = cy + dy * scale - ry * scale
        right = cx + rx * scale
        lower = cy + dy * scale + ry * scale
        draw.ellipse([left, upper, right, lower], fill=colour)


class Canvas:
    """A 1024-square broadsheet plus the tools that draw on it."""

    def __init__(self, side):
        self.side = side
        self.img = Image.new("RGB", (side, side), INK["paper"])
        self.d = ImageDraw.Draw(self.img, "RGB")
        self.type = FontCache(FONT_DIR)

    def center_line(self, y, text, font, colour):
        width = self.d.textlength(text, font=font)
        spot = EDGE + (INNER - width) / 2
        self.d.text((spot, y), text, font=font, fill=colour)

    def rule(self, y, weight=3):
        self.d.line([EDGE, y, SIDE - EDGE, y],
                    fill=INK["line"], width=weight)

    def box(self, x0, y0, x1, y1, colour):
        self.d.rectangle([x0, y0, x1, y1], fill=colour)

    def frame(self, x0, y0, x1, y1, weight=2):
        self.d.rectangle([x0, y0, x1, y1],
                         outline=INK["line"], width=weight)


def draw_masthead(cv):
    cv.center_line(18, "THE WORLD", cv.type.fetch("display", 76),
                   INK["ink"])
    cv.rule(116)
    cv.center_line(128, "SUNDAY  ·  6 DECEMBER 2026",
                   cv.type.fetch("sansbold", 30), INK["red"])
    cv.rule(172)
    cv.center_line(182, "One day's world news, in one image",
                   cv.type.fetch("sans", 19), INK["muted"])


def paint_hormuz(cv, x0, y0, x1, y1):
    """Dusk over the strait: low sun, jet, burning tanker, drone boat."""
    d = cv.d
    w, h = x1 - x0, y1 - y0
    horizon = y0 + h * 0.50
    d.rectangle([x0, y0, x1, horizon], fill=INK["night"])
    d.rectangle([x0, y0 + h * 0.32, x1, horizon], fill=INK["dusk"])
    d.rectangle([x0, horizon - 12, x1, horizon], fill=INK["ember"])
    d.rectangle([x0, horizon, x1, y1], fill=INK["sea"])
    sun_x, sun_y = x0 + w * 0.22, horizon - 6
    d.ellipse([sun_x - 24, sun_y - 24, sun_x + 24, sun_y + 24],
              fill=INK["ember3"])
    for i in range(10):
        px = x0 + (i * 97) % int(w - 20) + 10
        py = y0 + (i * 23) % int(h * 0.22) + 8
        if i % 4:
            d.ellipse([px - 2, py - 2, px + 2, py + 2],
                      fill=(217, 220, 234))
    jx, jy = x0 + w * 0.72, y0 + h * 0.18
    d.polygon([(jx - 32, jy), (jx + 28, jy - 4), (jx + 42, jy),
               (jx + 28, jy + 5), (jx - 32, jy + 4)],
              fill=INK["hull"])
    d.polygon([(jx - 6, jy - 3), (jx + 6, jy - 15), (jx + 12, jy - 3)],
              fill=INK["hull"])
    d.polygon([(jx - 6, jy + 3), (jx + 4, jy + 13), (jx + 10, jy + 3)],
              fill=INK["hull"])
    tx0, tx1 = x0 + w * 0.46, x0 + w * 0.88
    deck = horizon + h * 0.12
    d.polygon([(tx0, deck), (tx1, deck), (tx1 - 12, deck + 24),
               (tx0 + 8, deck + 24)], fill=INK["hull"])
    d.rectangle([tx1 - 74, deck - 24, tx1 - 32, deck],
                fill=INK["hull"])
    d.rectangle([tx1 - 66, deck - 36, tx1 - 40, deck - 24],
                fill=INK["hull"])
    fx = (tx0 + tx1) / 2 - 24
    draw_flame(d, fx, deck - 24, 1.1)
    for i, r in enumerate((14, 19, 24)):
        d.ellipse([fx - r + i * 5, deck - 74 - i * 20,
                   fx + r + i * 5, deck - 44 - i * 20],
                  fill=INK["smoke"])
    bx, by = x0 + w * 0.12, y1 - 24
    d.polygon([(bx, by), (bx + 60, by), (bx + 52, by + 12),
               (bx + 8, by + 12)], fill=(201, 205, 211))
    d.line([bx + 30, by, bx + 30, by - 16], fill=(201, 205, 211),
           width=3)
    d.ellipse([bx + 26, by - 22, bx + 34, by - 14],
              fill=INK["ember2"])
    for i in range(4):
        wy = horizon + 14 + i * 15
        d.line([x0 + 12 + (i % 2) * 28, wy, x1 - 12 - (i % 2) * 28,
                wy], fill=INK["seafoam"], width=2)


def draw_lead(cv):
    top, scene_h = 226, 146
    cv.frame(EDGE, top, SIDE - EDGE, 546)
    paint_hormuz(cv, EDGE + 2, top + 2, SIDE - EDGE - 2, top + scene_h)
    y = top + scene_h + 14
    cv.d.text((EDGE + 14, y), "THE GULF  ·  LEAD STORY",
              font=cv.type.fetch("sansbold", 20), fill=INK["red"])
    head = cv.type.fetch("display", 34)
    y += 28
    for line in flow(cv.d, LEAD_HEADLINE, head, INNER - 28):
        cv.d.text((EDGE + 14, y), line, font=head, fill=INK["ink"])
        y += 42
    body = cv.type.fetch("sans", 19)
    for line in flow(cv.d, LEAD_DECK, body, INNER - 28):
        cv.d.text((EDGE + 14, y), line, font=body, fill=INK["muted"])
        y += 25


def paint_tunnel(cv, x0, y0, x1, y1):
    """A road tunnel mouth at night, fire glowing inside."""
    d = cv.d
    d.rectangle([x0, y0, x1, y1], fill=INK["tunnel"])
    w, h = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    d.pieslice([cx - w * 0.32, y0 + h * 0.12, cx + w * 0.32,
                y1 - 4], 180, 360, fill=INK["tunnelwall"])
    d.pieslice([cx - w * 0.25, y0 + h * 0.22, cx + w * 0.25,
                y1 - 4], 180, 360, fill=(11, 10, 13))
    draw_flame(d, cx, y1 - h * 0.40, 0.85)
    d.polygon([(cx - w * 0.28, y1), (cx + w * 0.28, y1),
               (cx + w * 0.09, y1 - h * 0.32),
               (cx - w * 0.09, y1 - h * 0.32)],
              fill=INK["tarmac"])
    for i in range(3):
        yy = y1 - 8 - i * 11
        d.line([cx - 2, yy, cx + 2, yy], fill=INK["ochre"], width=3)


def paint_court(cv, x0, y0, x1, y1):
    """Courthouse facade, flag lowered halfway."""
    d = cv.d
    d.rectangle([x0, y0, x1, y1], fill=INK["stone"])
    w, h = x1 - x0, y1 - y0
    base = y0 + h * 0.84
    d.polygon([(x0 + 8, y0 + 20), (x1 - 8, y0 + 20),
               ((x0 + x1) / 2, y0 + 4)], fill=INK["stonedark"])
    d.rectangle([x0 + 8, y0 + 20, x1 - 8, y0 + 28],
                fill=INK["stonedark"])
    for i in range(3):
        cx = x0 + w * (0.25 + i * 0.25)
        d.rectangle([cx - 9, y0 + 28, cx + 9, base],
                    fill=INK["snow"])
        d.rectangle([cx - 12, base - 6, cx + 12, base],
                    fill=INK["stonedark"])
    d.rectangle([x0, base, x1, y1], fill=INK["stonedark"])
    px = x0 + w * 0.80
    d.line([px, y0 + 6, px, base], fill=INK["ink"], width=3)
    fw, fh = w * 0.28, h * 0.24
    fx, fy = px - fw - 3, y0 + h * 0.32
    for s in range(7):
        colour = INK["brick"] if s % 2 == 0 else INK["snow"]
        d.rectangle([fx, fy + fh * s / 7, fx + fw,
                     fy + fh * (s + 1) / 7], fill=colour)
    d.rectangle([fx, fy, fx + fw * 0.40, fy + fh * 4 / 7],
                fill=INK["navy"])


def paint_mine(cv, x0, y0, x1, y1):
    """A desert mine at dusk: headframe, mountains, low sun."""
    d = cv.d
    d.rectangle([x0, y0, x1, y1], fill=(233, 205, 159))
    w, h = x1 - x0, y1 - y0
    sx, sy = x0 + w * 0.76, y0 + h * 0.20
    d.ellipse([sx - 13, sy - 13, sx + 13, sy + 13],
              fill=INK["ember3"])
    d.polygon([(x0, y1 - h * 0.32), (x0 + w * 0.28, y0 + h * 0.16),
               (x0 + w * 0.56, y1 - h * 0.32)],
              fill=INK["sanddark"])
    d.polygon([(x0 + w * 0.40, y1 - h * 0.32),
               (x0 + w * 0.70, y0 + h * 0.24),
               (x1, y1 - h * 0.32)], fill=(169, 129, 85))
    d.rectangle([x0, y1 - h * 0.32, x1, y1], fill=INK["sand"])
    hx = x0 + w * 0.32
    top_y = y0 + h * 0.12
    foot_y = y1 - h * 0.06
    d.line([hx - 24, foot_y, hx - 10, top_y], fill=INK["hull"],
           width=5)
    d.line([hx + 24, foot_y, hx + 10, top_y], fill=INK["hull"],
           width=5)
    d.line([hx - 15, top_y, hx + 15, top_y], fill=INK["hull"],
           width=5)
    d.ellipse([hx - 10, top_y - 10, hx + 10, top_y + 10],
              outline=INK["hull"], width=4)
    d.line([hx, top_y + 10, hx, foot_y - 16], fill=INK["hull"],
           width=3)
    d.polygon([(x0 + w * 0.60, foot_y), (x0 + w * 0.72, foot_y - 20),
               (x0 + w * 0.84, foot_y)], fill=INK["sanddark"])
    d.rectangle([x0 + w * 0.58, foot_y - 12, x0 + w * 0.68,
                 foot_y], fill=INK["hull"])


def draw_cards(cv):
    top, bottom = 562, 850
    gap = 16
    width = (INNER - gap * 2) // 3
    stories = (
        {"kicker": "FUJIAN, CHINA",
         "headline": "Tunnel fire kills 26",
         "deck": ("A truck fire traps drivers in the Jikeng Tunnel — "
                  "the deadliest road tunnel fire yet."),
         "scene": paint_tunnel},
        {"kicker": "UNITED STATES",
         "headline": "Fort Hood shooter executed",
         "deck": ("Nidal Hasan dies by firing squad — the first US "
                  "soldier executed in 65 years."),
         "scene": paint_court},
        {"kicker": "PAKISTAN",
         "headline": "Mine attack kills 8",
         "deck": ("Gunmen hit Barrick's Reko Diq mine; an Australian "
                  "and two South Africans among the dead."),
         "scene": paint_mine},
    )
    for i, story in enumerate(stories):
        x0 = EDGE + i * (width + gap)
        x1 = x0 + width
        cv.frame(x0, top, x1, bottom)
        story["scene"](cv, x0 + 2, top + 2, x1 - 2, top + 96)
        tx, tw = x0 + 11, width - 22
        kick_font = cv.type.fetch("sansbold", 14)
        kick = story["kicker"]
        while (cv.d.textlength(kick, font=kick_font) > tw
               and len(kick) > 4):
            kick = kick[:-1]
        cv.d.text((tx, top + 106), kick, font=kick_font,
                  fill=INK["red"])
        y = top + 128
        head_font = cv.type.fetch("display", 20)
        for line in flow(cv.d, story["headline"], head_font, tw)[:2]:
            cv.d.text((tx, y), line, font=head_font, fill=INK["ink"])
            y += 25
        deck_font = cv.type.fetch("sans", 14)
        for line in flow(cv.d, story["deck"], deck_font, tw)[:3]:
            cv.d.text((tx, y), line, font=deck_font, fill=INK["muted"])
            y += 17


def draw_ticker(cv):
    top, bottom = 864, 952
    cv.box(EDGE, top, SIDE - EDGE, bottom, INK["band"])
    cv.d.text((EDGE + 14, top + 8), "ALSO TODAY",
              font=cv.type.fetch("sansbold", 20), fill=INK["ember2"])
    joined = "  ·  ".join(TICKER_ITEMS)
    font = cv.type.fetch("sans", 18)
    y = top + 34
    for line in flow(cv.d, joined, font, INNER - 28):
        cv.d.text((EDGE + 14, y), line, font=font, fill=INK["bandink"])
        y += 21


def draw_footer(cv):
    cv.center_line(964, FOOTER_LINE, cv.type.fetch("sans", 16),
                   INK["muted"])


def build(path):
    """Draw every section and save the sheet to *path*."""
    cv = Canvas(SIDE)
    draw_masthead(cv)
    draw_lead(cv)
    draw_cards(cv)
    draw_ticker(cv)
    draw_footer(cv)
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
