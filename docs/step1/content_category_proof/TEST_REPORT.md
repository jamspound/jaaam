# Content-category offline sticker render proof

**Result: PASS for the tested render path.** On 2026-12-02, FFmpeg rendered a 12-second synthetic 640×360 test clip (test pattern and audio) to 1280×720 for two content categories. Both renders included an Arabic hook and Arabic caption text (`هذا اختبار عربي واضح للترجمة`) using the existing `NotoSansArabic.ttf` caption style.

| Category | Sticker style | Sticker events | Burn-in log | Proof image |
| --- | --- | --- | --- | --- |
| Gaming | neon | 3.2 s, 7.2 s | 2 shown | [gaming.png](gaming.png) |
| Stock market | 3d | 3.2 s, 7.2 s | 2 shown | [stock_market.png](stock_market.png) |

Visual review confirmed the category sticker is visible in each render, the Arabic text is connected and reads right-to-left, and the proof frames show the category banner and caption. The two sticker events are four seconds apart. The ASS generated with category `None` was byte-identical to the pre-WIP implementation at baseline commit `64922219efda8c4286ca1286894d1f703ac8d2be`.

The caption was burned in by FFmpeg/libass with `NotoSansArabic.ttf`. Pillow RAQM was available in this sandbox; the test did not emulate a system where RAQM is absent. The tested caption path uses libass rather than Pillow text drawing, so this render check does not establish compatibility for any other Pillow-rendered Arabic text path.

This is a synthetic smoke test, not a test against a user-supplied source video or on the user's PC. Temporary ASS files and rendered videos were kept outside this proof folder; only the two proof images and this report are committed.
