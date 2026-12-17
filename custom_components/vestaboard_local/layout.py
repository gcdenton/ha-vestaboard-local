"""Text -> Vestaboard character-code layout. Pure Python (no Home Assistant imports)."""
from __future__ import annotations

import re
import unicodedata

BOARD_SIZES = {"flagship": (6, 22), "note": (3, 15)}

CHAR_CODES: dict[str, int] = {" ": 0}
for _i, _c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    CHAR_CODES[_c] = _i + 1
for _i, _c in enumerate("1234567890"):
    CHAR_CODES[_c] = 27 + _i
CHAR_CODES.update({
    "!": 37, "@": 38, "#": 39, "$": 40, "(": 41, ")": 42, "-": 44, "+": 46,
    "&": 47, "=": 48, ";": 49, ":": 50, "'": 52, '"': 53, "%": 54, ",": 55,
    ".": 56, "/": 59, "?": 60, "°": 62,
})

COLORS = {
    "red": 63, "orange": 64, "yellow": 65, "green": 66, "blue": 67,
    "violet": 68, "purple": 68, "white": 69, "black": 70, "filled": 71,
}

_REPLACEMENTS = {
    "’": "'", "‘": "'", "“": '"', "”": '"', "—": " - ",
    "–": "-", "…": "...", "_": "-", "*": "", "[": "(", "]": ")",
    "<": "(", ">": ")", "\t": " ", "\r": "",
}
_PUA = 0xE000  # private-use chars stand in for inline color tiles, e.g. {red} or {63}
_TOKEN = re.compile(r"\{(\w+)\}")


def _is_tile(ch: str) -> bool:
    return _PUA <= ord(ch) <= _PUA + 71


def normalize(text: str) -> str:
    """Uppercase, strip accents, map punctuation, drop unsupported characters."""
    def tok(m: re.Match) -> str:
        key = m.group(1).lower()
        if key.isdigit() and 0 <= int(key) <= 71:
            return chr(_PUA + int(key))
        if key in COLORS:
            return chr(_PUA + COLORS[key])
        return ""

    text = _TOKEN.sub(tok, str(text))
    for a, b in _REPLACEMENTS.items():
        text = text.replace(a, b)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).upper()
    out = []
    for c in text:
        if c == "\n" or c in CHAR_CODES or _is_tile(c):
            out.append(c)
        elif c.isspace():
            out.append(" ")
    return "\n".join(" ".join(line.split()) for line in "".join(out).split("\n"))


def _greedy(words: list[str], width: int) -> list[str]:
    lines: list[str] = []
    cur = ""
    for w in words:
        while len(w) > width:  # hard-split very long words
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(w[:width])
            w = w[width:]
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def wrap(paragraph: str, width: int) -> list[str]:
    """Wrap, then narrow the width as far as possible without adding lines (balanced look)."""
    words = paragraph.split()
    if not words:
        return [""]
    best = _greedy(words, width)
    longest_word = max(len(w) for w in words)
    for w in range(width - 1, max(longest_word, 1) - 1, -1):
        trial = _greedy(words, w)
        if len(trial) > len(best):
            break
        best = trial
    return best


def compose_lines(text: str, by: str | None, rows: int, cols: int) -> list[str] | None:
    """Return the lines for a message (+ optional attribution), or None if it doesn't fit."""
    body: list[str] = []
    for para in normalize(text).split("\n"):
        body += wrap(para, cols)
    while body and body[0] == "":
        body.pop(0)
    while body and body[-1] == "":
        body.pop()
    attr: list[str] = []
    if by:
        a = "- " + normalize(by).replace("\n", " ").strip()
        attr = wrap(a, cols)[:1] if len(a) > cols else [a]
    need = len(body) + len(attr)
    if need > rows:
        return None
    spacer = [""] if attr and need < rows and len(body) > 1 else []
    return body + spacer + attr


def fits(text: str, by: str | None, rows: int, cols: int) -> bool:
    return compose_lines(text, by, rows, cols) is not None


def _cell(ch: str) -> int:
    return ord(ch) - _PUA if _is_tile(ch) else CHAR_CODES.get(ch, 0)


def render_lines(lines: list[str], rows: int, cols: int,
                 align: str = "center", valign: str = "middle") -> list[list[int]]:
    lines = lines[:rows]
    grid = [[0] * cols for _ in range(rows)]
    top = 0 if valign == "top" else (rows - len(lines)) // 2
    for r, line in enumerate(lines):
        line = line[:cols]
        left = 0 if align == "left" else (cols - len(line)) // 2
        for c, ch in enumerate(line):
            grid[top + r][left + c] = _cell(ch)
    return grid


def render_text(text: str, by: str | None = None, rows: int = 6, cols: int = 22,
                align: str = "center", valign: str = "middle") -> list[list[int]]:
    """Render text; if it's too long, truncate the last visible line with '...'."""
    lines = compose_lines(text, by, rows, cols)
    if lines is None:
        body: list[str] = []
        for para in normalize(text).split("\n"):
            body += wrap(para, cols)
        lines = body[:rows]
        last = lines[-1]
        lines[-1] = (last[: cols - 3].rstrip() + "...") if len(last) > cols - 3 else last + "..."
    return render_lines(lines, rows, cols, align, valign)


def grid_to_text(grid: list[list[int]]) -> str:
    """Debug/preview helper: codes back to text (color tiles shown as symbols)."""
    rev = {v: k for k, v in CHAR_CODES.items()}
    tile = {63: "R", 64: "O", 65: "Y", 66: "G", 67: "B", 68: "V", 69: "W", 70: "K", 71: "#"}
    return "\n".join("".join(tile.get(c, rev.get(c, "?")) if c else "·" for c in row) for row in grid)
