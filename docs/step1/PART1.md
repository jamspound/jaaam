# Part 1 — Arabic pop-up rendering evidence

Rendered through the application's `render_final()` path over a dark, six-second synthetic clip with 1920×1080/30 fps video and a sine-wave audio track. Each output retained audio and was probed at 6.0 seconds. The Arabic frames were visually checked for joined glyphs, right-to-left order, readable color contrast, padding, and clipping.

| Theme | Landscape CTA | Landscape Callout | Landscape Hook | Landscape Card | Portrait CTA | Portrait Callout | Portrait Hook | Portrait Card |
|---|---|---|---|---|---|---|---|---|
| Black on pale yellow | [PNG](cta_black_yellow_landscape.png) | [PNG](callout_black_yellow_landscape.png) | [PNG](hook_black_yellow_landscape.png) | [PNG](card_black_yellow_landscape.png) | [PNG](cta_black_yellow_portrait.png) | [PNG](callout_black_yellow_portrait.png) | [PNG](hook_black_yellow_portrait.png) | [PNG](card_black_yellow_portrait.png) |
| Maroon on pale yellow | [PNG](cta_maroon_yellow_landscape.png) | [PNG](callout_maroon_yellow_landscape.png) | [PNG](hook_maroon_yellow_landscape.png) | [PNG](card_maroon_yellow_landscape.png) | [PNG](cta_maroon_yellow_portrait.png) | [PNG](callout_maroon_yellow_portrait.png) | [PNG](hook_maroon_yellow_portrait.png) | [PNG](card_maroon_yellow_portrait.png) |
| Dark red on pale yellow | [PNG](cta_red_yellow_landscape.png) | [PNG](callout_red_yellow_landscape.png) | [PNG](hook_red_yellow_landscape.png) | [PNG](card_red_yellow_landscape.png) | [PNG](cta_red_yellow_portrait.png) | [PNG](callout_red_yellow_portrait.png) | [PNG](hook_red_yellow_portrait.png) | [PNG](card_red_yellow_portrait.png) |

English control: [SUBSCRIBE rendered with Anton](subscribe_anton.png). libass family resolution: [fontselect log](part1_libass_fontselect.txt), which shows `Anton -> Anton-Regular` and `Aref Ruqaa -> ArefRuqaa-Bold`. Per-output dimensions, frame rate, duration, and audio presence: [ffprobe summary](part1_render_probe.json).

Original Part 0 baseline references: [0.5 s](baseline_v0_t0_5.png), [3.0 s](baseline_v0_t3_0.png), [9.5 s](baseline_v0_t9_5.png), [ffprobe](baseline_v0_ffprobe.json), and [frame SHA-256 values](baseline_v0_frame_sha256.txt).
