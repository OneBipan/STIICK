# B1 · Minimal Line Art

Ported from the upstream B1 guide ([b1-minimal-handdrawn.md](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/references/b1-minimal-handdrawn.md), MIT).
Reference media (not copied here): [16:9 approved preview](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/assets/b1/approved-2026-10-23.mp4),
[9:16 portrait reference](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/assets/b1/portrait-approved-2026-11-13.mp4),
[character proportion and acting guide](https://github.com/doorlessai/stickman-video-director/blob/d0a258a6d01139b2671c23f39d218ad15f287da2/skills/directing-stickman-videos/assets/b1/character-acting-reference.png).

## Look (implemented in `src/styles/styles.json` → `B1`)
| element | rule | STIICK value |
|---|---|---|
| paper | near-white warm paper, not pure white or parchment | `#FDFDFC` |
| grid | extremely faint broad square grid, stops above the caption band | 50 units, `rgba(76,90,105,.036)`, 0.7 units |
| figure | slender, about 4-4.5 heads tall, single fine slightly irregular black pen line, round white head, **two curved hair tufts**, close-set vertical black oval eyes, small oval hands and feet | line 2.7, head r 27, hair `tufts` |
| expressions | push them: raised/pinched brows, clearly changing mouth; vary per beat | 16 faces |
| accents | limited warm red / yellow / green + navy, gray pen arrows | `#EC4338` `#F6C945` `#4FA866` `#2E4A7D` `#9AA0A6` |
| headings | large, short hand lettering, one accent word, marker underline, written on | Comic Neue Bold (OFL stand-in for Chalkboard), anim `write` |
| captions | one stationary centred line of upright rounded handwriting, gray, **no box, no bounce, no karaoke** | Comic Neue Regular, `#595F5A`, 50 units in 9:16 (64/1280), 26.6 in 16:9 (34/1280) |
| props | hand-drawn crayon props, sticky notes, step cards, curved arrows | `upstream:b1/*.png`, `sticky`, `arrow` |
| sound | voice clearly above music; quiet foley | music -16 LU vs voice, SFX -14 dB |

## Acting and staging
- Fixed whole-body poses that change on the word; by default no walking or constant limb animation.
- Show the problem or the result first, then explain it with visible action. Reveal each element on its word.
- One focal action per scene. When the idea changes, change the whole illustration or cut to the object.
- Arrows end exactly on their target and avoid faces and limbs.
- 9:16: native vertical composition (heading top, evidence middle, figure low), captions in the safe band.
