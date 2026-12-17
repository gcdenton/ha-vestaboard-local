"""Bundled content: valid JSON, fits the board, no duplicates."""
import glob
import json
import os

from custom_components.vestaboard_local.layout import fits
from custom_components.vestaboard_local.library import Library, item_id

LIB = os.path.join(os.path.dirname(os.path.dirname(__file__)), "custom_components", "vestaboard_local", "library")


def test_bundled_library_fits_and_is_unique(tmp_path):
    ids = set()
    for path in glob.glob(os.path.join(LIB, "*.json")):
        data = json.load(open(path, encoding="utf-8"))
        assert data["category"] and data["name"]
        for it in data["items"]:
            assert fits(it["text"], it.get("by"), 6, 22), it
            assert item_id(it["text"]) not in ids, it
            ids.add(item_id(it["text"]))
    lib = Library(LIB, str(tmp_path / "user"), str(tmp_path / "history.json"))
    lib.load()
    assert sum(lib.counts().values()) == len(ids) >= 400
