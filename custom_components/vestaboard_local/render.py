"""Draw a board grid as an SVG picture. Pure Python (no Home Assistant imports, no Pillow)."""
from __future__ import annotations

from xml.sax.saxutils import escape

from .layout import CHAR_CODES

TILE_COLORS = {
    63: "#d6382f",  # red
    64: "#f0882a",  # orange
    65: "#f4c542",  # yellow
    66: "#3f9a4d",  # green
    67: "#2f6fd1",  # blue
    68: "#7d4cb6",  # violet
    69: "#f1efe8",  # white
    70: "#0d0d0d",  # black
    71: "#f1efe8",  # filled
}
_CHARS = {code: ch for ch, code in CHAR_CODES.items() if code}

TILE_W, TILE_H, GAP, PAD = 34, 46, 5, 18


def render_svg(grid: list[list[int]], dark: bool = True) -> bytes:
    """Return an SVG of the board: flaps as rounded tiles, characters in a bold sans."""
    rows = len(grid)
    cols = len(grid[0]) if rows else 0
    width = PAD * 2 + cols * TILE_W + (cols - 1) * GAP
    height = PAD * 2 + rows * TILE_H + (rows - 1) * GAP
    frame, blank, ink = ("#151515", "#232323", "#f4f2ec") if dark else ("#e9e7e1", "#f7f6f2", "#1b1b1b")
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}">',
        f'<rect width="{width}" height="{height}" rx="10" fill="{frame}"/>',
        f'<g font-family="Helvetica, Arial, sans-serif" font-weight="700" font-size="{int(TILE_H * 0.62)}" '
        f'text-anchor="middle" fill="{ink}">',
    ]
    for r, row in enumerate(grid):
        for c, code in enumerate(row):
            x = PAD + c * (TILE_W + GAP)
            y = PAD + r * (TILE_H + GAP)
            fill = TILE_COLORS.get(code, blank)
            out.append(f'<rect x="{x}" y="{y}" width="{TILE_W}" height="{TILE_H}" rx="3" fill="{fill}"/>')
            # the split line across the middle of each flap
            out.append(f'<rect x="{x}" y="{y + TILE_H // 2}" width="{TILE_W}" height="1" fill="{frame}" opacity="0.6"/>')
            ch = _CHARS.get(code)
            if ch:
                out.append(f'<text x="{x + TILE_W / 2}" y="{y + TILE_H * 0.72:.1f}">{escape(ch)}</text>')
    out.append("</g></svg>")
    return "".join(out).encode()
