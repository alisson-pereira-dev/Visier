---
name: craft-captions
description: Readable, correct captions in Visier - presets, line length and breaking, reading speed and timing limits, highlight styles, placement in safe areas, spelling with the channel glossary, and SRT/VTT delivery. Load when adding, styling or reviewing captions.
---

# Captions

Most social video is watched without sound, so captions carry the message. They must be readable first, stylish second.

<!-- rules:start -->
## Rules you own

<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->

Areas: captions. `visier rules show <ID>` gives the numbers and the source.

| ID | Rule | Check | Owner |
| --- | --- | --- | --- |
| `CAP-CPS-01` | Reading speed stays under the language limit. | machine · error | caption-designer |
| `CAP-DUR-01` | Each caption event lasts between 5/6 s and 7 s (long-form) or holds at least 0.3 s per word (short-form). | machine · error | caption-designer |
| `CAP-BREAK-01` | Break lines by meaning; never leave a single word alone on a line. | machine · error | caption-designer |
| `CAP-EMPH-01` | Highlight only emphasis words (numbers, names, strong verbs), in the brand accent. | machine · warn | caption-designer |
| `CAP-DUP-01` | Hide the caption while on-screen text says the same thing. | machine · warn | caption-designer |

<!-- rules:end -->

## Build them from the transcript

```
visier captions <job> --preset bold-highlight --slot caption-bottom
```

The engine maps transcript words through the cuts, groups them into blocks, breaks lines and writes a caption track. You choose preset, slot and fix words; you do not hand-time blocks.

## Presets (`presets/captions/`)

| Preset | Look | Chars/line | Lines | Use |
| --- | --- | --- | --- | --- |
| `clean` | white, thin outline | 32 | 2 | interviews, documentary tone |
| `bold-highlight` | uppercase, heavy, active word in highlight colour | 24 | 2 | default for Reels, TikTok, Shorts |
| `karaoke` | words fill with colour as spoken | 28 | 2 | music, energetic speech |
| `minimal` | box behind text | 32 | 2 | busy backgrounds |
| `one-word` | one big word at a time with a pop | 14 | 1 | punchy hooks only; tiring over long clips |

Colours and fonts come from `assets/marca/brand.json` when present.

## Limits (enforced by the validator)

- At most 2 lines (`one-word`: 1). Netflix allows 42 characters per line on 16:9; vertical video uses fewer so text stays inside the safe zone.
- On screen at least 5/6 s and at most 7 s per block; two frames between blocks.
- Reading speed up to about 17 characters per second for adults (warning above that).
- Break lines at natural phrase boundaries; prefer a bottom-heavy pyramid (shorter top line). Never leave an article or preposition at the end of a line when it can move down.

## Placement

- `caption-bottom` sits above the platform UI (TikTok covers the bottom 660 px of 1920). `caption-center` (about 62% height) is common on vertical video and leaves room for lower thirds.
- Never on a face: if the speaker is framed low, use `caption-center` or move the lower third.
- One caption track per video.

## Highlights

- `word`: the spoken word is coloured; works for every language.
- `keyword`: only words marked `keyword: true` in the block are coloured (mark 1 or 2 per block: numbers, names, the surprising word).
- Too many colours read as noise: one highlight colour from the brand.

## Correctness

- Check names, brands and jargon against the channel glossary (`profiles/<channel>.json`, `glossary`). Fix the block text and the matching word.
- Do not "improve" what the person said in captions of their own speech; captions follow the audio. Remove fillers only if they were cut from the audio.
- Numbers as digits for readability ("3 dicas", not "três dicas") when the brand allows.

## Delivery

Final renders also write `.srt` and `.vtt` next to the video: upload them to the platform so the text is searchable and accessible, even when captions are burned in.

## Sources

- Netflix Timed Text Style Guide, General Requirements and Brazilian Portuguese guide: 42 characters per line, two lines, 5/6 s minimum and 7 s maximum, 2-frame gap, 17 cps for adult programs, bottom-heavy pyramid. https://backlothelp.netflix.com (checked 2026-12-01)
- BBC Subtitle Guidelines (bbc.co.uk/accessibility/forproducts/guides/subtitles): line breaking at natural linguistic units.
- TikTok for Business, creative best practices: text overlays at 5 to 10 words per second.
