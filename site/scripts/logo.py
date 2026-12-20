"""Build the livekit-any-sfu logo files in docs/assets/logo/.

The mark is a six-arm wildcard star, one arm in green: any SFU, and the one you plug in.
The wordmark is Inter at weight 600, shaped with HarfBuzz and turned into paths, so the
files need no font. Run it with:

    uv run --with fonttools --with brotli --with uharfbuzz python site/scripts/logo.py
"""

from __future__ import annotations

import io
import math
import re
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/assets/logo"
FONT = ROOT / "site/node_modules/@fontsource-variable/inter/files/inter-latin-wght-normal.woff2"

GREEN = "#2bd46e"
INK = {"light": "#0a0a0a", "dark": "#ffffff"}  # light: for light backgrounds; dark: for dark ones

# The mark on a 256 grid: arms from the centre, 84 long, 40 wide, round ends. The arm at 30
# degrees (upper right) is the green one.
ARM_LEN, ARM_W = 84, 40
ANGLES = [90, 30, -30, -90, -150, 150]
GREEN_ARM = 30


def arm(angle: float, width: float, fill: str) -> str:
    r = width / 2
    # a capsule from the centre to the arm's end, drawn upright and rotated about the centre
    return (
        f'<rect x="{128 - r:g}" y="{128 - ARM_LEN - r:g}" '
        f'width="{width:g}" height="{ARM_LEN + width:g}" '
        f'rx="{r:g}" fill="{fill}" transform="rotate({90 - angle:g} 128 128)"/>'
    )


def mark(ink: str, width: float = ARM_W) -> str:
    inked = "".join(arm(a, width, ink) for a in ANGLES if a != GREEN_ARM)
    return f'<g id="mark">{inked}{arm(GREEN_ARM, width, GREEN)}</g>'


def svg(body: str, w: int, h: int, title: str = "livekit-any-sfu") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-labelledby="title"><title id="title">{title}</title>{body}</svg>\n'
    )


def wordmark(
    text: str, size: float, x0: float, baseline: float, tracking: float
) -> list[tuple[str, str]]:
    """Paths for each glyph of ``text`` (Inter 600), as (path data, character)."""
    var = TTFont(io.BytesIO(FONT.read_bytes()))
    font = instantiateVariableFont(var, {"wght": 600})
    buf = io.BytesIO()
    font.flavor = None
    font.save(buf)
    data = buf.getvalue()
    hbfont = hb.Font(hb.Face(data))
    upem = font["head"].unitsPerEm
    b = hb.Buffer()
    b.add_str(text)
    b.guess_segment_properties()
    hb.shape(hbfont, b, {"kern": True, "liga": True})
    glyphset = font.getGlyphSet()
    names = font.getGlyphOrder()
    scale = size / upem
    out, pen_x = [], 0.0
    for info, pos in zip(b.glyph_infos, b.glyph_positions, strict=True):
        pen = SVGPathPen(glyphset)
        tx = x0 + (pen_x + pos.x_offset) * scale
        # font units are y-up; flip to SVG's y-down at the baseline
        glyphset[names[info.codepoint]].draw(TransformPen(pen, (scale, 0, 0, -scale, tx, baseline)))
        d = re.sub(
            r"-?\d+\.\d+",
            lambda m: f"{float(m.group()):.1f}".rstrip("0").rstrip("."),
            pen.getCommands(),
        )
        out.append((d, text[info.cluster]))
        pen_x += pos.x_advance + tracking * upem
    return out, x0 + pen_x * scale


def lockup(ink: str) -> tuple[str, int]:
    glyphs, end = wordmark("livekit-any-sfu", 112, 296, 170, -0.02)
    green = set(range(8, 11))  # "any"
    paths = "".join(
        f'<path fill="{GREEN if i in green else ink}" d="{d}"/>'
        for i, (d, _) in enumerate(glyphs)
        if d
    )
    w = math.ceil(end + 8)
    return f'{mark(ink)}<g id="wordmark">{paths}</g>', w


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for mode, ink in INK.items():
        (OUT / f"mark-{mode}.svg").write_text(svg(mark(ink), 256, 256))
        body, w = lockup(ink)
        (OUT / f"lockup-{mode}.svg").write_text(svg(body, w, 256))
    # Favicon: follows the browser's colour scheme; thicker arms so it holds at 16 px.
    fav = "<style>.i{fill:#0a0a0a}@media (prefers-color-scheme:dark){.i{fill:#fff}}</style>" + mark(
        "currentColor", 48
    ).replace('fill="currentColor"', 'class="i"')
    (OUT / "favicon.svg").write_text(svg(fav, 256, 256))
    # Small cut and app tile, rendered to PNG by the site's screenshot step.
    (OUT / "mark-small-light.svg").write_text(svg(mark(INK["light"], 48), 256, 256))
    (OUT / "mark-small-dark.svg").write_text(svg(mark(INK["dark"], 48), 256, 256))
    tile = (
        '<rect width="256" height="256" fill="#0a0a0a"/>'
        f'<g transform="translate(38.4 38.4) scale(.7)">{mark("#ffffff", 44)}</g>'
    )
    (OUT / "app-icon.svg").write_text(svg(tile, 256, 256))
    print("wrote", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
