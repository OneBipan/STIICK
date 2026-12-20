# B2 · Colorful Hand-Drawn

Ported from [b2-colorful-handdrawn.md](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/references/b2-colorful-handdrawn.md) and the B2 drawing kit
(`drawB2Stickman`, `drawB2Heading`, `drawB2CaptionPill` in [b-code-motion-kit.mjs](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/scripts/b-code-motion-kit.mjs)), MIT.
Reference: [approved style board](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/assets/b2/approved-style-board.jpg), [9:16 reference](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/assets/b2/portrait-approved-2026-11-13.mp4).

| element | rule | STIICK value |
|---|---|---|
| paper | warm matte paper with a light grain, no grid | `#F2ECDF` + grain |
| world | warm wood tabletops / floors, props on the table | `bg.ground: "table"` or `"floor"`, wood `#CDA67C` |
| ink | uniform fine warm-black contour | `#2B2622`, line 2.4 |
| figure | minimalist round white head, dot eyes, single line body, soft floor shadow, no hands | face `dot`, shadow `soft` |
| palette | flat muted sage / terracotta / slate / mustard | `#6E8F6A` `#C0634A` `#5B6F82` `#D8A24A` |
| headings | upright hand lettering, terracotta accent, springPop | Comic Neue Bold, anim `pop` |
| captions | compact ivory paper pill, dark text | Poppins Bold, `#38382F` on `#FAF6EC`, 56 units in 9:16 (72/1280), 30.5 in 16:9 |
| camera | subtle push across each scene | +3.5% |
| acting | steady seated or standing poses, glances and object inserts; live checkmarks, stars, steam | `sit`, `hold`, icons `check` `star` `mug` |
