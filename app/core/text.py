"""Small Arabic-aware text helpers shared by the Pillow renderers."""
from __future__ import annotations

import logging
from pathlib import Path

from PIL import ImageFont, features

from .paths import BUNDLED_FONTS, FONTS

ARABIC_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
                 (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))
HAS_RAQM = features.check_feature("raqm")
_RESHAPING_IMPORT_WARNED = False


def has_arabic(text: str) -> bool:
    return any(any(a <= ord(ch) <= b for a, b in ARABIC_RANGES) for ch in str(text or ""))


def truncate_text(text: str, limit: int) -> str:
    """Cap Latin text as before; never split Arabic inside a word."""
    text = str(text or "")
    if limit <= 0 or len(text) <= limit:
        return text
    if not has_arabic(text):
        return text[:limit]
    kept: list[str] = []
    for word in text.split():
        candidate = " ".join((*kept, word))
        if len(candidate) > limit:
            break
        kept.append(word)
    return " ".join(kept) if kept else text.split()[0] if text.split() else text


def pil_text_kwargs(text: str) -> dict:
    return {"direction": "rtl", "language": "ar"} if HAS_RAQM and has_arabic(text) else {}


def pil_text_value(text: str) -> str:
    global _RESHAPING_IMPORT_WARNED
    if not HAS_RAQM and has_arabic(text):
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
            return get_display(arabic_reshaper.reshape(text))
        except ImportError:
            if not _RESHAPING_IMPORT_WARNED:
                logging.getLogger(__name__).warning(
                    "Arabic reshaping is unavailable because arabic_reshaper or bidi could not be imported; "
                    "rendering Arabic without RAQM may show disconnected letters."
                )
                _RESHAPING_IMPORT_WARNED = True
    return str(text)


def draw_text(draw, xy, text: str, **kwargs):
    return draw.text(xy, pil_text_value(text), **pil_text_kwargs(text), **kwargs)


def pil_font(default_file: str | Path, size: int, text: str = "") -> ImageFont.FreeTypeFont:
    """Load the requested font, substituting the bundled Arabic sans face where needed."""
    path = Path(default_file)
    if has_arabic(text):
        for candidate in (BUNDLED_FONTS / "NotoSansArabic.ttf", FONTS / "NotoSansArabic.ttf",
                          BUNDLED_FONTS / "ArefRuqaa-Bold.ttf"):
            if candidate.is_file():
                path = candidate
                break
    if HAS_RAQM and has_arabic(text):
        return ImageFont.truetype(str(path), max(8, int(size)), layout_engine=ImageFont.Layout.RAQM)
    return ImageFont.truetype(str(path), max(8, int(size)))


def text_width(font: ImageFont.FreeTypeFont, text: str) -> float:
    return float(font.getlength(pil_text_value(text), **pil_text_kwargs(text)))
