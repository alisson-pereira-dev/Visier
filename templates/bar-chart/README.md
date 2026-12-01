# Bar chart

Simple animated bar chart from 'Label:value' pairs, with a title. For comparisons up to 6 items.

- Category: chart
- Slots: `fullscreen-card`
- Duration: 3.0 to 12.0 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `title` | text | yes | 40 |  |  |
| `values` | text | yes | 160 |  | Pairs like 'Jan:10, Feb:25, Mar:40' (max 6) |
| `unit` | text | no | 6 |  |  |
| `accent` | color | no |  | brand.primary |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
