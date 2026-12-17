"""Content library: JSON files of quotes, with no-repeat picking. Pure Python, blocking I/O
(Home Assistant calls these from an executor thread).

Two folders are read:
  * the bundled library that ships with the integration (replaced on every update), and
  * the user's own folder in /config (never touched by updates). Anything added through
    the add_to_library action or by Claude is written there as generated_<category>.json.
Items are de-duplicated across both folders.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
from dataclasses import dataclass

from .layout import fits, normalize


@dataclass
class Item:
    id: str
    category: str
    text: str
    by: str | None
    source: str


def item_id(text: str) -> str:
    return hashlib.sha1(normalize(text).encode()).hexdigest()[:12]


_BULLET = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+")


def parse_lines(raw: str) -> list[tuple[str, str | None]]:
    """Parse 'text | attribution' lines (bullets, numbering, wrapping quotes are stripped)."""
    out = []
    for line in str(raw).splitlines():
        line = _BULLET.sub("", line).strip()
        if not line:
            continue
        text, _, by = line.partition("|")
        text = text.strip().strip('"').strip("\u201c\u201d").strip()
        by = by.strip() or None
        if text:
            out.append((text.replace("\\n", "\n"), by))
    return out


class Library:
    def __init__(self, bundled_dir: str | None, user_dir: str, history_file: str,
                 history_size: int = 300):
        self.bundled_dir = bundled_dir
        self.dir = user_dir
        self.history_file = history_file
        self.history_size = history_size
        self.items: dict[str, list[Item]] = {}
        self.names: dict[str, str] = {}
        self.history: list[str] = []

    # ---------- loading ----------
    def _files(self) -> list[str]:
        files = []
        for d in (self.bundled_dir, self.dir):
            if d and os.path.isdir(d):
                files += [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".json")]
        return files

    def load(self) -> None:
        os.makedirs(self.dir, exist_ok=True)
        self.items, self.names, seen = {}, {}, set()
        for path in self._files():
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                cat = data["category"]
            except (OSError, ValueError, KeyError):
                continue  # skip broken files rather than failing the whole library
            if data.get("name"):
                self.names.setdefault(cat, data["name"])
            for raw in data.get("items", []):
                if not raw.get("text"):
                    continue
                iid = item_id(raw["text"])
                if iid in seen:
                    continue
                seen.add(iid)
                self.items.setdefault(cat, []).append(
                    Item(iid, cat, raw["text"], raw.get("by"),
                         raw.get("source", os.path.basename(path))))
        for cat in self.items:
            self.names.setdefault(cat, cat.replace("_", " ").title())
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, encoding="utf-8") as f:
                    self.history = json.load(f)[-self.history_size:]
            except (OSError, ValueError):
                self.history = []

    def save_history(self) -> None:
        os.makedirs(os.path.dirname(self.history_file) or ".", exist_ok=True)
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump(self.history[-self.history_size:], f)

    def counts(self) -> dict[str, int]:
        return {c: len(v) for c, v in sorted(self.items.items())}

    # ---------- picking ----------
    def pick(self, categories: list[str], rng: random.Random | None = None) -> Item | None:
        rng = rng or random.Random()
        cats = [c for c in categories if self.items.get(c)]
        if not cats:
            return None
        cat = rng.choice(cats)  # categories weighted equally, regardless of size
        pool = self.items[cat]
        recent = set(self.history)
        fresh = [i for i in pool if i.id not in recent]
        if not fresh:  # everything in this category shown recently: forget its history
            ids = {i.id for i in pool}
            self.history = [h for h in self.history if h not in ids]
            fresh = pool
        item = rng.choice(fresh)
        self.history.append(item.id)
        self.history = self.history[-self.history_size:]
        return item

    # ---------- adding ----------
    def add(self, category: str, entries: list[tuple[str, str | None]], source: str,
            rows: int, cols: int) -> dict:
        existing = {i.id for items in self.items.values() for i in items}
        added, rejected = [], []
        for text, by in entries:
            iid = item_id(text)
            if iid in existing:
                rejected.append({"text": text, "reason": "duplicate"})
            elif not fits(text, by, rows, cols):
                rejected.append({"text": text, "reason": "too long for board"})
            else:
                existing.add(iid)
                added.append({"text": text, "by": by, "source": source} if by
                             else {"text": text, "source": source})
        if added:
            os.makedirs(self.dir, exist_ok=True)
            path = os.path.join(self.dir, f"generated_{category}.json")
            data = {"category": category, "items": []}
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
            data["items"].extend(added)
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1, ensure_ascii=False)
            os.replace(tmp, path)
            for a in added:
                self.items.setdefault(category, []).append(
                    Item(item_id(a["text"]), category, a["text"], a.get("by"), source))
            self.names.setdefault(category, category.replace("_", " ").title())
        return {"added": len(added), "rejected": rejected}
