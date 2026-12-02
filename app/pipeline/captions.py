"""Animated word-by-word captions + pop-up callouts as an ASS subtitle file (burned in by FFmpeg/libass)."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from PIL import ImageFont

from ..core.paths import font_path
from ..core.text import has_arabic, truncate_text
from .cuts import norm


@dataclass
class Style:
    font_file: str
    upper: bool
    size_landscape: float      # fraction of width
    size_portrait: float
    primary: str               # ASS &HAABBGGRR
    highlight: str
    keyword: str
    outline: float
    shadow: float
    border_style: int          # 1 outline, 3 opaque box
    back: str
    max_words_land: int
    max_words_port: int
    word_highlight: bool = True
    pop: bool = True
    outline_col: str = "&H00000000"  # outline colour, or the BOX colour when border_style == 3
    animate: bool = True


STYLES = {
    "bold_pop": Style("Anton-Regular.ttf", True, 0.05, 0.095, "&H00FFFFFF", "&H0000E5FF", "&H0066FF66", 5, 0, 1,
                      "&H00000000", 4, 3),
    "clean": Style("Poppins-Bold.ttf", False, 0.036, 0.062, "&H00FFFFFF", "&H00FFD27A", "&H0000E5FF", 9, 0, 3,
                   "&H00000000", 6, 4, True, False, "&H60000000"),
    "minimal": Style("Poppins-SemiBold.ttf", False, 0.032, 0.055, "&H00FFFFFF", "&H00FFFFFF", "&H00FFFFFF", 2.5, 1.5,
                     1, "&H80000000", 8, 5, False, False),
    "cinema": Style("NotoSansArabic.ttf", False, 0.042, 0.062, "&H00FFFFFF", "&H00FFFFFF", "&H00FFFFFF", 1.2, 1.3,
                    1, "&H80000000", 48, 48, False, False, "&H00000000", False),
}
CALLOUT_FONT = "Anton-Regular.ttf"
POPUP_THEMES = {
    "black_yellow": "&H00111111",
    "maroon_yellow": "&H00240F6D",
    "red_yellow": "&H0000008B",
}
POPUP_BOX = "&H00A8F2FF"  # #FFF2A8 in ASS's BBGGRR order


def _ass_color(value: str, alpha: int = 0) -> str:
    raw = str(value or "").strip().lstrip("#")
    if len(raw) != 6 or any(c not in "0123456789abcdefABCDEF" for c in raw):
        raw = "FFFFFF"
    r, g, b = (int(raw[i:i + 2], 16) for i in (0, 2, 4))
    return f"&H{max(0, min(255, int(alpha))):02X}{b:02X}{g:02X}{r:02X}"


def _popup_text(text: str, limit: int, uppercase: bool = True, wrap_latin: bool = False) -> tuple[str, bool]:
    raw = str(text or "")
    rtl = has_arabic(raw)
    if not rtl:
        raw = raw.upper() if uppercase else raw
        if wrap_latin and len(raw) > 32:
            words = raw.split()
            if len(words) > 1:
                split = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) -
                                                                    len(" ".join(words[i:]))))
                return r"\N".join(esc(" ".join(line)) for line in (words[:split], words[split:])), False
        return esc(raw)[:limit], False
    words = truncate_text(raw, limit).split()
    try:
        font = ImageFont.truetype(str(font_path("ArefRuqaa-Bold.ttf")), 64)
        measure = font.getlength
    except Exception:
        measure = len
    lines: list[str] = []
    current = ""
    for word in words:
        if current and len(current) + len(word) + 1 > 24:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    if len(lines) > 1 and len(words) >= 4:
        # Balance by measured width and require at least two words per line.
        choices = range(2, len(words) - 1)
        split = min(choices, key=lambda i: abs(measure(" ".join(words[:i])) - measure(" ".join(words[i:]))))
        lines = [" ".join(words[:split]), " ".join(words[split:])]
    elif len(lines) > 2:
        split = (len(words) + 1) // 2
        lines = [" ".join(words[:split]), " ".join(words[split:])]
    return r"\N".join(esc(line) for line in lines), True


def _popup_metrics(text: str, font_size: int) -> tuple[int, int]:
    raw_lines = [line for line in text.split(r"\N") if line]
    try:
        font = ImageFont.truetype(str(font_path("ArefRuqaa-Bold.ttf")), max(8, int(font_size)))
        width = max((font.getlength(line) for line in raw_lines), default=font_size)
        ascent, descent = font.getmetrics()
        height = max(font_size, ascent + descent) * max(1, len(raw_lines))
    except Exception:
        width, height = max(font_size, len(text) * font_size * .55), font_size * max(1, len(raw_lines))
    pad = max(14, int(font_size * 0.24))
    return int(width + pad * 2), int(height + pad * 2)


def _wrap_popup_line(text: str, font_size: int, max_width: int) -> str:
    if _popup_metrics(text, font_size)[0] <= max_width:
        return text
    words = text.split()
    if len(words) < 2:
        return text
    splits = range(1, len(words))
    split = min(splits, key=lambda i: max(
        _popup_metrics(" ".join(words[:i]), font_size)[0],
        _popup_metrics(" ".join(words[i:]), font_size)[0],
    ))
    return r"\N".join((" ".join(words[:split]), " ".join(words[split:])))


def _popup_anchor(text: str, font_size: int, align: int, x: int, y: int) -> str:
    """Place the Arabic text block at the measured box centre using ASS alignment 5."""
    _, hh = _popup_metrics(text, font_size)
    cy = y + hh / 2 if align == 8 else (y - hh / 2 if align == 2 else y)
    return f"\\an5\\pos({int(x)},{int(cy)})\\fsp0"


def _popup_box(text: str, font_size: int, align: int, x: int, y: int) -> str:
    """Draw one clean rectangle below an Arabic popup instead of per-glyph boxes."""
    ww, hh = _popup_metrics(text, font_size)
    ox = int(x - ww / 2)
    oy = int(y if align == 8 else (y - hh if align == 2 else y - hh / 2))
    path = f"m {ox} {oy} l {ox + ww} {oy} l {ox + ww} {oy + hh} l {ox} {oy + hh}"
    # Drawing coordinates are absolute; using negative coordinates with \pos makes
    # libass apply alignment twice and produces the old top-left/jagged artifact.
    return f"{{\\an7\\p1}}{path}{{\\p0}}"


def font_family(file: str) -> tuple[str, bool]:
    p = font_path(file)
    try:
        fam, sty = ImageFont.truetype(str(p), 20).getname()
        return fam, "bold" in sty.lower()
    except Exception:
        return "Arial", True


def ts(t: float) -> str:
    t = max(0.0, t)
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def esc(text: str) -> str:
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def chunk_words(words: list[dict], max_words: int, max_chars: int) -> list[list[dict]]:
    chunks, cur = [], []
    for i, w in enumerate(words):
        if cur:
            gap = w["s"] - cur[-1]["e"]
            text_len = sum(len(x["w"]) + 1 for x in cur) + len(w["w"])
            if len(cur) >= max_words or text_len > max_chars or gap > 0.35 or cur[-1]["w"][-1:] in ".?!,;:،؛؟۔":
                chunks.append(cur)
                cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    return chunks


def build_ass(words: list[dict], callouts: list[dict], W: int, H: int, style_name: str = "cinema",
              keywords: list[str] | None = None, hook: str | tuple[str, str] = "", hook_custom: bool = False,
              show_captions: bool = True,
              cta: str = "", duration: float = 0.0, cards: list[dict] | None = None,
              regions: list[tuple[float, float, int]] | None = None,
              popup_theme: str = "black_yellow", content_theme: dict | None = None) -> str:
    """words/callouts already in OUTPUT time: words [{w,s,e}], callouts [{s,e,text}].
    regions: split-screen moments (start, end, centre x) - captions move under the panel there."""
    st = STYLES.get(style_name, STYLES["bold_pop"])
    palette = (content_theme or {}).get("palette", {})
    if content_theme:
        st = replace(st, primary=_ass_color(palette.get("text", "#FFFFFF")),
                     highlight=_ass_color(content_theme.get("caption_highlight", "#FFFFFF")),
                     keyword=_ass_color(palette.get("accent", "#FFFFFF")),
                     outline_col=_ass_color(palette.get("primary", "#000000")),
                     word_highlight=style_name != "cinema",
                     pop=st.pop if style_name != "cinema" else False)
    portrait = H > W
    fam, bold = font_family(st.font_file)
    cfam, _ = font_family(CALLOUT_FONT)
    afam, _ = font_family("ArefRuqaa-Bold.ttf")
    popup_color = (_ass_color(palette.get("text", "#FFFFFF")) if content_theme else
                   POPUP_THEMES.get(popup_theme, POPUP_THEMES["black_yellow"]))
    popup_box_color = (_ass_color(palette.get("primary", "#A8F2FF"), 0x18) if content_theme else POPUP_BOX)
    hook_text_color = _ass_color(palette.get("text", "#000000")) if content_theme else "&H00000000"
    hook_outline_color = _ass_color(palette.get("accent", "#E5FF00")) if content_theme else "&H0000E5FF"
    hook_back_color = _ass_color(palette.get("primary", "#000000"), 0x18) if content_theme else "&H00000000"
    hook_ar_outline_color = hook_outline_color if content_theme else "&H00000000"
    size = int(W * (st.size_portrait if portrait else st.size_landscape))
    margin_v = (int(H * (0.08 if portrait else 0.075)) if style_name == "cinema"
                else int(H * (0.27 if portrait else 0.075)))
    call_size = int(W * (0.095 if portrait else 0.058))
    hook_ar_outline = max(2, int(call_size * 0.055)) if content_theme else 0
    call_margin = int(H * (0.17 if portrait else 0.07))
    outline = st.outline * W / 1080 * (1.0 if portrait else 0.75)
    kw = set() if style_name == "cinema" else {norm(k) for k in (keywords or []) if k}

    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{fam},{size},{st.primary},&H000000FF,{st.outline_col},{st.back},{-1 if bold else 0},0,0,0,100,100,0,0,{st.border_style},{outline:.1f},{st.shadow},2,{int(W * 0.08)},{int(W * 0.08)},{margin_v},1
Style: Callout,{cfam},{call_size},&H00FFFFFF,&H000000FF,&H00242DFF,&H00000000,0,0,0,0,100,100,1,0,3,{max(6, int(call_size * 0.18))},0,8,40,40,{call_margin},1
Style: CTA,{cfam},{int(call_size * 0.95)},&H00000000,&H000000FF,&H0000E5FF,&H00000000,0,0,0,0,100,100,1,0,3,{max(8, int(call_size * 0.25))},0,2,40,40,{int(H * (0.42 if portrait else 0.30))},1
Style: Card,{cfam},{int(W * (0.14 if portrait else 0.11))},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,0,0,0,0,100,100,2,0,1,{max(4, int(W * 0.006))},{max(4, int(W * 0.006))},5,{int(W * 0.08)},{int(W * 0.08)},0,1
Style: Hook,{cfam},{int(call_size * 0.9)},{hook_text_color},&H000000FF,{hook_outline_color},{hook_back_color},0,0,0,0,100,100,1,0,3,{max(6, int(call_size * 0.2))},0,8,40,40,{call_margin},1
    Style: PopupBox,Arial,1,{popup_box_color},&H00000000,{popup_box_color},&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
    Style: CalloutAR,{afam},{call_size},{popup_color},{popup_color},&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,8,{int(W * 0.035)},{int(W * 0.035)},{call_margin},1
    Style: CTAAR,{afam},{int(call_size * 0.95)},{popup_color},{popup_color},&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,2,{int(W * 0.035)},{int(W * 0.035)},{int(H * (0.42 if portrait else 0.30))},1
    Style: CardAR,{afam},{int(W * (0.14 if portrait else 0.11))},{popup_color},{popup_color},&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,{int(W * 0.035)},{int(W * 0.035)},0,1
    Style: HookAR,{afam},{int(call_size * 0.9)},{popup_color},{popup_color},{hook_ar_outline_color},&H00000000,-1,0,0,0,100,100,0,0,1,{hook_ar_outline},0,8,{int(W * 0.035)},{int(W * 0.035)},{call_margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev: list[str] = []
    if show_captions and words:
        max_words = st.max_words_port if portrait else st.max_words_land
        max_chars = (2 * (26 if portrait else 42) if style_name == "cinema"
                     else (18 if portrait else 34))
        chunks = chunk_words(words, max_words, max_chars)
        for ci, ch in enumerate(chunks):
            c_start = ch[0]["s"]
            nxt = chunks[ci + 1][0]["s"] if ci + 1 < len(chunks) else ch[-1]["e"] + 0.6
            c_end = min(ch[-1]["e"] + 0.3, nxt)
            if c_end <= c_start:
                continue
            texts = [esc(w["w"].upper() if st.upper else w["w"]) for w in ch]
            rx = next((x for rs, re_, x in regions or [] if rs - 0.05 <= c_start < re_), None)
            where = (f"{{\\an2\\pos({rx},{H - margin_v})\\fs{int(size * 0.8)}}}"
                     if rx is not None and style_name != "cinema" else "")
            if not st.word_highlight:
                body = " ".join(_kw(t, w, kw, st) for t, w in zip(texts, ch))
                if style_name == "cinema":
                    body = _wrap_phrase(" ".join(texts), 26 if portrait else 42)
                motion = "" if style_name == "cinema" else _pop(st)
                ev.append(f"Dialogue: 0,{ts(c_start)},{ts(c_end)},Cap,,0,0,0,,{where}{motion}{body}")
                continue
            for i, w in enumerate(ch):
                s = c_start if i == 0 else w["s"]
                e = ch[i + 1]["s"] if i + 1 < len(ch) else c_end
                if e <= s:
                    continue
                parts = []
                for j, (t, ww) in enumerate(zip(texts, ch)):
                    if j == i and not st.pop:
                        parts.append(f"{{\\c{st.highlight}}}{t}{{\\c{st.primary}}}")
                    elif j == i:  # the spoken word pops: overshoot then settle (bounce)
                        parts.append(f"{{\\c{st.highlight}\\fscx128\\fscy128\\t(0,110,\\fscx110\\fscy110)}}{t}"
                                     f"{{\\c{st.primary}\\fscx100\\fscy100}}")
                    else:
                        parts.append(_kw(t, ww, kw, st))
                lead = "{\\fad(60,0)}" if i == 0 else ""
                ev.append(f"Dialogue: 0,{ts(s)},{ts(e)},Cap,,0,0,0,,{where}{lead}{' '.join(parts)}")
    for c in callouts:
        txt, rtl = _popup_text(c["text"], 40)
        anchor = _popup_anchor(txt, call_size, 8, W // 2, call_margin) if rtl else ""
        if rtl:
            ev.append(f"Dialogue: 0,{ts(c['s'])},{ts(c['e'])},PopupBox,,0,0,0,,{_popup_box(txt, call_size, 8, W // 2, call_margin)}")
        ev.append(f"Dialogue: 1,{ts(c['s'])},{ts(c['e'])},{'CalloutAR' if rtl else 'Callout'},,0,0,0,,"
                  f"{{{anchor}\\fscx30\\fscy30\\frz-3\\t(0,140,\\fscx112\\fscy112)\\t(140,230,\\fscx100\\fscy100)\\fad(0,180)}}{txt}")
    if hook and (not isinstance(hook, tuple) or any(hook)):
        if isinstance(hook, tuple):
            hook_ar, _ = _popup_text(hook[0], 48)
            hook_en, _ = _popup_text(hook[1], 48)
            hook_en = _wrap_popup_line(hook_en, int(call_size * .9), W - int(W * .08)) if hook_en else ""
            hook_text = r"\N".join(part for part in (hook_ar, hook_en) if part)
            hook_rtl = bool(hook_text)
        elif hook_custom:
            hook_text, hook_rtl = _popup_text(hook, max(48, len(hook)), uppercase=False, wrap_latin=True)
        else:
            hook_text, hook_rtl = _popup_text(hook, 48)
        anchor = _popup_anchor(hook_text, int(call_size * .9), 8, W // 2, call_margin) if hook_rtl else ""
        if hook_rtl:
            ev.append(f"Dialogue: 0,{ts(0)},{ts(2.6)},PopupBox,,0,0,0,,{_popup_box(hook_text, int(call_size * .9), 8, W // 2, call_margin)}")
        banner_effect = ""
        if content_theme:
            banner_effect = {
                "neon": r"\blur1.2\bord7",
                "ticker": r"\fscx94\bord14",
                "ribbon": r"\frz-1\bord12",
                "tech": r"\bord8\shad2",
                "marker": r"\bord12\blur.4",
                "bounce": r"\fscx108\frz2\bord12",
                "clean": r"\bord9\shad2",
            }.get(str(content_theme.get("top_banner_style", "")), "")
        ev.append(f"Dialogue: 2,{ts(0)},{ts(2.6)},{'HookAR' if hook_rtl else 'Hook'},,0,0,0,,"
                  f"{{{anchor}{banner_effect}\\fscx40\\fscy40\\t(0,160,\\fscx105\\fscy105)\\t(160,260,\\fscx100\\fscy100)\\fad(0,200)}}"
                  f"{hook_text}")
    for c in cards or []:
        st_ms = int((c["e"] - c["s"]) * 1000)
        where = f"\\pos({c['pos'][0]},{c['pos'][1]})\\fs{c['size']}" if c.get("pos") else ""
        card_text, card_rtl = _popup_text(c["text"], 32)
        cx, cy = c.get("pos", (W // 2, H // 2))
        anchor = _popup_anchor(card_text, int(c['size']), 5, int(cx), int(cy)) if card_rtl else ""
        if card_rtl:
            ev.append(f"Dialogue: 0,{ts(c['s'] + .12)},{ts(c['e'] - .05)},PopupBox,,0,0,0,,{_popup_box(card_text, int(c['size']), 5, int(cx), int(cy))}")
        ev.append(f"Dialogue: 4,{ts(c['s'] + 0.12)},{ts(c['e'] - 0.05)},{'CardAR' if card_rtl else 'Card'},,0,0,0,,"
                  f"{{{where}{anchor}\\fscx40\\fscy40\\t(0,170,\\fscx108\\fscy108)\\t(170,280,\\fscx100\\fscy100)"
                  f"\\t(280,{max(300, st_ms)},\\fscx106\\fscy106)\\fad(0,120)}}{card_text}")
    if cta and duration > 4:
        t0 = max(0.0, duration - 2.4)
        cta_text, cta_rtl = _popup_text(cta, 40)
        if cta_rtl:
            cta_size = int(call_size * .95)
            cta_y = H - int(H * (0.42 if portrait else 0.30))
            ev.append(f"Dialogue: 0,{ts(t0)},{ts(duration)},PopupBox,,0,0,0,,{_popup_box(cta_text, cta_size, 2, W // 2, cta_y)}")
        anchor = _popup_anchor(cta_text, int(call_size * .95), 2, W // 2, cta_y) if cta_rtl else ""
        ev.append(f"Dialogue: 3,{ts(t0)},{ts(duration)},{'CTAAR' if cta_rtl else 'CTA'},,0,0,0,,"
                  f"{{{anchor}\\fscx20\\fscy20\\t(0,180,\\fscx112\\fscy112)\\t(180,300,\\fscx100\\fscy100)"
                  f"\\t(900,1100,\\frz-4)\\t(1100,1300,\\frz4)\\t(1300,1450,\\frz0)}}{cta_text}")
    return head + "\n".join(ev) + "\n"


def _kw(text: str, w: dict, kw: set[str], st: Style) -> str:
    if kw and norm(w["w"]) in kw:
        return f"{{\\c{st.keyword}}}{text}{{\\c{st.primary}}}"
    return text


def _wrap_phrase(text: str, limit: int) -> str:
    """Wrap a phrase into at most two balanced lines, keeping words intact."""
    words = text.split()
    if not words:
        return ""
    if len(" ".join(words)) <= limit or len(words) == 1:
        return " ".join(words)
    split = min(range(1, len(words)), key=lambda i: (
        max(len(" ".join(words[:i])), len(" ".join(words[i:]))),
        abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))),
    ))
    return r"\N".join((" ".join(words[:split]), " ".join(words[split:])))


def _pop(st: Style) -> str:
    if not st.animate:
        return ""
    return "{\\fscx80\\fscy80\\t(0,90,\\fscx100\\fscy100)}" if st.pop else "{\\fad(60,0)}"


def write(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8-sig")
    return path
