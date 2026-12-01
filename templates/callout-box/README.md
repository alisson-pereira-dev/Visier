# Callout box

Short highlighted note that pops in beside the speaker, with an accent edge. For key facts and tips.

- Category: callout
- Slots: `callout-left`, `callout-right`
- Duration: 1.5 to 8.0 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `text` | text | yes | 70 |  |  |
| `accent` | color | no |  | brand.primary |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
