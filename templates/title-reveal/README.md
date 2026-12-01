# Title reveal

Large title revealed word by word, with an optional kicker above it. For openings and chapter titles.

- Category: title
- Slots: `title-center`, `title-top`
- Duration: 1.5 to 8.0 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `title` | text | yes | 48 |  |  |
| `kicker` | text | no | 28 |  | Small line above the title |
| `accent` | color | no |  | brand.secondary |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
