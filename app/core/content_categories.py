"""Config-driven content category looks shared by desktop, phone and rendering."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from .paths import CONFIG

FILE = CONFIG / "content_categories.json"
EFFECT_STYLES = {"neon", "3d", "cartoon", "flat_canva"}
_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


@lru_cache(maxsize=1)
def _load() -> tuple[dict[str, Any], ...]:
    data = json.loads(FILE.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("content_categories.json must contain a list")
    ids: set[str] = set()
    records = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("content category records must be objects")
        if not all(item.get(k) for k in ("id", "name_ar", "name_en", "top_banner_style", "sticker_theme")):
            raise ValueError("content category is missing a required field")
        if item["id"] in ids:
            raise ValueError(f"duplicate content category id: {item['id']}")
        ids.add(item["id"])
        if item.get("effect_style") not in EFFECT_STYLES:
            raise ValueError(f"unsupported sticker effect style: {item.get('effect_style')}")
        palette = item.get("palette")
        if not isinstance(palette, dict) or any(not _COLOR.fullmatch(str(palette.get(k, "")))
                                                for k in ("primary", "accent", "text", "outline")):
            raise ValueError(f"invalid color palette for content category {item['id']}")
        if not _COLOR.fullmatch(str(item.get("caption_highlight", ""))):
            raise ValueError(f"invalid caption highlight color for content category {item['id']}")
        records.append(item)
    return tuple(records)


def categories() -> list[dict[str, Any]]:
    """Return JSON-safe copies, preserving the configured order."""
    return json.loads(json.dumps(_load(), ensure_ascii=False))


def get(category_id: str | None) -> dict[str, Any] | None:
    if not category_id:
        return None
    return next((item for item in _load() if item["id"] == category_id), None)
