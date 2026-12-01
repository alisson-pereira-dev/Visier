# Number counter

Animated number counting up to a value, with prefix, suffix and label. For statistics.

- Category: counter
- Slots: `title-center`, `callout-left`, `callout-right`
- Duration: 1.5 to 8.0 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `from` | number | no |  | 0 |  |
| `to` | number | yes |  |  |  |
| `decimals` | number | no |  | 0 |  |
| `prefix` | text | no | 4 |  |  |
| `suffix` | text | no | 6 |  |  |
| `label` | text | no | 32 |  |  |
| `locale` | text | no | 12 | pt-BR | Number format, e.g. pt-BR, en-US |
| `accent` | color | no |  | brand.secondary |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
