# The world's day in one image — Sunday 6 December 2026

[![make.fun entry](https://make.fun/badge/news-image-20261206.svg)](https://make.fun/bounty/news-image-20261206)
[![entry rank](https://make.fun/badge/news-image-20261206/4orky/news-image-20261206-v2/rank.svg)](https://make.fun/bounty/news-image-20261206)
[![entry reward](https://make.fun/badge/news-image-20261206/4orky/news-image-20261206-v2/reward.svg)](https://make.fun/bounty/news-image-20261206)

`entry.png` is one square front page, 1024 by 1024, that carries the
whole of Sunday 6 December 2026 on its own — no reader needs to open
anything else. The masthead says the day out loud. Below it, the lead
story runs the full width: a US F-16 went down near the Strait of
Hormuz and its pilot was picked up by an unmanned drone boat off
Oman, while Iran blames friendly fire, five tankers burn in the
strait and a missile aimed at Riyadh is brought down. The scene is
the strait at dusk — the burning tanker, the jet overhead, the small
rescue boat on the water.

The middle band holds three cards, one region and one field each:

- **Fujian, China** — a truck fire in the Jikeng Tunnel killed 26
  people, the deadliest road tunnel fire on record.
- **United States** — Fort Hood shooter Nidal Hasan was put to death
  by firing squad, the first US soldier executed in 65 years.
- **Pakistan** — gunmen stormed Barrick's Reko Diq copper-gold mine; eight were killed, an Australian and two South Africans among them.

A dark strip along the foot carries six shorter items: Trump naming
Mike Waltz press secretary, France halving Russian visas, the UK spy
chief's figure of 600,000 Russian troops killed, Lula's lesion
removal, Manchester United ending their winless run, and floods
swamping the displacement camps in Gaza.

Everything on the page happened, or was first reported, on
6 December 2026, and was checked against the day's wires and papers
(AP, Reuters, The Wall Street Journal, Dawn, The Straits Times,
WION and others) before the page was drawn.

## Running the entry

Run `python3 main.py` — it checks the frozen page and copies it to `/output`.

`main.py` uses only the standard library. It walks the frozen page's
PNG chunks (signature, IHDR checksum, dimensions, closing chunk,
size cap), copies it to `/output/entry.png` — or to
`$MAKEFUN_OUTPUT_DIR` when that is set — and reads the copy back to
prove the bytes arrived unchanged. Run it twice and the same bytes
come out twice.

`render.py` is the build-time script that redraws the page with
Pillow from fixed coordinates (no clock, no randomness, no network).
It is a fresh reconstruction of the same layout, kept in the
repository so the picture can be inspected and rebuilt; the frozen
`entry.png` is the graded image, and `render.py` checks its own
reconstruction against it. `candidates.md` records the eleven
layouts considered and scored before this one was picked.
