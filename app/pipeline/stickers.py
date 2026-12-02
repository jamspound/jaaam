"""Offline category sticker scheduling and PNG-sequence rendering."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageOps

from ..core.paths import ROOT

FPS = 30
ASSET_ROOT = ROOT / "app" / "pipeline" / "assets" / "stickers"
DENSITY_GAP = {"low": 14.0, "medium": 9.0, "high": 5.0}
THEME_ORDER = {
    "arcade": ("controller", "burst", "star", "sparkle", "arrow", "chart", "check", "warning", "speech", "coin"),
    "market": ("chart", "coin", "arrow", "check", "star", "warning", "sparkle", "speech", "burst", "controller"),
    "workshop": ("coin", "check", "arrow", "warning", "chart", "star", "sparkle", "speech", "burst", "controller"),
    "circuit": ("chart", "controller", "arrow", "sparkle", "check", "star", "warning", "speech", "burst", "coin"),
    "guide": ("check", "warning", "arrow", "star", "sparkle", "speech", "chart", "coin", "burst", "controller"),
    "party": ("speech", "burst", "star", "sparkle", "controller", "arrow", "check", "warning", "coin", "chart"),
    "service": ("check", "speech", "arrow", "star", "sparkle", "warning", "chart", "coin", "burst", "controller"),
}


def schedule(duration: float, emphasis: list[float], density: str, theme: dict,
             blocked: list[tuple[float, float]] | None = None) -> list[dict]:
    """Use available emphasis timestamps; fall back to evenly spaced edit-time slots."""
    style = theme.get("effect_style")
    if style not in ("neon", "3d", "cartoon", "flat_canva") or duration < 5:
        return []
    min_gap = 4.0
    target_gap = max(min_gap, DENSITY_GAP.get(str(density), DENSITY_GAP["medium"]))
    blocked = blocked or []

    def free(t: float) -> bool:
        return 2.9 <= t <= duration - 1.5 and all(not (a - 0.35 <= t <= b + 0.35) for a, b in blocked)

    chosen: list[float] = []
    for t in sorted(set(round(float(x), 3) for x in emphasis if x is not None)):
        if free(t) and (not chosen or t - chosen[-1] >= max(min_gap, target_gap * 0.65)):
            chosen.append(t)
    if not chosen:
        t = max(4.0, target_gap * 0.55)
        while t <= duration - 1.5:
            if free(t) and (not chosen or t - chosen[-1] >= min_gap):
                chosen.append(t)
            t += target_gap
    names = THEME_ORDER.get(str(theme.get("sticker_theme")), THEME_ORDER["guide"])
    files = [f"{name}.png" for name in names if (ASSET_ROOT / style / f"{name}.png").is_file()]
    if not files:
        return []
    return [{"id": i, "s": t, "e": min(duration, t + 1.35), "style": style,
             "asset": files[i % len(files)], "accent": theme["palette"]["accent"],
             "outline": theme["palette"]["outline"]} for i, t in enumerate(chosen)]


def _rgb(hex_color: str) -> tuple[int, int, int]:
    value = str(hex_color).lstrip("#")
    if len(value) != 6:
        return 255, 255, 255
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _recolor(image: Image.Image, accent: str, outline: str) -> Image.Image:
    """Tint source art with the category palette while retaining highlights and shading."""
    import numpy as np

    px = np.asarray(image.convert("RGBA")).copy()
    rgb = px[..., :3].astype("float32")
    lum = rgb.mean(axis=2, keepdims=True) / 255.0
    a = np.asarray(_rgb(accent), dtype="float32")
    o = np.asarray(_rgb(outline), dtype="float32")
    shade = 0.38 + 0.62 * lum
    tinted = a.reshape(1, 1, 3) * shade
    dark = lum[..., 0] < 0.23
    tinted[dark] = o * (0.45 + 0.55 * lum[dark])
    light = lum[..., 0] > 0.91
    tinted[light] = 255.0
    px[..., :3] = tinted.clip(0, 255).astype("uint8")
    return Image.fromarray(px, "RGBA")


def render_frames(event: dict, w: int, h: int, dur: float, out_dir: Path) -> int:
    """Scale a transparent sticker into a quick pop/fade sequence for the existing FFmpeg overlay path."""
    source = ASSET_ROOT / str(event.get("style", "")) / str(event.get("asset", ""))
    if not source.is_file() or w < 24 or h < 24 or dur <= 0:
        return 0
    try:
        with Image.open(source) as opened:
            if opened.format != "PNG" or "A" not in opened.getbands():
                return 0
            art = _recolor(opened.convert("RGBA"), event.get("accent", "#FFFFFF"),
                           event.get("outline", "#FFFFFF"))
    except (OSError, ValueError):
        return 0
    art = ImageOps.contain(art, (w, h), Image.Resampling.LANCZOS)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("f_*.png"):
        old.unlink()
    n = max(1, int(math.ceil(dur * FPS)))
    for i in range(n):
        t = i / FPS
        pop = min(1.0, t / 0.24)
        scale = 0.72 + 0.28 * (1.0 + (1.8 * (pop - 1) ** 3 + 0.8 * (pop - 1) ** 2))
        scale = max(0.68, min(1.12, scale))
        fade = min(1.0, max(0.0, (dur - t) / 0.18))
        size = (max(1, round(art.width * scale)), max(1, round(art.height * scale)))
        frame = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        scaled = art.resize(size, Image.Resampling.LANCZOS)
        if fade < 1:
            alpha = scaled.getchannel("A").point(lambda p: int(p * fade))
            scaled.putalpha(alpha)
        frame.alpha_composite(scaled, ((w - size[0]) // 2, (h - size[1]) // 2))
        frame.save(out_dir / f"f_{i:04d}.png", compress_level=1)
    return n
